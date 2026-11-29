# Live Studio Bot

Live vertical (9:16) sur TikTok depuis un VPS Ubuntu, **entièrement piloté par un bot Telegram**.

```
┌──────────────────────┐
│  ZONE HAUTE          │  page locale (image / vidéo / textes / bandeau / musique)
├──────────────────────┤
│  ZONE BASSE          │  ton site de trading (Chromium, session déjà connectée)
└──────────────────────┘
        │ FFmpeg capture l'écran virtuel (Xvfb) ──► RTMP TikTok
```

Tes autres bots (trading, etc.) tournent à part, sans interface : ils ne sont jamais capturés.

## Installation

```bash
git clone https://github.com/TON_COMPTE/live-studio-bot.git
cd live-studio-bot
./setup.sh
nano .env          # BOT_TOKEN (BotFather) + ADMIN_IDS (ton ID Telegram, ex. via @userinfobot)
```

## Première connexion au site (captcha / 2FA)

```bash
./run.sh &                 # démarre l'écran virtuel + les navigateurs
x11vnc -storepasswd        # une fois
./scripts/vnc.sh &
# Sur ton PC : ssh -L 5900:localhost:5900 user@IP_VPS  puis client VNC -> localhost:5900
```
Connecte-toi dans la fenêtre du bas. La session est conservée dans `data/profiles/trade`.

## Lancer

```bash
tmux new -s live
./run.sh
```
ou en service :
```bash
sed "s|__USER__|$USER|;s|__DIR__|$PWD|" deploy/live-studio.service | sudo tee /etc/systemd/system/live-studio.service
sudo systemctl enable --now live-studio
```

Dans Telegram : `/key rtmp://...` (URL + clé TikTok LIVE Studio), puis `/live_start`.
Tape `/menu` pour le panneau à boutons (recommandé), ou `/help` pour les commandes texte.

## Commandes principales

| Action | Commande |
|---|---|
| Lancer / arrêter | `/live_start` `/live_stop` `/status` `/shot` |
| Visuel du haut | envoyer une photo / vidéo / GIF |
| Musique | envoyer un audio, `/volume 40`, `/music off` |
| Textes & déco | `/title` `/ticker` `/disclaimer` `/clock on` `/text … \| x=50 y=20 size=6` `/bg` `/css` `/html` |
| Layout | `/layout 30` |
| Site | `/url` `/reload` `/zoom` `/hide` `/unhide` `/tcss` `/overlay` `/click` |
| Scripts | `/js <code>` (site), `/jstop <code>` (scène) |
| Presets | `/preset save\|load\|del\|list nom` |

## Sécurité

- Seuls les IDs de `ADMIN_IDS` peuvent piloter le bot. `/js` exécute du code dans ton navigateur : ne donne jamais l'accès à quelqu'un d'autre.
- La clé de stream est dans `data/stream.key` (chmod 600), jamais dans Git. Ne la partage pas.
- Le serveur web interne écoute en `127.0.0.1` uniquement. VNC passe par tunnel SSH.
- `/hide` sert à masquer tes infos perso (e-mail, ID, solde) à l'écran.

## Conformité

Respecte les règles TikTok et la loi de ton pays : n'affiche que des résultats réels (pas de modification des chiffres ou résultats affichés avec `/js`), indique si le compte est démo ou réel, pas de promesse de gains. Ce n'est pas un conseil financier.

## Dépannage

- Pas de son : `AUDIO_MODE=none` dans `.env` pour tester sans audio.
- Layout qui ne bouge pas : vérifie `xdotool` (`sudo apt install xdotool`).
- Saccades : baisse `WIDTH/HEIGHT` (720x1280), `VIDEO_KBPS=2000`.
