# Sourced by fixed test runners. Never use arbitrary network/device paths.
set -eu
export PATH=/aria-bin:/bin:/usr/bin:/usr/sbin:/sbin
umask 022
BB=/bin/busybox
names() {
    "$BB" awk -F: 'NR>2 {gsub(/[[:space:]]/,"",$1);print $1}' /proc/net/dev | "$BB" sort
}
namespace_ok() {
    self=$("$BB" readlink /proc/self/ns/net) || return 1
    case "$self" in net:\[*\]) ;; *) return 1;; esac
    # PID1 may be inaccessible after dropping privileges; never assume same namespace if readable.
    if parent=$("$BB" readlink /proc/1/ns/net 2>/dev/null); then
        [ "$self" != "$parent" ] || return 1
    fi
}
sit0_safe() {
    link=$("$BB" ip link show dev sit0) || return 1
    printf '%s\n' "$link" | "$BB" grep -Eq '^[0-9]+: sit0@NONE: <NOARP> .*state DOWN( |$)' || return 1
    printf '%s\n' "$link" | "$BB" grep -Eq '^[[:space:]]+link/sit 0\.0\.0\.0 brd 0\.0\.0\.0( |$)' || return 1
    addrs=$("$BB" ip addr show dev sit0) || return 1
    printf '%s\n' "$addrs" | "$BB" awk '/^[[:space:]]+inet6?[[:space:]]/ {bad=1} END {exit bad+0}'
}
no_default() {
    "$BB" awk 'NR>1 && $2=="00000000" {bad=1} END {exit bad+0}' /proc/net/route
}
lo_only() {
    namespace_ok || return 1
    case "$(names)" in
        lo) ;;
        "$(printf 'lo\nsit0')") sit0_safe || return 1;;
        *) return 1;;
    esac
    no_default || return 1
    r4=$("$BB" ip -4 route) || return 1
    [ -z "$r4" ] || return 1
    r6=$("$BB" ip -6 route) || return 1
    printf '%s\n' "$r6" | "$BB" awk 'NF && !($1=="local" && $2=="::1" && $3=="dev" && $4=="lo") {bad=1} END {exit bad+0}'
}
pair_only() {
    namespace_ok || { echo 'PAIR_HOLD namespace'; return 1; }
    case "$(names)" in
        "$(printf 'lab0\nlo\nveth0')") ;;
        "$(printf 'lab0\nlo\nsit0\nveth0')") sit0_safe || { echo 'PAIR_HOLD sit0';return 1; };;
        *) echo 'PAIR_HOLD interface set';return 1;;
    esac
    no_default || { echo 'PAIR_HOLD IPv4 default';return 1; }
    # Allow only the documented fixture's connected IPv4 route.
    "$BB" awk 'NR>1 && ($1!="lab0" || toupper($2)!="000200C0" || $3!="00000000" || toupper($8)!="00FFFFFF"){bad=1} END{exit bad+0}' /proc/net/route || { echo 'PAIR_HOLD IPv4 connected route';return 1; }
    # The veth endpoints may acquire automatic link-local IPv6 routes and
    # per-device kernel multicast routes. Neither may specify a gateway or
    # external devices; no default or global-unicast IPv6 route is allowed.
    r6=$("$BB" ip -6 route) || { echo 'PAIR_HOLD route query';return 1; }
    printf '%s\n' "$r6" | "$BB" awk '
        function own(x){return (x=="lab0" || x=="veth0")}
        function localdev(x){return (own(x) || x=="lo")}
        !NF {next}
        /(^|[[:space:]])(via|default|nexthop)([[:space:]]|$)/ {bad=1;next}
        $1=="local" && ($2=="::1" || $2=="::1/128") && $3=="dev" && $4=="lo" {next}
        $1=="fe80::/64" && $2=="dev" && own($3) {next}
        $1=="local" && tolower($2)~/^fe[89ab][0-9a-f]:/ && $3=="dev" && own($4) {next}
        $1=="multicast" && $2=="ff00::/8" && $3=="dev" && localdev($4) {next}
        $1=="ff00::/8" && $2=="dev" && localdev($3) {next}
        {bad=1}
        END {exit bad+0}' || { echo 'PAIR_HOLD IPv6 route';return 1; }
}
pair_diag() {
    echo 'DHCP_NET_DIAGNOSTICS_BEGIN'
    "$BB" readlink /proc/self/ns/net || :
    "$BB" readlink /proc/1/ns/net || :
    "$BB" cat /proc/net/dev || :
    "$BB" cat /proc/net/route || :
    "$BB" ip link show || :
    "$BB" ip addr show || :
    "$BB" ip -4 route || :
    "$BB" ip -6 route || :
    echo 'DHCP_NET_DIAGNOSTICS_END'
}
guard() { lo_only || { echo 'HOLD non-isolated network namespace'; exit 70; }; }
stop_child() {
    [ -n "${pid:-}" ] || return 0
    kill "$pid" 2>/dev/null || :
    for i in 1 2 3 4 5 6 7 8 9 10; do
        kill -0 "$pid" 2>/dev/null || break
        "$BB" sleep .2
    done
    if kill -0 "$pid" 2>/dev/null; then
        kill -9 "$pid" 2>/dev/null || :
    fi
    wait "$pid" 2>/dev/null || :
    pid=''
}
