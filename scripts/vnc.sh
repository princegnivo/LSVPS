#!/usr/bin/env bash
# Pour te connecter VISUELLEMENT au site (captcha, 2FA) la première fois.
# 1) x11vnc -storepasswd   (une seule fois)
# 2) ./scripts/vnc.sh
# 3) Sur ton PC: ssh -L 5900:localhost:5900 user@IP_VPS  puis client VNC sur localhost:5900
set -a; [ -f "$(dirname "$0")/../.env" ] && source "$(dirname "$0")/../.env"; set +a
exec x11vnc -display "${DISPLAY_NUM:-:99}" -localhost -forever -usepw
