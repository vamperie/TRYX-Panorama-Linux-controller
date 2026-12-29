set -l cmds info list select delete push brightness color filter fan stats backup restore help
complete -c tryx -f -n "not __fish_seen_subcommand_from $cmds" -a "$cmds"
complete -c tryx -f -n "__fish_seen_subcommand_from select delete" -a "(adb shell "ls -1 /sdcard/pcMedia/ 2>/dev/null" | string trim)"
complete -c tryx -f -n "__fish_seen_subcommand_from brightness" -a "0 10 25 50 75 100"
complete -c tryx -f -n "__fish_seen_subcommand_from color" -a "dcdcdc ffffff 00ffff ff0055 ffaa00 a855f7 22c55e"
complete -c tryx -f -n "__fish_seen_subcommand_from filter" -a "0 15 25 50 75 100"
complete -c tryx -f -n "__fish_seen_subcommand_from fan" -a "silent balanced performance fixed curve"
complete -c tryx -f -n "__fish_seen_subcommand_from stats" -a "cpu-temp gpu-temp cpu-load gpu-load cpu-freq gpu-freq date none"
complete -c tryx -F -n "__fish_seen_subcommand_from push restore"
