import asyncio
import os
import time
from collections import deque
from . import config as C


class Streamer:
    def __init__(self):
        self.want = False
        self.task = None
        self.proc = None
        self.since = None
        self.restarts = 0
        self.log = deque(maxlen=12)

    def url(self):
        if os.getenv("STREAM_URL"):
            return os.getenv("STREAM_URL")
        return C.KEY_FILE.read_text().strip() if C.KEY_FILE.exists() else ""

    def set_key(self, url):
        C.KEY_FILE.write_text(url.strip())
        os.chmod(C.KEY_FILE, 0o600)

    def _cmd(self, url):
        c = ["ffmpeg", "-hide_banner", "-loglevel", "warning",
             "-f", "x11grab", "-framerate", str(C.FPS), "-video_size", f"{C.WIDTH}x{C.HEIGHT}",
             "-draw_mouse", "0", "-i", f"{C.DISPLAY}.0"]
        if C.AUDIO_MODE == "pulse":
            c += ["-f", "pulse", "-i", f"{C.PULSE_SINK}.monitor"]
        else:
            c += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        k = C.VIDEO_KBPS
        c += ["-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency",
              "-b:v", f"{k}k", "-maxrate", f"{k}k", "-bufsize", f"{k * 2}k",
              "-g", str(C.FPS * 2), "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-f", "flv", url]
        return c

    async def start(self):
        url = self.url()
        if not url:
            raise RuntimeError("Aucune clé de stream. Utilise /key rtmp://.../CLE")
        if self.task and not self.task.done():
            raise RuntimeError("Le live tourne déjà.")
        self.want = True
        self.task = asyncio.create_task(self._run())

    async def _run(self):
        while self.want:
            url = self.url()
            self.proc = await asyncio.create_subprocess_exec(
                *self._cmd(url), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
            self.since = time.time()
            async for line in self.proc.stderr:
                self.log.append(line.decode(errors="ignore").strip().replace(url, "***"))
            await self.proc.wait()
            if self.want:
                self.restarts += 1
                await asyncio.sleep(5)  # coupure: on relance
        self.since = None

    async def stop(self):
        self.want = False
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
        if self.task:
            try:
                await asyncio.wait_for(self.task, 10)
            except Exception:
                self.task.cancel()

    def running(self):
        return bool(self.proc and self.proc.returncode is None)

    async def screenshot(self, path="/tmp/shot.jpg"):
        p = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size", f"{C.WIDTH}x{C.HEIGHT}",
            "-i", f"{C.DISPLAY}.0", "-frames:v", "1", path)
        await p.wait()
        return path
