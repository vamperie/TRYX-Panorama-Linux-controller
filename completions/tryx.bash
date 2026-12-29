_tryx_complete() {
    local cur prev cmds
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    cmds="info list select delete push brightness color filter fan stats backup restore help"

    if [[ "$COMP_WORDS[0]" == "tryx" && $COMP_CWORD -eq 1 ]]; then
        COMPREPLY=($(compgen -W "$cmds" -- "$cur"))
        return
    fi

    local sub="${COMP_WORDS[0]#tryx-}"
    [[ "$COMP_WORDS[0]" == "tryx" ]] && sub="${COMP_WORDS[1]}"

    case "$sub" in
        select|delete)
            local gifs=$(adb shell "ls -1 /sdcard/pcMedia/ 2>/dev/null" | tr -d "")
            COMPREPLY=($(compgen -W "$gifs" -- "$cur")) ;;
        brightness) COMPREPLY=($(compgen -W "0 10 25 50 75 100" -- "$cur")) ;;
        color) COMPREPLY=($(compgen -W "dcdcdc ffffff 00ffff ff0055 ffaa00 a855f7 22c55e" -- "$cur")) ;;
        filter) COMPREPLY=($(compgen -W "0 15 25 50 75 100" -- "$cur")) ;;
        fan) COMPREPLY=($(compgen -W "silent balanced performance fixed curve" -- "$cur")) ;;
        stats) COMPREPLY=($(compgen -W "cpu-temp gpu-temp cpu-load gpu-load cpu-freq gpu-freq date none" -- "$cur")) ;;
        push|restore) COMPREPLY=($(compgen -f -- "$cur")) ;;
    esac
}
complete -F _tryx_complete tryx tryx-info tryx-list tryx-select tryx-delete tryx-push tryx-brightness tryx-color tryx-filter tryx-fan tryx-stats tryx-backup tryx-restore tryx-help
