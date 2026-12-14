#!/system/bin/sh
# XGIMI AirPlay fix: bind-mount patched files over the vendor ones (nothing on /vendor is written).
# Usage (as root): airplay.sh apply | enable | disable | status
#   apply    mount if not disabled (run at every boot by ADB Guard's boot.d)
#   enable   clear the disabled flag, then apply
#   disable  unmount and keep it off across reboots
H=$(cd "$(dirname "$0")" && pwd)/airplay
W=/vendor/priv-app/wirelessscreen
LIB=$W/lib/arm/libapscore.so
APK=$W/wirelessscreen.apk
mounted() { grep -q " $1 " /proc/mounts; }

apply() {
    if [ -f "$H.disabled" ]; then echo "已禁用，跳过"; return 0; fi
    if mounted $LIB && mounted $APK; then echo "已经生效"; return 0; fi
    for t in "$LIB libapscore.so" "$APK wirelessscreen.apk"; do
        set -- $t
        mounted $1 && continue
        want=$(cat "$H/$2.orig.sha256" 2>/dev/null)
        h=$(sha256sum "$1" | cut -d' ' -f1)
        if [ -z "$want" ] || [ "$h" != "$want" ]; then
            echo "$1 跟修补时的原厂文件不同（固件更新了？），跳过"; return 1
        fi
    done
    mounted $LIB || mount -o bind,ro "$H/libapscore.so" $LIB
    mounted $APK || mount -o bind,ro "$H/wirelessscreen.apk" $APK
    am force-stop com.xgimi.wirelessscreen
    if mounted $LIB && mounted $APK; then echo "已生效，投屏服务已重启"; else echo "mount 失败"; return 1; fi
}

disable() {
    touch "$H.disabled"
    # The running receiver keeps the files mapped, so detach lazily, then restart it.
    for t in $LIB $APK; do
        while mounted $t; do umount -l $t || break; done
    done
    am force-stop com.xgimi.wirelessscreen
    echo "已还原原厂文件（之后开机也不会再应用；enable 可恢复）"
}

case "$1" in
    apply) apply ;;
    enable) rm -f "$H.disabled"; apply ;;
    disable) disable ;;
    status) if mounted $LIB && mounted $APK; then echo on; else echo off; fi ;;
    *) echo "usage: $0 apply|enable|disable|status"; exit 2 ;;
esac
