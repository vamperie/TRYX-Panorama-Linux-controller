#!/usr/bin/env python3
import glob, json, os, signal, subprocess, time, serial
from tryx_common import (
    CFG_DIR, MEDIA_DIR, WATCH_DB, MEDIA_EXTS,
    detect_hardware, find_port, get_active, get_brightness,
    load_settings, push_media, read_hwmon_temp, sync_timezone
)

CPU_NAME, GPU_NAME = detect_hardware()
reload_cfg = True
_prev_cpu = None

def on_hup(signum, frame):
    global reload_cfg
    reload_cfg = True

signal.signal(signal.SIGHUP, on_hup)

def enc(text: str) -> bytes:
    out = bytearray([0x5A, 0x00, 0x00])
    for b in text.encode("utf-8"):
        if b == 0x5A: out.extend([0x5B, 0x01])
        elif b == 0x5B: out.extend([0x5B, 0x02])
        else: out.append(b)
    out.append(0x5A)
    return bytes(out)

def pkt(cmd: str, body: str = "", seq: int = -1, ack: int = 1) -> bytes:
    raw = body.encode("utf-8")
    clen = len(raw) + 1 if body else -1
    ctype = "json" if body else "-1"
    return enc(
        f"POST {cmd} 1\r\n"
        f"SeqNumber={seq}\r\n"
        f"AckNumber={ack}\r\n"
        f"ContentLength={clen}\r\n"
        f"ContentType={ctype}\r\n\r\n"
        f"{body}\r\n"
    )

def read_sensors():
    global _prev_cpu
    cpu_t, gpu_t, cpu_load, gpu_load = 40, 40, 5, 5
    acpi_t = None

    for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            with open(f"{hw}/name") as f:
                name = f.read().strip()
            val = read_hwmon_temp(hw)
            if val is None:
                continue
            if name in ("k10temp", "zenpower", "coretemp", "cpu_thermal"):
                cpu_t = val
            elif name == "acpitz" and acpi_t is None:
                acpi_t = val
            elif name in ("amdgpu", "xe", "i915", "nouveau"):
                gpu_t = val
        except Exception:
            pass

    if cpu_t == 40 and acpi_t is not None:
        cpu_t = acpi_t

    try:
        with open("/proc/stat") as f:
            vals = [int(x) for x in f.readline().split()[1:8]]
        idle, total = vals[3] + vals[4], sum(vals)
        if _prev_cpu and total > _prev_cpu[1]:
            cpu_load = max(0, min(100, int(100 * (1 - (idle - _prev_cpu[0]) / (total - _prev_cpu[1])))))
        _prev_cpu = (idle, total)
    except Exception:
        pass

    nv_ok = False
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=1
        )
        if r.returncode == 0 and r.stdout.strip():
            parts = [x.strip() for x in r.stdout.splitlines()[0].split(",")]
            gpu_t, gpu_load = int(parts[0]), int(parts[1])
            nv_ok = True
    except Exception:
        pass

    if not nv_ok:
        loads = []
        for busy in glob.glob("/sys/class/drm/card*/device/gpu_busy_percent"):
            try:
                with open(busy) as f:
                    loads.append(int(f.read().strip()))
            except Exception:
                pass
        if loads:
            gpu_load = max(loads)

    mem_total, mem_used, mem_load = 0, 0, 20
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.strip().split()[0])
        if "MemTotal" in info and "MemAvailable" in info and info["MemTotal"] > 0:
            mem_total = info["MemTotal"] // 1024
            mem_used = (info["MemTotal"] - info["MemAvailable"]) // 1024
            mem_load = max(0, min(100, int(100 * mem_used / mem_total)))
    except Exception:
        pass

    cpu_mhz = 2500
    try:
        freqs = []
        for fpath in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq"):
            with open(fpath) as f:
                freqs.append(int(f.read().strip()) // 1000)
        if freqs:
            cpu_mhz = int(sum(freqs) / len(freqs))
        else:
            with open("/proc/cpuinfo") as f:
                mhzs = [float(l.split(":", 1)[1]) for l in f if l.startswith("cpu MHz")]
            if mhzs:
                cpu_mhz = int(sum(mhzs) / len(mhzs))
    except Exception:
        pass

    return cpu_t, gpu_t, cpu_load, gpu_load, mem_total, mem_used, mem_load, cpu_mhz

def send_config(ser, seq):
    media = get_active() or "visualtrick.gif"
    s = load_settings()
    cfg = json.dumps({
        "temperature": "Celsius",
        "waterBlockScreen": {
            "enable": True,
            "displayInSleep": True,
            "brightness": get_brightness(),
            "rotate": 270,
            "id": {
                "id": "Customization",
                "screenMode": "Full Screen",
                "playMode": "Single",
                "ratio": "2:1",
                "media": [media],
                "settings": {"color": s["color"], "align": "Left", "filter": s["filter"], "badges": []},
                "sysinfoDisplay": s["sysinfoDisplay"]
            },
            "fanLCD": s["fanLCD"]
        },
        "spec": {"cpu": CPU_NAME, "gpu": GPU_NAME},
        "turboPump": False
    }, separators=(",", ":"))
    ser.write(pkt("config", cfg, seq=seq, ack=-1))
    ser.flush()

def watch_media_folder():
    global reload_cfg
    os.makedirs(MEDIA_DIR, exist_ok=True)
    try:
        with open(WATCH_DB) as f:
            seen = json.load(f) if os.path.exists(WATCH_DB) else {}
    except Exception:
        seen = {}
    present = set(os.listdir(MEDIA_DIR))
    changed = any(k not in present for k in seen)
    seen = {k: v for k, v in seen.items() if k in present}
    for entry in sorted(present):
        full = os.path.join(MEDIA_DIR, entry)
        if not os.path.isfile(full) or not entry.lower().endswith(MEDIA_EXTS):
            continue
        try:
            st = os.stat(full)
            if st.st_size == 0 or (time.time() - st.st_mtime) < 1.5:
                continue
            sig = f"{st.st_size}:{int(st.st_mtime)}"
            if seen.get(entry) == sig:
                continue
            if push_media(full, reload=False):
                seen[entry] = sig
                changed = True
                reload_cfg = True
        except Exception:
            pass
    if changed:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(WATCH_DB, "w") as f:
            json.dump(seen, f, indent=2)

while True:
    port = find_port()
    if not port:
        time.sleep(2)
        continue
    try:
        with serial.Serial(port, 115200, timeout=1) as ser:
            ser.dtr = True; ser.rts = True
            time.sleep(0.1)
            sync_timezone()
            ser.write(pkt("conn", "", seq=0, ack=-1))
            time.sleep(0.2)
            seq = 1; ack = 1; reload_cfg = True
            while True:
                watch_media_folder()
                if reload_cfg:
                    send_config(ser, seq)
                    seq += 1; reload_cfg = False
                    time.sleep(0.2)
                cpu_t, gpu_t, cpu_load, gpu_load, mem_total, mem_used, mem_load, cpu_mhz = read_sensors()
                payload = json.dumps({
                    "cpu": {"fanAverage": 0, "load": cpu_load, "power": 0, "speedAverage": cpu_mhz, "temperature": cpu_t, "voltage": 0},
                    "disk": {"activity": 0, "load": 0, "readSpeed": 0, "temperature": 0, "total": 0, "used": 0, "writeSpeed": 0},
                    "fans": [],
                    "gpu": {"fan": 0, "load": gpu_load, "power": 0, "speed": 1400, "temperature": str(gpu_t), "voltage": 0},
                    "memory": {"load": mem_load, "speed": 0, "temperature": 0, "total": mem_total, "used": mem_used},
                    "motherboard": {"temperature": 30},
                    "network": {"download": 0, "upload": 0},
                    "timestamp": int(time.time() * 1000)
                }, separators=(",", ":"))
                ser.write(pkt("all", payload, seq=-1, ack=ack))
                ser.flush()
                ser.reset_input_buffer()
                ack += 1
                time.sleep(1)
    except Exception:
        time.sleep(2)
