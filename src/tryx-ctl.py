#!/usr/bin/env python3
import datetime, glob, os, re, subprocess, sys
from tryx_common import (
    BASE_DIR, CFG_DIR, BRIGHT, VID, PID,
    detect_hardware, find_port, get_active, get_brightness,
    load_settings, push_media, read_hwmon_temp, reload_daemon,
    save_settings, set_active
)

def adb_gifs():
    res = subprocess.run(["adb", "shell", "ls -lh /sdcard/pcMedia/ 2>/dev/null"], capture_output=True, text=True)
    items = []
    for line in res.stdout.splitlines():
        if line.endswith(".gif"):
            clean = line.split(None, 4)[-1].strip()
            fname = clean.rsplit(" ", 1)[-1].strip()
            items.append((clean, fname))
    return items

def export_full_code():
    home = os.path.expanduser("~")
    files = [
        "/etc/udev/rules.d/70-tryx-panorama-aoa.rules",
        "/etc/udev/rules.d/70-tryx-panorama-tty.rules",
        f"{home}/.config/systemd/user/tryx-panorama-360.service",
        f"{BASE_DIR}/tryx_common.py",
        f"{BASE_DIR}/tryx-panorama-daemon.py",
        f"{BASE_DIR}/tryx-ctl.py",
    ]
    for folder in (CFG_DIR, f"{home}/.config/fish/functions", f"{home}/.config/fish/completions"):
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                if folder == CFG_DIR or name.startswith("tryx-"):
                    files.append(os.path.join(folder, name))
    out_txt = os.path.join(BASE_DIR, "tryx-panorama-full-code.txt")
    with open(out_txt, "w") as out:
        for fp in files:
            if os.path.isfile(fp):
                out.write(f"==================== {fp} ====================\n")
                with open(fp) as f:
                    out.write(f.read().rstrip() + "\n\n")

prog = os.path.basename(sys.argv[0])
if prog.startswith("tryx-") and prog != "tryx-ctl.py":
    cmd, args = prog[5:], sys.argv[1:]
else:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    args = sys.argv[2:]
d = load_settings()

if cmd == "list":
    active = get_active()
    print("Media stored on TRYX Panorama (/sdcard/pcMedia/):")
    for clean, fname in adb_gifs():
        mark = "  * " if fname == active else "    "
        suffix = "  <-- ACTIVE" if fname == active else ""
        print(f"{mark}{clean}{suffix}")

elif cmd == "select":
    if not args:
        print("Usage: tryx-select <filename.gif>")
        subprocess.run([sys.argv[0], "list"])
        sys.exit(1)
    set_active(args[0].strip())
    print(f"Switched live to {args[0].strip()}!")

elif cmd == "delete":
    if not args:
        print("Usage: tryx-delete <filename.gif> [filename2.gif ...]")
        subprocess.run([sys.argv[0], "list"])
        sys.exit(1)
    active = get_active()
    deleted_active = False
    for target in args:
        fname = target.strip()
        subprocess.run(["adb", "shell", "rm", "-f", f"/sdcard/pcMedia/{fname}"], check=False)
        print(f"Deleted {fname}")
        if fname == active:
            deleted_active = True
    if deleted_active:
        rem = [fn for _, fn in adb_gifs()]
        if rem:
            print(f"Active GIF was deleted; switching to {rem[0]}...")
            set_active(rem[0])
        else:
            print("No GIFs remaining on cooler.")

elif cmd == "push":
    if not args:
        sys.exit("Usage: tryx-push <input_file> [max_seconds] [replace] [name=<short_name>]")
    inp = args[0]
    custom_name, max_sec, replace = None, None, False
    for a in args[1:]:
        if a.startswith("name="): custom_name = a[5:]
        elif a == "replace": replace = True
        elif re.fullmatch(r"[0-9]+(\.[0-9]+)?", a): max_sec = a
    print(f"Converting & pushing {inp}...")
    res = push_media(inp, max_sec=max_sec, replace=replace, custom_name=custom_name)
    if not res:
        sys.exit("FFmpeg conversion failed.")
    print(f"Switched live to {res}!")

elif cmd == "brightness":
    if not args:
        print(f"Current brightness: {get_brightness()}%\nUsage: tryx-brightness <0-100>")
        sys.exit(0)
    if not args[0].isdigit() or not (0 <= int(args[0]) <= 100):
        sys.exit("Error: brightness must be between 0 and 100.")
    os.makedirs(CFG_DIR, exist_ok=True)
    with open(BRIGHT, "w") as f:
        f.write(args[0] + "\n")
    reload_daemon()
    print(f"Brightness set to {args[0]}%!")

elif cmd == "color":
    if not args:
        print(f"Current text color: {d["color"]}\nUsage: tryx-color <RRGGBB>")
        sys.exit(0)
    h = args[0].lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        sys.exit("Error: provide a valid 6-digit hex color (e.g. a00705).")
    d["color"] = f"#{h.lower()}"
    save_settings(d)
    print(f"Text color set to {d["color"]}!")

elif cmd == "filter":
    if not args:
        print(f"Raindrops intensity: {d["filter"]["opacity"]}%\nUsage: tryx-filter <0-100>")
        sys.exit(0)
    if not args[0].isdigit() or not (0 <= int(args[0]) <= 100):
        sys.exit("Error: raindrops intensity must be between 0 and 100.")
    d["filter"] = {"value": "Smoke", "opacity": int(args[0])}
    save_settings(d)
    print(f"Raindrops intensity set to {d["filter"]["opacity"]}%!")

elif cmd == "fan":
    if not args:
        f = d["fanLCD"]
        presets = {
            "[[0, 10], [30, 20], [50, 30], [65, 45], [80, 65], [90, 90], [100, 100]]": "Silent",
            "[[0, 10], [10, 20], [30, 30], [50, 40], [65, 55], [80, 70], [90, 100], [100, 100]]": "Balanced (Default)",
            "[[0, 30], [30, 45], [50, 60], [65, 80], [75, 100], [100, 100]]": "Performance",
        }
        curve_name = presets.get(str(f["smartMode"]), "Custom")
        print(f"Current mode: {f["mode"]} ({curve_name}) | Fixed: {f["fixedMode"]}% | Curve: {f["smartMode"]}")
        print("Usage: tryx-fan <silent|balanced(Default)|perf|fixed|curve> [val]")
        sys.exit(0)
    m = args[0].lower()
    a = args[1] if len(args) >= 2 else ""
    if m == "fixed" and a.isdigit():
        d["fanLCD"]["mode"] = "Fixed Mode"
        d["fanLCD"]["fixedMode"] = max(20, min(100, int(a)))
    elif m == "silent":
        d["fanLCD"]["mode"] = "Smart Mode"
        d["fanLCD"]["smartMode"] = [[0,10],[30,20],[50,30],[65,45],[80,65],[90,90],[100,100]]
    elif m in ("balanced", "smart"):
        d["fanLCD"]["mode"] = "Smart Mode"
        d["fanLCD"]["smartMode"] = [[0,10],[10,20],[30,30],[50,40],[65,55],[80,70],[90,100],[100,100]]
    elif m in ("perf", "performance"):
        d["fanLCD"]["mode"] = "Smart Mode"
        d["fanLCD"]["smartMode"] = [[0,30],[30,45],[50,60],[65,80],[75,100],[100,100]]
    elif m == "curve" and a:
        d["fanLCD"]["mode"] = "Smart Mode"
        d["fanLCD"]["smartMode"] = sorted([[int(x.split(":")[0]), int(x.split(":")[1])] for x in a.split(",")])
    else:
        sys.exit("Invalid fan option.")
    save_settings(d)
    print(f"Fan updated: {d["fanLCD"]["mode"]}!")

elif cmd == "stats":
    VALID = {
        "cpu-temp": "CPU Temperature",
        "gpu-temp": "GPU Temperature",
        "cpu-load": "CPU Usage",
        "gpu-load": "GPU Usage",
        "cpu-freq": "CPU Frequency",
        "gpu-freq": "GPU Frequency",
        "date": "Date&Time",
        "none": None,
    }
    if not args:
        print("Current display stats:", ", ".join(d["sysinfoDisplay"]))
        print("Available keys:", ", ".join(VALID.keys()))
        print("Usage: tryx-stats <item1> [item2] [item3]   (e.g. tryx-stats gpu-temp cpu-temp date)")
        sys.exit(0)
    if args[0].lower() == "none":
        d["sysinfoDisplay"] = []
    else:
        chosen = []
        for a in args[:3]:
            key = a.lower()
            if key not in VALID or VALID[key] is None:
                sys.exit(f"Unknown stat {a}. Choose from: " + ", ".join(VALID.keys()))
            chosen.append(VALID[key])
        d["sysinfoDisplay"] = chosen
    save_settings(d)
    print("Display stats set to:", ", ".join(d["sysinfoDisplay"]) or "None")

elif cmd in ("info", "status"):
    cpu_name, gpu_name = detect_hardware()
    cpu_t, gpu_t = "N/A", "N/A"
    for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            with open(f"{hw}/name") as f:
                name = f.read().strip()
            val = read_hwmon_temp(hw)
            if val is None:
                continue
            if name in ("k10temp", "zenpower", "coretemp", "cpu_thermal"): cpu_t = f"{val}°C"
            elif name in ("amdgpu", "xe", "i915", "nouveau"): gpu_t = f"{val}°C"
        except Exception:
            pass
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=1)
        if r.returncode == 0 and r.stdout.strip():
            gpu_t = f"{r.stdout.splitlines()[0].strip()}°C"
    except Exception:
        pass

    port = find_port() or "Not connected"
    svc = subprocess.run(["systemctl", "--user", "is-active", "tryx-panorama-360.service"], capture_output=True, text=True).stdout.strip()
    active_gif = get_active() or "visualtrick.gif"
    stats_str = ", ".join(d["sysinfoDisplay"]) or "None"

    print("TRYX Panorama - Hardware & Status")
    print(f"  Service:     {svc}")
    print(f"  USB Serial:  {port} ({VID:04x}:{PID:04x})")
    print(f"  CPU:         {cpu_name} ({cpu_t})")
    print(f"  GPU:         {gpu_name} ({gpu_t})")
    print(f"  Active GIF:  {active_gif}")
    print(f"  Brightness:  {get_brightness()}% | Color: {d["color"]} | Raindrops: {d["filter"]["opacity"]}%")
    print(f"  Stats:       {stats_str}")

elif cmd == "backup":
    export_full_code()
    out_dir = os.path.expanduser(args[0]) if args else os.path.join(BASE_DIR, "backups")
    os.makedirs(out_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    archive = os.path.join(out_dir, f"tryx-panorama-backup-{ts}.tar.gz")
    home = os.path.expanduser("~")
    paths = [
        "Documents/tryx-panorama/tryx_common.py",
        "Documents/tryx-panorama/tryx-panorama-daemon.py",
        "Documents/tryx-panorama/tryx-ctl.py",
        "Documents/tryx-panorama/tryx-panorama-full-code.txt",
        "Documents/tryx-panorama/config",
        "Documents/tryx-panorama/media",
        ".config/systemd/user/tryx-panorama-360.service",
    ]
    for sub in ["list", "select", "delete", "brightness", "color", "filter", "fan", "stats", "info", "backup", "restore", "help"]:
        p = f".config/fish/functions/tryx-{sub}.fish"
        if os.path.exists(os.path.join(home, p)): paths.append(p)
        c = f".config/fish/completions/tryx-{sub}.fish"
        if os.path.exists(os.path.join(home, c)): paths.append(c)
    existing = [p for p in paths if os.path.exists(os.path.join(home, p))]
    subprocess.run(["tar", "-czf", archive, "-C", home, *existing], check=True)
    print(f"Backup saved to: {archive}")

elif cmd == "restore":
    if not args:
        sys.exit("Usage: tryx-restore <tryx-panorama-backup-*.tar.gz>")
    archive = os.path.expanduser(args[0])
    if not os.path.isfile(archive):
        sys.exit(f"Error: backup file not found: {archive}")
    home = os.path.expanduser("~")
    subprocess.run(["tar", "-xzf", archive, "-C", home], check=True)
    for exe in ("tryx-panorama-daemon.py", "tryx-ctl.py"):
        os.chmod(os.path.join(home, "Documents/tryx-panorama", exe), 0o755)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "--user", "enable", "--now", "tryx-panorama-360.service"], check=False)
    subprocess.run(["systemctl", "--user", "restart", "tryx-panorama-360.service"], check=False)
    print(f"Restored TRYX Panorama setup from {archive} and restarted service!")

else:
    c, g, r = "\033[36m", "\033[90m", "\033[0m"
    print("TRYX Panorama - Linux Commands")
    print(f"  {c}tryx-list{r}                                             - List stored GIFs")
    print(f"  {c}tryx-select <file.gif>{r}                                - Switch active GIF")
    print(f"  {c}tryx-delete <file.gif> [...]{r}                          - Delete stored GIFs")
    print(f"  {c}tryx-brightness [0-100]{r}                              - Get/set brightness")
    print(f"  {c}tryx-color <RRGGBB>{r}                                   - Get/set hex text color")
    print(f"  {c}tryx-filter <0-100>{r}                                  - Set raindrops intensity")
    print(f"  {c}tryx-fan <silent|balanced(Default)|perf|fixed|curve>{r} - Set pump/fan mode")
    print(f"  {c}tryx-stats <cpu-temp|gpu-temp|cpu-load|date>{r}          - Set screen telemetry")
    print(f"  {c}tryx-info{r}                                             - Show hardware & status")
    print(f"  {c}tryx-backup [dir]{r}                                    - Backup scripts & config")
    print(f"  {c}tryx-restore <backup.tar.gz>{r}                         - Restore from backup")
    print(f"  {c}tryx-help{r}                                             - Show this help\n")
    print("Background Service & Files")
    print(f"  Service:  {g}systemctl --user status|restart tryx-panorama-360.service{r}")
    print(f"  Daemon:   {g}~/.local/share/tryx-panorama/tryx-panorama-daemon.py{r}")
    print(f"  CLI Tool: {g}~/.local/share/tryx-panorama/tryx-ctl.py{r}")
    print(f"  Settings: {g}~/.config/tryx-panorama/settings.json{r}")
    print(f"  Drop Dir: {g}~/.local/share/tryx-panorama/media/ (auto-converts & plays new files){r}")
