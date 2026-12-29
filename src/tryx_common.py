#!/usr/bin/env python3
import datetime, glob, json, os, re, subprocess, tempfile
from serial.tools import list_ports

VID, PID = 0x18D1, 0x2D03
BASE_DIR = os.path.expanduser(os.environ.get("XDG_DATA_HOME", "~/.local/share")) + "/tryx-panorama"
CFG_DIR = os.path.expanduser(os.environ.get("XDG_CONFIG_HOME", "~/.config")) + "/tryx-panorama"
CFG = f"{CFG_DIR}/settings.json"
ACTIVE = f"{CFG_DIR}/active.txt"
BRIGHT = f"{CFG_DIR}/brightness.txt"
MEDIA_DIR = f"{BASE_DIR}/media"
WATCH_DB = f"{CFG_DIR}/watched.json"
MEDIA_EXTS = (".gif", ".mp4", ".webm", ".mkv", ".mov", ".avi")

DEFAULTS = {
    "color": "#dcdcdc",
    "sysinfoDisplay": ["GPU Temperature", "CPU Temperature", "Date&Time"],
    "filter": {"value": "Smoke", "opacity": 25},
    "fanLCD": {
        "mode": "Smart Mode",
        "smartMode": [[0,10],[10,20],[30,30],[50,40],[65,55],[80,70],[90,100],[100,100]],
        "fixedMode": 40,
    },
}

def load_settings():
    d = json.loads(json.dumps(DEFAULTS))
    if os.path.exists(CFG):
        try:
            with open(CFG) as f:
                u = json.load(f)
            if "color" in u: d["color"] = u["color"]
            if "sysinfoDisplay" in u: d["sysinfoDisplay"] = u["sysinfoDisplay"]
            if "filter" in u: d["filter"].update(u["filter"])
            if "fanLCD" in u: d["fanLCD"].update(u["fanLCD"])
        except Exception:
            pass
    return d

def save_settings(d):
    os.makedirs(CFG_DIR, exist_ok=True)
    with open(CFG, "w") as f:
        json.dump(d, f, indent=2)
    reload_daemon()

def reload_daemon():
    res = subprocess.run(["systemctl", "--user", "is-active", "tryx-panorama-360.service"], capture_output=True, text=True)
    action = "reload" if res.stdout.strip() == "active" else "restart"
    subprocess.run(["systemctl", "--user", action, "tryx-panorama-360.service"], check=False)

def get_active():
    if not os.path.exists(ACTIVE):
        return ""
    with open(ACTIVE) as f:
        return f.read().strip()

def set_active(name, reload=True):
    os.makedirs(CFG_DIR, exist_ok=True)
    with open(ACTIVE, "w") as f:
        f.write(name + "\n")
    if reload:
        reload_daemon()

def get_brightness():
    if not os.path.exists(BRIGHT):
        return 50
    try:
        with open(BRIGHT) as f:
            return max(0, min(100, int(f.read().strip())))
    except Exception:
        return 50

def find_port():
    for p in list_ports.comports():
        if p.vid == VID and p.pid == PID:
            return p.device
    return None

def detect_hardware():
    cpu_name, gpu_name = "Linux CPU", "Linux GPU"
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    cpu_name = line.split(":", 1)[1].strip()
                    break
    except Exception:
        pass
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=2)
        if r.returncode == 0 and r.stdout.strip():
            return cpu_name, r.stdout.splitlines()[0].strip()
    except Exception:
        pass
    try:
        r = subprocess.run(["lspci", "-nn"], env={"PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"}, capture_output=True, text=True, timeout=2)
        for line in r.stdout.splitlines():
            if any(k in line for k in ("VGA compatible controller", "3D controller", "Display controller")):
                desc = line.split(":", 2)[-1].strip()
                parts = [p.split("]")[0] for p in desc.split("[")[1:] if "]" in p]
                names = [x for x in parts if ":" not in x]
                gpu_name = names[-1] if names else desc
                break
    except Exception:
        pass
    return cpu_name, gpu_name

def read_hwmon_temp(hw):
    for cand in ["temp1_input"] + sorted(glob.glob(f"{hw}/temp*_input")):
        path = cand if cand.startswith("/") else f"{hw}/{cand}"
        if os.path.exists(path):
            try:
                with open(path) as f:
                    return int(f.read().strip()) // 1000
            except Exception:
                pass
    return None

def push_media(inp, max_sec=None, replace=False, custom_name=None, reload=True):
    base = custom_name or os.path.splitext(os.path.basename(inp))[0]
    clean_base = re.sub(r"[^a-zA-Z0-9_-]", "_", base) or datetime.datetime.now().strftime("%H%M%S")
    remote_name = f"{clean_base}.gif"
    dur = ["-t", str(max_sec)] if max_sec else []
    fd, tmp_gif = tempfile.mkstemp(suffix=".gif")
    os.close(fd)
    try:
        vf = "fps=20,scale=500:250:force_original_aspect_ratio=increase,crop=500:250,format=rgb24,split[s0][s1];[s0]palettegen=reserve_transparent=0:stats_mode=diff[p];[s1][p]paletteuse=dither=none"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", inp, *dur, "-vf", vf, "-loop", "0", tmp_gif])
        if r.returncode != 0:
            return None
        if replace:
            subprocess.run(["adb", "shell", "rm -f /sdcard/pcMedia/*.gif"], check=False)
        subprocess.run(["adb", "push", tmp_gif, f"/sdcard/pcMedia/{remote_name}"], check=True, stdout=subprocess.DEVNULL)
        set_active(remote_name, reload=reload)
        return remote_name
    finally:
        if os.path.exists(tmp_gif):
            os.remove(tmp_gif)

def sync_timezone():
    tz = ""
    try:
        if os.path.islink("/etc/localtime"):
            target = os.path.realpath("/etc/localtime")
            if "/zoneinfo/" in target:
                tz = target.split("/zoneinfo/", 1)[1]
        if not tz and os.path.exists("/etc/timezone"):
            with open("/etc/timezone") as f:
                tz = f.read().strip()
    except Exception:
        pass
    if tz:
        subprocess.run(["adb", "shell", "setprop", "persist.sys.timezone", tz], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["adb", "shell", "service", "call", "alarm", "3", "s16", tz], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
