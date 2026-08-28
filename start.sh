#!/bin/bash
set -e

# Install Tailscale
curl -fsSL https://tailscale.com/install.sh | sh

# Start Tailscale in userspace networking mode
tailscaled --tun=userspace-networking --socks5-server=localhost:1055 &
sleep 5

# Connect to Tailscale network
tailscale up --authkey=${TAILSCALE_AUTHKEY} --hostname=render-telegram-bot

# Unset proxy variables for Python so Telegram API connections route normally
unset HTTP_PROXY
unset HTTPS_PROXY
unset ALL_PROXY
unset http_proxy
unset https_proxy
unset all_proxy

# Start your Python application
python main.py
