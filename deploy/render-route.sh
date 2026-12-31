#!/usr/bin/env bash
set -euo pipefail

[[ $# == 1 && ( "$1" == blue || "$1" == green ) ]] || {
  echo 'usage: render-route.sh <blue|green>' >&2
  exit 2
}

# The whole route of this app: acb-route-publish moves the edge's HAProxy to this slot. Its hosts,
# limits and headers are the edge's own (vps-deploy, platform/edge/haproxy/config/conf/40-acb.cfg).
printf 'acb_slot: %s\n' "$1"
