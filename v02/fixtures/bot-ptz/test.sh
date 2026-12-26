#!/bin/sh
set -eu
Q=/bin/busybox
D=/run/aria-v02-bot-ptz
P=/opt/j6-lab/bin
O=/opt/aria-v02/bot-ptz
cd "$D/work"
[ "$($Q id -u)" = 1000 ]
umask 077
$Q touch .mock
$Q mkdir -m 700 storage
MOCK= BOT= PTZ=
cleanup() {
  for p in "$PTZ" "$BOT" "$MOCK"; do
    [ -z "$p" ] || kill "$p" 2>/dev/null || :
  done
  for p in "$PTZ" "$BOT" "$MOCK"; do
    [ -z "$p" ] || wait "$p" 2>/dev/null || :
  done
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
fail(){
 printf 'FAIL %s\n' "$*" >&2
 {
  printf 'FAIL %s\n' "$*"
  for f in curl-version.log check-initial.log check-down.log check-recovered.log check-during-bot-outage.log ptz.log mock.log bot.log; do
   [ -f "$f" ] || continue
   printf '\n--- %s (bounded synthetic) ---\n' "$f"
   $Q tail -c 700 "$f" | $Q sed 's/123:test/[synthetic-token]/g'
  done
 } > "$D/result.txt.tmp"
 $Q chmod 644 "$D/result.txt.tmp"; $Q mv "$D/result.txt.tmp" "$D/result.txt"; exit 1
}
flag(){
 n=0
 while [ ! -f "$1" ]; do
  [ "$n" -lt 75 ] || fail "deadline $1"
  n=$((n+1)); $Q sleep .2
 done
}
logmatch(){
 n=0
 while ! $Q grep -Fq "$1" bot.log; do
  kill -0 "$BOT" 2>/dev/null || fail bot-exited
  [ "$n" -lt 100 ] || fail "deadline $1"
  n=$((n+1)); $Q sleep .2
 done
}
# These tests must exercise the exact v0.1 ARM64 outputs.
[ "$($Q sha256sum "$P/j6-bot" | $Q cut -d' ' -f1)" = 188f84df0b506361d7abeb570344f970d9ff9a51dc7ff28f091222c2a2439a7a ] || fail bot-hash
[ "$($Q sha256sum "$P/j6-ptz" | $Q cut -d' ' -f1)" = 0c0200866a4314eac58591c1dcf32935024ed6af3383f619f7f2e0ef94c5ea60 ] || fail ptz-hash
"$O/mock" "$PWD" > mock.log 2>&1 & MOCK=$!
flag mock-ready
"$P/j6-bot" --mock 38080 > /dev/null 2>bot.log & BOT=$!
flag bot-poll
flag bot-identity
$Q env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C /usr/bin/timeout -k 2 8 /usr/bin/curl --version > curl-version.log 2>&1 || fail curl-loader-preflight
$Q grep -Fq 'curl ' curl-version.log || fail curl-version-marker
"$P/j6-ptz" --check > check-initial.log 2>&1 || fail ptz-initial
$Q grep -Fq 'GetStatus OK' check-initial.log || fail ptz-initial-marker
flag cam-challenge
flag cam-status
"$P/j6-ptz" --run > ptz.log 2>&1 & PTZ=$!
flag cam-preset
n=0
while ! $Q grep -Fq 'preset 1: ok' ptz.log; do
 [ "$n" -lt 40 ] || fail ptz-patrol-marker
 n=$((n+1)); $Q sleep .2
done
$Q touch cam-down
if "$P/j6-ptz" --check > check-down.log 2>&1; then fail camera-outage-not-detected; fi
flag cam-fault-seen
$Q touch fresh-command
flag bot-fresh-response
kill -0 "$BOT" || fail bot-exit-during-camera-outage
kill -0 "$PTZ" || fail ptz-exit-during-camera-outage
$Q rm cam-down
"$P/j6-ptz" --check > check-recovered.log 2>&1 || fail camera-recovery
$Q grep -Fq 'GetStatus OK' check-recovered.log || fail camera-recovery-marker
$Q touch bot-down
flag bot-fault-seen
logmatch 'state=offline'
$Q sleep 2
kill -0 "$BOT" || fail bot-exit-during-peer-outage
"$P/j6-ptz" --check > check-during-bot-outage.log 2>&1 || fail camera-affected-by-telegram
$Q touch recovering
$Q rm bot-down
logmatch 'state=recovered'
flag bot-reidentified
flag bot-live-after-recovery
kill -0 "$BOT" || fail bot-exit-after-recovery
kill -0 "$PTZ" || fail ptz-exit-after-recovery
! $Q grep -iEq 'panic|http://|123:test' bot.log || fail unsafe-bot-log
{
 printf 'PASS bot-ptz\n'
 printf 'bot=ARM64 exact sha256; PTZ=ARM64 exact sha256\n'
 printf 'telegram identity, poll, fresh /start response during camera outage; synthetic 503 detected, same-process recovery with identity recheck\n'
 printf 'ONVIF real HTTP Digest challenge, GetStatus, GotoPreset, outage and recovered GetStatus while patrol process remained alive\n'
 printf 'Only synthetic camera on private loopback RFC1918 alias; no real Telegram, physical camera or production credentials\n'
} > "$D/result.txt.tmp"
$Q chmod 644 "$D/result.txt.tmp"
$Q mv "$D/result.txt.tmp" "$D/result.txt"
