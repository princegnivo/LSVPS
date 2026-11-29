import asyncio
import os
import subprocess
from playwright.async_api import async_playwright
from . import config as C

TWEAK_JS = """(cfg)=>{
 let s=document.getElementById('__live_css');
 if(!s){s=document.createElement('style');s.id='__live_css';(document.head||document.documentElement).appendChild(s);}
 s.textContent=cfg.hide.map(h=>h+'{display:none!important}').join('\\n')+'\\n'+(cfg.css||'');
 document.documentElement.style.zoom=cfg.zoom/100;
 let o=document.getElementById('__live_ovl');
 if(cfg.overlay){
   if(!o){o=document.createElement('div');o.id='__live_ovl';
     o.style.cssText='position:fixed;left:0;right:0;bottom:0;z-index:2147483647;background:rgba(0,0,0,.75);color:#fff;font:700 20px system-ui;text-align:center;padding:8px;pointer-events:none';
     document.documentElement.appendChild(o);}
   o.textContent=cfg.overlay;
 } else if(o){o.remove();}
}"""


class Browsers:
    def __init__(self, state):
        self.st = state
        self.pw = None
        self.ctx = {}
        self.page = {}
        self._task = None

    def _geom(self):
        top = int(C.HEIGHT * self.st.data["top_pct"] / 100)
        return top, C.HEIGHT - top

    async def _launch(self, name, url, x, y, w, h):
        env = {**os.environ, "DISPLAY": C.DISPLAY}
        if C.AUDIO_MODE == "pulse":
            env["PULSE_SINK"] = C.PULSE_SINK
        args = ["--autoplay-policy=no-user-gesture-required", "--no-first-run", "--disable-infobars",
                "--disable-gpu", "--force-device-scale-factor=1", f"--class={name}",
                f"--window-position={x},{y}", f"--window-size={w},{h}", f"--app={url}"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.append("--no-sandbox")
        ctx = await self.pw.chromium.launch_persistent_context(
            str(C.PROFILES / name), headless=False, no_viewport=True, env=env,
            args=args, ignore_default_args=["--enable-automation"])
        await asyncio.sleep(1.5)
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        self.ctx[name], self.page[name] = ctx, page

    async def start(self):
        self.pw = await async_playwright().start()
        top, bot = self._geom()
        await self._launch("scene", f"http://127.0.0.1:{C.WEB_PORT}/scene.html", 0, 0, C.WIDTH, top)
        await self._launch("trade", self.st.data["trade"]["url"], 0, top, C.WIDTH, bot)
        self.page["trade"].on("domcontentloaded", lambda _: asyncio.create_task(self.apply_trade()))
        await self.apply_layout()
        self._task = asyncio.create_task(self._loop())

    async def _loop(self):
        while True:  # SPA qui réécrit le DOM: on ré-applique régulièrement
            await asyncio.sleep(8)
            await self.apply_trade()

    def _xdo(self, name, x, y, w, h):
        env = {**os.environ, "DISPLAY": C.DISPLAY}
        for flag in ("--class", "--classname"):
            subprocess.run(["xdotool", "search", flag, name, "windowmove", str(x), str(y),
                            "windowsize", str(w), str(h)], env=env, check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    async def apply_layout(self):
        top, bot = self._geom()
        self._xdo("scene", 0, 0, C.WIDTH, top)
        self._xdo("trade", 0, top, C.WIDTH, bot)

    async def apply_trade(self):
        try:
            await self.page["trade"].evaluate(TWEAK_JS, self.st.data["trade"])
        except Exception:
            pass

    async def goto(self, url):
        await self.page["trade"].goto(url)

    async def reload(self, which="trade"):
        await self.page[which].reload()

    async def run_js(self, which, code):
        res = await self.page[which].evaluate(code)
        return str(res)[:500]

    async def click(self, selector):
        await self.page["trade"].click(selector, timeout=5000)

    async def stop(self):
        for c in self.ctx.values():
            await c.close()
        if self.pw:
            await self.pw.stop()
