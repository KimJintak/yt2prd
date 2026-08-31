#!/usr/bin/env bash
# 저장소 루트 진입점 — 실제 로직은 스킬 안에 있다 (스킬만 배포해도 동작하도록)
exec "$(dirname "$0")/yt2prd/scripts/install.sh" "$@"
