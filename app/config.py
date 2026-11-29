import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _int(name, default):
    return int(os.getenv(name, default))


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
DISPLAY = os.getenv("DISPLAY_NUM", ":99")
WIDTH = _int("WIDTH", 1080)
HEIGHT = _int("HEIGHT", 1920)
FPS = _int("FPS", 30)
VIDEO_KBPS = _int("VIDEO_KBPS", 3000)
AUDIO_MODE = os.getenv("AUDIO_MODE", "pulse")
PULSE_SINK = os.getenv("PULSE_SINK", "live")
WEB_PORT = _int("WEB_PORT", 8765)
TRADE_URL = os.getenv("TRADE_URL", "https://pocketoption.com")

DATA = ROOT / "data"
MEDIA = DATA / "media"
PROFILES = DATA / "profiles"
PRESETS = DATA / "presets"
STATE_FILE = DATA / "state.json"
KEY_FILE = DATA / "stream.key"
WEB_DIR = ROOT / "web"
for d in (MEDIA, PROFILES, PRESETS):
    d.mkdir(parents=True, exist_ok=True)
