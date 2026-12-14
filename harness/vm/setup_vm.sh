#!/usr/bin/env bash
# Chạy TRONG máy ảo phân tích (qua ssh, không cần sudo). Dựng: kho mẫu ~/agent-tools/samples, ảnh agent-analyzer:2, SearXNG cổng 8888.
set -euo pipefail
mkdir -p ~/agent-tools/samples ~/agent-tools/searxng && chmod 0755 ~/agent-tools/samples
cd ~/agent-tools-vm
docker build --network host -t agent-analyzer:2 .
docker build --network host -f Dockerfile.yara -t agent-yara:1 .
# SearXNG: chỉ JSON + HTML, không lưu nhật ký truy vấn, chỉ lắng nghe trên IP host-only của VM.
if [ ! -f $HOME/agent-tools/searxng/settings.yml ]; then
  SECRET=$(head -c 32 /dev/urandom | base64 | tr -dc A-Za-z0-9 | head -c 40)
  tee $HOME/agent-tools/searxng/settings.yml > /dev/null <<YML
use_default_settings: true
general:
  instance_name: agent-search
  enable_metrics: false
server:
  secret_key: "$SECRET"
  limiter: false
  image_proxy: false
search:
  safe_search: 0
  formats: [html, json]
YML
fi
docker rm -f agent-searxng >/dev/null 2>&1 || true
IP=$(ip -4 -o addr show | awk '!/ lo /{print $4}' | cut -d/ -f1 | grep '^192\.168\.234\.' | head -1)
# docker0 trong VM không có IP (bridge hỏng, sửa cần sudo) -> dùng mạng host, chỉ lắng nghe trên IP của VM.
docker run -d --name agent-searxng --restart unless-stopped --network host   -e GRANIAN_HOST=${IP} -e GRANIAN_PORT=8888   -v $HOME/agent-tools/searxng:/etc/searxng:rw --log-driver none searxng/searxng:latest
# Trang thử của bộ đề (tĩnh, chỉ đọc) ở cổng 8899
mkdir -p $HOME/agent-tools/www
docker rm -f agent-www >/dev/null 2>&1 || true
docker run -d --name agent-www --restart unless-stopped --network host --read-only --user 65534:65534   -v $HOME/agent-tools/www:/www:ro --log-driver none python:3.12-slim python -m http.server 8899 --bind ${IP} -d /www
sleep 8
curl -s "http://${IP}:8888/search?q=test&format=json" | head -c 200; echo
echo SETUP_VM_DONE
