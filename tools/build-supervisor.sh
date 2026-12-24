#!/bin/sh
# Adapted historical freestanding AArch64 build; caller supplies reviewed Linux headers/toolchain.
set -eu
umask 077
[ "$#" = 2 ] || { echo 'usage: build-supervisor.sh LINUX_SOURCE NEW_OUTPUT_FILE' >&2; exit 2; }
K=$(realpath "$1")
[ ! -e "$2" ] && [ ! -L "$2" ] || exit 2
OUT=$(realpath -m "$2")
[ "$OUT" = "$(realpath -ms "$2")" ] || { echo 'symlink output ancestry refused' >&2; exit 2; }
[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || exit 2
S=$(CDPATH= cd -- "$(dirname -- "$0")/../src" && pwd)
REPO=$(dirname "$S")
case "$OUT" in "$REPO"|"$REPO"/*) echo 'output must be outside source tree' >&2; exit 2;; esac
G=${CROSS_COMPILE:-aarch64-linux-gnu-}
grep -Eq '^#define[[:space:]]+O_NOFOLLOW[[:space:]]+0100000([[:space:]]|$)' "$K/arch/arm64/include/uapi/asm/fcntl.h"
grep -Eq '^#define __NR3264_fcntl[[:space:]]+25$' "$K/include/uapi/asm-generic/unistd.h"
for pair in 'openat 56' 'close 57' 'read 63' 'write 64' 'ppoll 73' 'timerfd_create 85' 'timerfd_settime 86' 'exit 93' 'reboot 142' 'getuid 174'; do
  set -- $pair; grep -Eq "^#define __NR_$1[[:space:]]+$2$" "$K/include/uapi/asm-generic/unistd.h"
done
T=$(mktemp -d "$(dirname "$OUT")/.aria-supervisor-XXXXXX")
trap 'rm -f "$T/supervisor"; rmdir "$T"' EXIT
trap 'exit 1' HUP INT TERM
"${G}gcc" -Os -ffreestanding -static -nostdlib -fno-builtin -fno-stack-protector -fno-pie -no-pie -fno-asynchronous-unwind-tables -fno-unwind-tables -Wall -Wextra -Werror -Wl,--build-id=none,-e,_start -o "$T/supervisor" "$S/return-supervisor.c"
test -z "$("${G}nm" -u "$T/supervisor")"
"${G}readelf" -h -l -r "$T/supervisor"
chmod 600 "$T/supervisor"
ln -T -- "$T/supervisor" "$OUT"
sha256sum -- "$OUT"
