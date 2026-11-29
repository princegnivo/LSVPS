from aiohttp import web
from . import config as C


def make_app(state):
    app = web.Application()
    app["state"] = state

    async def get_state(req):
        return web.json_response(req.app["state"].data, headers={"Cache-Control": "no-store"})

    app.router.add_get("/state", get_state)
    app.router.add_static("/media", C.MEDIA)
    app.router.add_static("/", C.WEB_DIR)
    return app


async def start_server(state):
    runner = web.AppRunner(make_app(state))
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", C.WEB_PORT)  # local uniquement
    await site.start()
    return runner
