#!/usr/bin/env python3
"""Two small services for the revocations, in one program.

/files/NAME                 shelf for the tails files: the Issuer leaves them, the Holder takes them
/last-change?registry=ID    when a revocation registry changed, read from the Indy nodes
"""
import hashlib
import time
from pathlib import Path

import indy_vdr
from aiohttp import ClientSession, web

SHELF = Path.home() / ".indy_client" / "shelf"
GENESIS = "http://host.docker.internal:9000/genesis"


def place(request):
    return SHELF / hashlib.sha256(request.match_info["name"].encode()).hexdigest()


async def leave(request):
    form = await request.post()
    place(request).write_bytes(form["tails"].file.read())
    return web.Response()


async def take(request):
    file = place(request)
    return web.FileResponse(file) if file.exists() else web.Response(status=404)


async def last_change(request):
    question = indy_vdr.ledger.build_get_revoc_reg_request(
        None, request.query["registry"], int(time.time()))
    answer = await request.app["nodes"].submit_request(question)
    return web.json_response({"time": answer["data"]["txnTime"]})


async def meet_the_nodes(app):
    async with ClientSession() as session:
        async with session.get(GENESIS) as answer:
            app["nodes"] = await indy_vdr.open_pool(transactions=await answer.text())


SHELF.mkdir(parents=True, exist_ok=True)
server = web.Application(client_max_size=64 * 1024**2)
server.add_routes([web.put("/files/{name}", leave), web.get("/files/{name}", take),
                   web.get("/last-change", last_change)])
server.on_startup.append(meet_the_nodes)
web.run_app(server, port=6543)
