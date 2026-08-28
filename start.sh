#!/bin/bash
set -e

# Sanitize self from Windows carriage returns if pushed from Windows
sed -i 's/\r$//' "$0" 2>/dev/null || true

# Install Tailscale
curl -fsSL https://tailscale.com/install.sh | sh

# Start Tailscale daemon in userspace mode with SOCKS5 proxy enabled
tailscaled --tun=userspace-networking --socks5-server=localhost:1055 &
sleep 5

# Connect node to Tailscale network
tailscale up --authkey=${TAILSCALE_AUTHKEY} --hostname=render-telegram-bot

# Prevent proxy variables from hijacking standard Telegram HTTP connections
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

# Execute Python bot
python main.py
