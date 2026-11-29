#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
set -a; [ -f .env ] && source .env; set +a
export DISPLAY="${DISPLAY_NUM:-:99}"

if ! pgrep -x Xvfb >/dev/null; then
  Xvfb "$DISPLAY" -screen 0 "${WIDTH:-1080}x${HEIGHT:-1920}x24" -nolisten tcp &
  sleep 2
fi

if [ "${AUDIO_MODE:-pulse}" = "pulse" ]; then
  pulseaudio --check 2>/dev/null || pulseaudio -D --exit-idle-time=-1
  pactl list short sinks | grep -q "${PULSE_SINK:-live}" || \
    pactl load-module module-null-sink sink_name="${PULSE_SINK:-live}"
fi

exec venv/bin/python -m app.main
