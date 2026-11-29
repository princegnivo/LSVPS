import copy
import json
from . import config as C

DEFAULT = {
    "top_pct": 30,            # % de la hauteur pour la zone haute
    "bg": "#0b0f1a",
    "media": None,            # {"type": image|video, "url": "/media/x.jpg", "fit": "cover", "sound": False}
    "music": None,            # {"url": "...", "volume": 0.5}
    "title": "",
    "ticker": "",
    "disclaimer": "",
    "clock": False,
    "texts": [],              # [{id, text, x, y, size, color, bg}]
    "css": "",                # CSS perso de la scène
    "html": "",               # HTML perso de la scène
    "trade": {"url": C.TRADE_URL, "zoom": 100, "hide": [], "css": "", "overlay": ""},
    "rev": 0,
}


def _merge(new):
    base = copy.deepcopy(DEFAULT)
    trade = base["trade"]
    base.update({k: v for k, v in new.items() if k != "trade"})
    trade.update(new.get("trade", {}))
    base["trade"] = trade
    return base


class State:
    def __init__(self):
        self.data = copy.deepcopy(DEFAULT)
        if C.STATE_FILE.exists():
            try:
                self.data = _merge(json.loads(C.STATE_FILE.read_text()))
            except Exception:
                pass

    def save(self):
        self.data["rev"] += 1
        C.STATE_FILE.write_text(json.dumps(self.data, ensure_ascii=False, indent=1))

    def replace(self, new):
        rev = self.data["rev"]
        self.data = _merge(new)
        self.data["rev"] = rev
        self.save()

    def reset(self):
        self.replace({})
