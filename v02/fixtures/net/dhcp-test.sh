#!/bin/sh
set -eu
. /opt/aria-v02/net/common.sh
D=/run/aria-v02-dhcp
[ -d "$D" ]
exec >"$D/result.txt" 2>&1
guard
pid=''
pair=0
cleanup() {
    stop_child
    if [ "$pair" = 1 ] && pair_only; then
        "$BB" ip link delete lab0 > /dev/null 2>&1 || :
    fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
# BusyBox ip names peer implicitly veth0 when the namespace has only lo.
"$BB" ip link add lab0 type veth
pair=1
pair_only || { echo 'HOLD unexpected veth pair';pair_diag;exit 72; }
"$BB" ip addr add 192.0.2.1/24 dev lab0
/opt/aria-v02/net/veth-tx-off
"$BB" ip link set lab0 up
"$BB" ip link set veth0 up
for cycle in 1 2; do
    pair_only || { echo 'HOLD non-isolated veth test';pair_diag;exit 72; }
    "$BB" rm -f "$D/lease.txt"
    /opt/j6-lab/bin/unudhcpd -i lab0 -s 192.0.2.1 -c 192.0.2.30 >"$D/daemon-${cycle}.log" 2>&1 &
    pid=$!
    "$BB" sleep .3
    kill -0 "$pid" 2>/dev/null || { echo 'HOLD DHCP server exited';exit 72; }
    "$BB" timeout -k 1 10 "$BB" udhcpc -f -v -q -B -n -t 3 -T 2 -i veth0 -p "$D/client-${cycle}.pid" -s /opt/aria-v02/net/dhcp-hook.sh >"$D/client-${cycle}.log" 2>&1 ||
        { echo 'HOLD DHCP lease timeout'; "$BB" cat "$D/client-${cycle}.log";exit 72; }
    [ -f "$D/lease.txt" ]
    actual=$("$BB" cat "$D/lease.txt")
    expected=$(printf 'ip=192.0.2.30\nrouter=\ndns=\nsubnet=255.255.255.0')
    [ "$actual" = "$expected" ] || { echo "HOLD unexpected options"; "$BB" cat "$D/lease.txt";exit 72; }
    pair_only || { echo 'HOLD post-lease veth topology';pair_diag;exit 72; }
    echo "PASS DHCP_CYCLE_$cycle fixed lease 192.0.2.30/24, no gateway/DNS/default route"
    stop_child
    "$BB" sleep .2
done
"$BB" ip link delete lab0
pair=0
guard
echo 'PASS DHCP_RESTART'
echo 'PASS DHCP'
