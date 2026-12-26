#!/bin/sh
set -eu
. /opt/aria-v02/net/common.sh
D=/run/aria-v02-tailscale
[ -d "$D" ]
exec >"$D/result.txt" 2>&1
guard
pid=''
trap 'stop_child' EXIT
trap 'exit 130' HUP INT TERM
export GOMEMLIMIT=128MiB GOMAXPROCS=2 TS_NO_LOGS_NO_SUPPORT=true
export HOME="$D" TMPDIR="$D"
BIN=/opt/j6-lab/bin
[ -x "$BIN/tailscaled" ] && [ -x "$BIN/tailscale" ]
for cycle in 1 2; do
    guard
    sock="$D/ts-${cycle}.sock"
    test ! -e "$sock"
    "$BIN/tailscaled" --tun=userspace-networking --state=mem: --socket="$sock" --port=0 --statedir="$D" >"$D/daemon-${cycle}.log" 2>&1 &
    pid=$!
    ready=0
    for delay in 1 2 3 4 5 6 7 8 9 10 11 12; do
        kill -0 "$pid" 2>/dev/null || { echo 'HOLD daemon exited'; exit 71; }
        if [ -S "$sock" ]; then ready=1;break;fi
        "$BB" sleep .5
    done
    [ "$ready" = 1 ] || { echo 'HOLD no local socket';exit 71; }
    ok=0
    for delay in 1 2 3; do
        if "$BB" timeout -k 1 4 "$BIN/tailscale" --socket="$sock" status --json >"$D/status-${cycle}.json" 2>"$D/status-${cycle}.err"; then
            if "$BB" grep -Eq '"BackendState":[[:space:]]*"(NeedsLogin|NoState|Stopped)"' "$D/status-${cycle}.json"; then ok=1;break;fi
        fi
        "$BB" sleep .5
    done
    [ "$ok" = 1 ] || { echo 'HOLD local backend status';exit 71; }
    # All identity-bearing fields must be explicitly null or empty. No real credentials.
    "$BB" grep -Eq '"TUN":[[:space:]]*false' "$D/status-${cycle}.json"
    "$BB" grep -Eq '"AuthURL":[[:space:]]*""' "$D/status-${cycle}.json"
    "$BB" grep -Eq '"Peer":[[:space:]]*(null|\{\})' "$D/status-${cycle}.json"
    "$BB" grep -Eq '"CurrentTailnet":[[:space:]]*null' "$D/status-${cycle}.json"
    "$BB" awk '/"TailscaleIPs":/ {seen++;if($0 !~ /"TailscaleIPs":[[:space:]]*(null|\[\])/){bad=1}} END{exit (!seen || bad)}' "$D/status-${cycle}.json"
    guard
    echo "PASS TAILSCALE_CYCLE_$cycle local socket, userspace backend, no credentials/peer/IP/default route"
    stop_child
    # Old socket may remain as inode but must not accept a connection.
    if "$BB" timeout -k 1 2 "$BIN/tailscale" --socket="$sock" status --json >/dev/null 2>&1; then
        echo 'HOLD old backend listener alive'; exit 71
    fi
    guard
done
echo 'PASS TAILSCALE_RESTART'
echo 'PASS TAILSCALE'
