#!/bin/sh
set -eu
Q=/bin/busybox
D=/run/aria-v02-bot-ptz
stage=network-identity
setup_failure(){
  rc=$?
  [ "$rc" -ne 0 ] || return 0
  [ ! -s "$D/result.txt" ] || return 0
  {
    printf 'HOLD setup stage=%s rc=%s\n' "$stage" "$rc"
    if [ "$stage" = private-home-mount ]; then
      printf 'self_mount_ns='; $Q readlink /proc/self/ns/mnt || :
      printf 'pid1_mount_ns='; $Q readlink /proc/1/ns/mnt || :
      printf 'home_fd_mnt_id='; $Q awk '/^mnt_id:/{print $2}' /proc/$$/fdinfo/9 2>/dev/null || :
      printf 'home_mountinfo_rows:\n'; $Q awk '$5=="/home"{print}' /proc/self/mountinfo || :
      printf 'home_stat_fs='; $Q stat -f -c %T /home || :
    fi
  } > "$D/result.txt.tmp" || :
  $Q chmod 644 "$D/result.txt.tmp" 2>/dev/null || :
  $Q mv "$D/result.txt.tmp" "$D/result.txt" 2>/dev/null || :
}
trap setup_failure EXIT
# PrivateNetwork=yes supplies isolated loopback. A dormant kernel SIT fallback
# is benign ONLY with exact name/link type, DOWN flags and no assigned IPs.
self=$($Q readlink /proc/self/ns/net)
[ -n "$self" ]
if host=$($Q readlink /proc/1/ns/net 2>/dev/null); then
  [ "$self" != "$host" ] || exit 71
fi
stage=network-interfaces
links=$($Q ip link show)
# Trust rtnetlink rather than /proc/net/dev: some trimmed kernel profiles
# omit that procfs table. Reject all unknown interfaces or duplicate names.
printf '%s\n' "$links" | $Q awk '
  /^[0-9]+:/ {
    if ($2=="lo:") lo++
    else if ($2=="sit0@NONE:") {sit++; if ($3!="<NOARP>" || $0!~/state DOWN([[:space:]]|$)/) bad=1}
    else bad=1
  }
  END {exit !(lo==1 && sit<=1 && !bad)}'
if printf '%s\n' "$links" | $Q grep -Fq 'sit0@NONE:'; then
  stage=sit0-inert
  sit=$($Q ip addr show dev sit0)
  printf '%s\n' "$sit" | $Q grep -Eq '^[0-9]+: sit0@NONE: <NOARP> .*state DOWN([[:space:]]|$)'
  printf '%s\n' "$sit" | $Q grep -Eq '^[[:space:]]+link/sit 0\.0\.0\.0([[:space:]]|$)'
  ! printf '%s\n' "$sit" | $Q grep -Eq '^[[:space:]]+inet6?[[:space:]]'
fi
stage=network-routes
v4=$($Q ip -4 route)
[ -z "$v4" ]
# Kernel may show the local IPv6 ::1 route; forbid any other route, including default.
v6=$($Q ip -6 route)
printf '%s\n' "$v6" | $Q awk 'NF && !($1=="local" && ($2=="::1" || $2=="::1/128") && $3=="dev" && $4=="lo") {bad=1} END{exit bad}'
stage=loopback-alias
$Q ip link set lo up
$Q ip addr add 10.23.41.5/32 dev lo
stage=private-home-mount
# Do not write even synthetic files until systemd's /home tmpfs is proven.
# Open /home read-only and obtain the mount ID of the effective topmost
# filesystem from that descriptor. Compare exact ID, path, fs type, and rw
# options, not arbitrary lower mounts hidden by systemd's namespace.
exec 9< /home
home_mnt_id=$($Q awk '/^mnt_id:/{print $2}' /proc/$$/fdinfo/9)
case "$home_mnt_id" in ''|*[!0-9]*) exit 72;; esac
$Q awk -v id="$home_mnt_id" '$1==id && $5=="/home"{n++; if ($6!~/^rw(,|$)/) bad=1; for(i=7;i<=NF;i++)if($i=="-"){if($(i+1)!="tmpfs")bad=1; found++}} END{exit !(n==1 && found==1 && !bad)}' /proc/self/mountinfo
exec 9<&-
mountself=$($Q readlink /proc/self/ns/mnt)
[ -n "$mountself" ]
if mounthost=$($Q readlink /proc/1/ns/mnt 2>/dev/null); then
  [ "$mountself" != "$mounthost" ] || exit 72
fi
[ ! -e /home/user ] && [ ! -L /home/user ]
stage=synthetic-mkdir
$Q mkdir -p /home/user "$D/work"
stage=synthetic-dir-mode
$Q chmod 700 /home/user "$D/work"
$Q chmod 755 "$D"
stage=synthetic-config-write
printf '%s\n' '{"CAMERA_HOST":"10.23.41.5:38080","CAMERA_USER":"lab","CAMERA_PASS":"synthetic"}' > /home/user/config.json
stage=synthetic-file-mode
$Q chmod 600 /home/user/config.json
stage=synthetic-chown
$Q chown -R 1000:1000 /home/user "$D/work"
$Q chown 1000:1000 "$D"
stage=privilege-drop
/opt/aria-v02/bot-ptz/mock --drop /bin/sh /opt/aria-v02/bot-ptz/test.sh
