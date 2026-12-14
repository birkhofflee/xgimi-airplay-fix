#!/bin/sh
# Install the AirPlay fix on an XGIMI projector whose adb shell is root.
# Usage: ./deploy.sh <projector-ip>[:port] [--force]   (--force: try firmware other than the tested one)
# With ADB Guard (xgimi-adb) installed, the fix is re-applied at every boot; without it, it lasts until reboot.
set -eu
cd "$(dirname "$0")"
DEV=${1:?usage: ./deploy.sh <projector-ip>[:port] [--force]}
FORCE=${2:-}
case $DEV in *:*) ;; *) DEV=$DEV:5555 ;; esac
H=/data/local/tmp/adbguard/boot.d
W=/vendor/priv-app/wirelessscreen
a() { adb -s "$DEV" "$@"; }

adb connect "$DEV" >/dev/null
[ "$(a shell id -u | tr -d '\r')" = 0 ] || { echo "adb shell is not root on this device." >&2; exit 1; }

# Always start from the vendor originals: undo an active fix first (lazy unmount, the receiver has them mapped).
a shell "for t in $W/lib/arm/libapscore.so $W/wirelessscreen.apk; do while grep -q \" \$t \" /proc/mounts; do umount -l \$t || break; done; done"
mkdir -p build/orig
a pull $W/lib/arm/libapscore.so build/orig/libapscore.so
a pull $W/wirelessscreen.apk build/orig/wirelessscreen.apk
python3 -I tools/patch_airplay.py $FORCE build/orig/libapscore.so build/orig/wirelessscreen.apk build/airplay
a shell "rm -rf $H/airplay; mkdir -p $H/airplay"
a push build/airplay/. $H/airplay/
a push device/airplay.sh $H/airplay.sh
a shell "chmod 755 $H $H/airplay $H/airplay.sh; chmod 644 $H/airplay/*; sh $H/airplay.sh enable"

if a shell "pm path local.adbguard" >/dev/null 2>&1; then
    echo "ADB Guard is installed: the fix will be re-applied at every boot."
else
    echo "Note: ADB Guard is not installed, so the fix is lost on reboot. Re-run this script, or install ADB Guard (github.com/birkhofflee/xgimi-adb)."
fi
