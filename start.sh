#!/bin/bash
set -e

# Automatically remove Windows \r characters
sed -i 's/\r$//' "$0" 2>/dev/null || true

# Download and extract Tailscale static binaries (Root NOT required)
TAILSCALE_VERSION="1.74.0"
curl -fsSL "https://pkgs.tailscale.com/stable/tailscale_${TAILSCALE_VERSION}_amd64.tgz" -o tailscale.tgz
tar xzf tailscale.tgz --strip-components=1
rm tailscale.tgz

# Start Tailscale daemon in userspace mode with non-root writable paths
./tailscaled \
  --tun=userspace-networking \
  --socks5-server=localhost:1055 \
  --socket=/tmp/tailscaled.sock \
  --state=/tmp/tailscaled.state &

sleep 5

# Connect node to Tailscale network (must point to the custom socket path)
./tailscale --socket=/tmp/tailscaled.sock up --authkey=${TAILSCALE_AUTHKEY} --hostname=render-telegram-bot
# Prevent proxy variables from hijacking standard Telegram HTTP connections
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

# Execute Python main script cleanly
python main.py
