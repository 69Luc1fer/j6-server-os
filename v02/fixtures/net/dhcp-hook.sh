#!/bin/sh
set -eu
# Deliberately never configure IP, DNS, route, or host state.
case "${1:-}" in
 bound) umask 022; printf 'ip=%s\nrouter=%s\ndns=%s\nsubnet=%s\n' "${ip-}" "${router-}" "${dns-}" "${subnet-}" > /run/aria-v02-dhcp/lease.txt ;;
 *) ;;
esac
