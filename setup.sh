#!/usr/bin/env bash
# Installation sur Ubuntu 22.04 / 24.04
set -e
cd "$(dirname "$0")"
sudo apt update
sudo apt install -y ffmpeg xvfb xdotool pulseaudio pulseaudio-utils x11vnc python3-venv python3-pip tmux
python3 -m venv venv
venv/bin/pip install -U pip
venv/bin/pip install -r requirements.txt
venv/bin/playwright install --with-deps chromium
[ -f .env ] || cp .env.example .env
chmod +x run.sh scripts/*.sh
echo
echo "OK. Edite .env (BOT_TOKEN, ADMIN_IDS) puis lance: ./run.sh"
