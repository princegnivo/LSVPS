import asyncio
import json
import logging
import os
import time
import uuid
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from . import config as C
from .browser import Browsers
from .server import start_server
from .state import State
from .stream import Streamer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
os.environ["DISPLAY"] = C.DISPLAY

st = State()
br = Browsers(st)
sm = Streamer()
PENDING = {}  # admin_id -> nom du champ en attente de texte

HELP = """LIVE STUDIO

Tape /menu pour piloter le live avec des boutons (recommandé).
Envoie directement une photo/vidéo/GIF -> visuel du haut.
Envoie un audio ou un vocal -> musique de fond en boucle.

Commandes texte encore disponibles si tu préfères:
/live_start /live_stop /status /shot /key rtmp://...
/title /ticker /disclaimer /clock on|off /bg #hex
/text texte | x=50 y=20 size=6 color=#fff bg=#0008
/layout 30 | /url ... | /reload | /zoom 120
/hide <sélecteur> | /unhide <sélecteur> | /overlay texte
/preset save|load|list|del nom | /reset
"""


def is_admin(u: Update):
    return bool(u.effective_user) and u.effective_user.id in C.ADMIN_IDS


def off(v):
    return v.strip().lower() in ("off", "none", "0", "")


# ---------------------------------------------------------------- boutons --
def kb(rows):
    return InlineKeyboardMarkup([[InlineKeyboardButton(t, callback_data=d) for t, d in row] for row in rows])


def main_menu():
    return kb([
        [("🔴 Live", "m:live"), ("📈 Site trading", "m:trade")],
        [("🖼️ Visuel / Musique", "m:visual"), ("✨ Décoration", "m:deco")],
        [("💾 Presets", "m:presets"), ("ℹ️ Statut", "m:status")],
    ])


async def render(q, menu_id):
    if menu_id == "m:root":
        await q.edit_message_text("Panneau de contrôle :", reply_markup=main_menu())

    elif menu_id == "m:live":
        txt = f"Live : {'EN COURS 🔴' if sm.running() else 'arrêté ⚪'}"
        await q.edit_message_text(txt, reply_markup=kb([
            [("⏹️ Arrêter" if sm.running() else "▶️ Démarrer", "a:live_toggle")],
            [("🔑 Définir la clé de stream", "ask:key"), ("📸 Capture", "a:shot")],
            [("⬅️ Retour", "m:root")]]))

    elif menu_id == "m:visual":
        med, mus = st.data["media"], st.data["music"]
        txt = ("Visuel du haut : " + (f"{med['type']} ({med['fit']})" if med else "aucun") +
               "\nMusique : " + (f"ON, volume {int(mus['volume'] * 100)}%" if mus else "aucune") +
               "\n\nEnvoie une photo/vidéo/GIF ou un audio dans ce chat pour les remplacer.")
        await q.edit_message_text(txt, reply_markup=kb([
            [("🔲 Mode cover", "a:fit:cover"), ("🔳 Mode contain", "a:fit:contain")],
            [("🔊 Son vidéo ON", "a:vsound:on"), ("🔇 Son vidéo OFF", "a:vsound:off")],
            [("🗑️ Supprimer le visuel", "a:media_off")],
            [("🔉 25%", "a:vol:25"), ("🔉 50%", "a:vol:50"), ("🔊 75%", "a:vol:75"), ("🔊 100%", "a:vol:100")],
            [("🔇 Couper la musique", "a:music_off")],
            [("⬅️ Retour", "m:root")]]))

    elif menu_id == "m:deco":
        d = st.data
        txt = (f"Titre : {d['title'] or '-'}\nBandeau : {d['ticker'] or '-'}\nAvertissement : {d['disclaimer'] or '-'}"
               f"\nHorloge : {'ON' if d['clock'] else 'OFF'}\nFond : {d['bg']}\nZone haute : {d['top_pct']}%"
               f"\nTextes posés : {len(d['texts'])}")
        await q.edit_message_text(txt, reply_markup=kb([
            [("✏️ Titre", "ask:title"), ("✏️ Bandeau", "ask:ticker")],
            [("✏️ Avertissement", "ask:disclaimer"), ("✏️ Couleur fond", "ask:bg")],
            [("🕒 Horloge ON", "a:clock:on"), ("🕒 Horloge OFF", "a:clock:off")],
            [("➕ Ajouter un texte", "ask:text"), ("🗑️ Vider les textes", "a:cleartexts")],
            [("⬆️ Zone haute +5%", "a:layout:5"), ("⬇️ Zone haute -5%", "a:layout:-5")],
            [("⬅️ Retour", "m:root")]]))

    elif menu_id == "m:trade":
        t = st.data["trade"]
        txt = (f"URL : {t['url']}\nZoom : {t['zoom']}%\nÉléments masqués : {len(t['hide'])}"
               f"\nBandeau overlay : {t['overlay'] or '-'}")
        await q.edit_message_text(txt, reply_markup=kb([
            [("✏️ Changer l'URL", "ask:url"), ("🔄 Recharger", "a:reload")],
            [("🔍 Zoom +10%", "a:zoom:10"), ("🔍 Zoom -10%", "a:zoom:-10")],
            [("🙈 Masquer un élément", "ask:hide"), ("👁️ Tout réafficher", "a:unhide_all")],
            [("📢 Bandeau overlay", "ask:overlay"), ("🚫 Retirer l'overlay", "a:overlay_off")],
            [("⬅️ Retour", "m:root")]]))

    elif menu_id == "m:presets":
        names = sorted(p.stem for p in C.PRESETS.glob("*.json"))
        rows = [[(n, f"a:preset_load:{n}"), ("🗑️", f"a:preset_del:{n}")] for n in names]
        rows.append([("💾 Sauvegarder l'état actuel", "ask:preset_save")])
        rows.append([("⬅️ Retour", "m:root")])
        await q.edit_message_text("Presets :" if names else "Aucun preset pour l'instant.", reply_markup=kb(rows))

    elif menu_id == "m:status":
        up = f"{int(time.time() - sm.since)}s" if sm.since else "-"
        last = "\n".join(list(sm.log)[-3:]) or "-"
        txt = (f"Live : {'EN COURS' if sm.running() else 'arrêté'} (uptime {up}, relances {sm.restarts})"
               f"\nZone haute : {st.data['top_pct']}%\nURL trading : {st.data['trade']['url']}\n\nLogs ffmpeg :\n{last}")
        await q.edit_message_text(txt, reply_markup=kb([[("⬅️ Retour", "m:root")]]))


ASK_PROMPTS = {
    "key": "Envoie l'URL complète de stream (rtmp://serveur/CLE).",
    "title": "Envoie le texte du titre (ou 'off' pour l'enlever).",
    "ticker": "Envoie le texte du bandeau défilant (ou 'off').",
    "disclaimer": "Envoie le texte d'avertissement (ou 'off').",
    "bg": "Envoie une couleur CSS, ex: #0b0f1a ou linear-gradient(...).",
    "text": "Envoie: texte | x=50 y=20 size=6 color=#ffffff bg=#0008 (x/y en %, size en vh).",
    "url": "Envoie la nouvelle URL de la page de trading.",
    "hide": "Envoie le sélecteur CSS de l'élément à masquer (ex: .balance-label).",
    "overlay": "Envoie le texte du bandeau overlay (ou 'off').",
    "preset_save": "Envoie le nom du preset (lettres/chiffres).",
}


async def do_action(action: str) -> str:
    if action == "live_toggle":
        await (sm.stop() if sm.running() else sm.start())
        return "m:live"
    if action == "shot":
        return "shot"
    if action.startswith("fit:"):
        if st.data["media"]:
            st.data["media"]["fit"] = action.split(":", 1)[1]
        st.save()
        return "m:visual"
    if action.startswith("vsound:"):
        if st.data["media"]:
            st.data["media"]["sound"] = action.endswith("on")
        st.save()
        return "m:visual"
    if action == "media_off":
        st.data["media"] = None
        st.save()
        return "m:visual"
    if action.startswith("vol:"):
        if st.data["music"]:
            st.data["music"]["volume"] = int(action.split(":", 1)[1]) / 100
        st.save()
        return "m:visual"
    if action == "music_off":
        st.data["music"] = None
        st.save()
        return "m:visual"
    if action.startswith("clock:"):
        st.data["clock"] = action.endswith("on")
        st.save()
        return "m:deco"
    if action == "cleartexts":
        st.data["texts"] = []
        st.save()
        return "m:deco"
    if action.startswith("layout:"):
        st.data["top_pct"] = max(10, min(70, st.data["top_pct"] + int(action.split(":", 1)[1])))
        st.save()
        await br.apply_layout()
        return "m:deco"
    if action == "reload":
        await br.reload("trade")
        return "m:trade"
    if action.startswith("zoom:"):
        st.data["trade"]["zoom"] = max(30, min(300, st.data["trade"]["zoom"] + int(action.split(":", 1)[1])))
        st.save()
        await br.apply_trade()
        return "m:trade"
    if action == "unhide_all":
        st.data["trade"]["hide"] = []
        st.save()
        await br.apply_trade()
        return "m:trade"
    if action == "overlay_off":
        st.data["trade"]["overlay"] = ""
        st.save()
        await br.apply_trade()
        return "m:trade"
    if action.startswith("preset_load:"):
        name = action.split(":", 1)[1]
        f = C.PRESETS / f"{name}.json"
        if f.exists():
            st.replace(json.loads(f.read_text()))
            await br.apply_layout()
            await br.goto(st.data["trade"]["url"])
        return "m:presets"
    if action.startswith("preset_del:"):
        f = C.PRESETS / f"{action.split(':', 1)[1]}.json"
        f.unlink(missing_ok=True)
        return "m:presets"
    return "m:root"


async def on_callback(u: Update, c: ContextTypes.DEFAULT_TYPE):
    q = u.callback_query
    if not is_admin(u):
        await q.answer()
        return
    await q.answer()
    data = q.data
    try:
        if data.startswith("m:"):
            await render(q, data)
        elif data.startswith("ask:"):
            field = data.split(":", 1)[1]
            PENDING[u.effective_user.id] = field
            await q.message.reply_text(ASK_PROMPTS.get(field, "Envoie la valeur."))
        elif data.startswith("a:"):
            action = data[2:]
            menu = await do_action(action)
            if menu == "shot":
                p = await sm.screenshot()
                with open(p, "rb") as f:
                    await q.message.reply_photo(f)
            else:
                await render(q, menu)
    except Exception as e:  # noqa
        await q.message.reply_text(f"Erreur: {e}"[:400])


async def h_start(u: Update, c):
    if is_admin(u):
        await u.message.reply_text(HELP, reply_markup=main_menu())


async def h_menu(u: Update, c):
    if is_admin(u):
        await u.message.reply_text("Panneau de contrôle :", reply_markup=main_menu())


# ---------------------------------------------------------- texte en attente --
async def apply_field(field, val, msg):
    if field == "key":
        sm.set_key(val)
        try:
            await msg.delete()
        except Exception:
            pass
        await msg.reply_text("Clé enregistrée (message supprimé).")
        return
    if field == "title":
        st.data["title"] = "" if off(val) else val
    elif field == "ticker":
        st.data["ticker"] = "" if off(val) else val
    elif field == "disclaimer":
        st.data["disclaimer"] = "" if off(val) else val
    elif field == "bg":
        st.data["bg"] = val
    elif field == "url":
        st.data["trade"]["url"] = val
        st.save()
        await br.goto(val)
        await msg.reply_text("Page chargée.", reply_markup=main_menu())
        return
    elif field == "hide":
        st.data["trade"]["hide"].append(val)
        st.save()
        await br.apply_trade()
        await msg.reply_text("Élément masqué.", reply_markup=main_menu())
        return
    elif field == "overlay":
        st.data["trade"]["overlay"] = "" if off(val) else val
        st.save()
        await br.apply_trade()
        await msg.reply_text("Bandeau mis à jour.", reply_markup=main_menu())
        return
    elif field == "text":
        txt, _, opts = val.partition("|")
        o = {"x": 50.0, "y": 50.0, "size": 6.0, "color": "#ffffff", "bg": "transparent"}
        for kv in opts.split():
            if "=" in kv:
                k, v = kv.split("=", 1)
                if k in o:
                    o[k] = float(v) if k in ("x", "y", "size") else v
        st.data["texts"].append({"id": uuid.uuid4().hex[:4], "text": txt.strip(), **o})
    elif field == "preset_save":
        name = "".join(ch for ch in val if ch.isalnum() or ch in "-_") or "preset"
        (C.PRESETS / f"{name}.json").write_text(json.dumps(st.data, ensure_ascii=False))
        await msg.reply_text(f"Preset '{name}' sauvegardé.", reply_markup=main_menu())
        return
    st.save()
    await msg.reply_text("Mis à jour ✅", reply_markup=main_menu())


async def on_text(u: Update, c):
    if not is_admin(u):
        return
    field = PENDING.pop(u.effective_user.id, None)
    if not field:
        return
    await apply_field(field, u.message.text.strip(), u.message)


async def on_media(u: Update, c):
    if not is_admin(u):
        return
    m = u.message
    try:
        if m.photo:
            obj, ext, typ = m.photo[-1], ".jpg", "image"
        elif m.animation:
            obj, ext, typ = m.animation, ".mp4", "video"
        elif m.video:
            obj, ext, typ = m.video, ".mp4", "video"
        elif m.audio:
            obj, ext, typ = m.audio, ".mp3", "audio"
        elif m.voice:
            obj, ext, typ = m.voice, ".ogg", "audio"
        elif m.document:
            mt = m.document.mime_type or ""
            typ = next((t for t in ("image", "video", "audio") if mt.startswith(t)), None)
            if not typ:
                return
            obj, ext = m.document, Path(m.document.file_name or "").suffix or ".bin"
        else:
            return
        f = await obj.get_file()
        name = f"{uuid.uuid4().hex[:8]}{ext}"
        await f.download_to_drive(C.MEDIA / name)
        url = f"/media/{name}"
        if typ == "audio":
            vol = (st.data["music"] or {}).get("volume", 0.5)
            st.data["music"] = {"url": url, "volume": vol}
            st.save()
            await m.reply_text("Musique définie, elle joue en boucle.", reply_markup=main_menu())
        else:
            st.data["media"] = {"type": typ, "url": url, "fit": "cover", "sound": False}
            st.save()
            await m.reply_text("Visuel du haut mis à jour.", reply_markup=main_menu())
    except Exception as e:  # noqa
        await m.reply_text(f"Erreur: {e} (limite Telegram: 20 Mo par fichier pour les bots)")


async def h_reset(u: Update, c):
    if is_admin(u):
        st.reset()
        await br.apply_layout()
        await u.message.reply_text("Tout est remis par défaut.", reply_markup=main_menu())


async def post_init(app):
    app.bot_data["runner"] = await start_server(st)
    await br.start()
    for admin in C.ADMIN_IDS:
        try:
            await app.bot.send_message(admin, "Live Studio prêt. Tape /menu", reply_markup=main_menu())
        except Exception:
            pass


async def post_shutdown(app):
    await sm.stop()
    await br.stop()
    await app.bot_data["runner"].cleanup()


def main():
    if not C.BOT_TOKEN or not C.ADMIN_IDS:
        raise SystemExit("Renseigne BOT_TOKEN et ADMIN_IDS dans .env")
    app = Application.builder().token(C.BOT_TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.add_handler(CommandHandler(["start", "help"], h_start))
    app.add_handler(CommandHandler("menu", h_menu))
    app.add_handler(CommandHandler("reset", h_reset))
    app.add_handler(CallbackQueryHandler(on_callback))
    media_filter = (filters.PHOTO | filters.VIDEO | filters.ANIMATION | filters.AUDIO
                    | filters.VOICE | filters.Document.ALL)
    app.add_handler(MessageHandler(media_filter, on_media))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()


if __name__ == "__main__":
    main()
