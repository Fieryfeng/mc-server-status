#!/bin/bash
set -e

# Install Tailscale in the lightweight container environment
curl -fsSL https://tailscale.com/install.sh | sh

# Start Tailscale daemon in userspace networking mode
tailscaled --tun=userspace-networking --socks5-server=localhost:1055 &
sleep 5

# Authenticate and connect to your Tailscale network
tailscale up --authkey=${TAILSCALE_AUTHKEY} --hostname=render-telegram-bot

# Run the Telegram bot script
python main.py