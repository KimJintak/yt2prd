#!/usr/bin/env bash
# .skill 패키지 빌드 — 결과물: yt2prd.skill
set -e
cd "$(dirname "$0")"
rm -f yt2prd.skill
zip -r -X yt2prd.skill yt2prd -x '*.DS_Store' > /dev/null
echo "빌드 완료: yt2prd.skill"
unzip -l yt2prd.skill
