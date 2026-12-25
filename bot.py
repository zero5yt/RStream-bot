import asyncio
import hashlib
import hmac
import mimetypes
import os
import re
from urllib.parse import quote

from aiohttp import web
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.types import MessageMediaDocument

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = int(os.environ["CHANNEL_ID"])  # hal. -1001234567890
SECRET = os.environ["SECRET"].encode()
PORT = int(os.environ.get("PORT", "8080"))

BASE_URL = os.environ.get("BASE_URL") or os.environ.get("RAILWAY_PUBLIC_DOMAIN", "")
BASE_URL = BASE_URL.strip().rstrip("/")
if BASE_URL and not BASE_URL.startswith("http"):
    BASE_URL = "https://" + BASE_URL

CHUNK = 512 * 1024  # dapat hatiin nang eksakto ang 1 MB (rule ng Telegram)


def sign(msg_id):
    return hmac.new(SECRET, str(msg_id).encode(), hashlib.sha256).hexdigest()[:20]


def file_name(msg):
    name = msg.file.name
    if not name:
        ext = mimetypes.guess_extension(msg.file.mime_type or "") or ".bin"
        name = f"file_{msg.id}{ext}"
    return re.sub(r'[\r\n"\\/]', "_", name)


def links(msg):
    tail = f"{msg.id}/{sign(msg.id)}/{quote(file_name(msg), safe='')}"
    return f"{BASE_URL}/stream/{tail}", f"{BASE_URL}/dl/{tail}"


def parse_range(header, size):
    """Ibalik ang (start, end, partial). ValueError kapag hindi kayang ibigay."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or m.groups() == ("", ""):
        return 0, size - 1, False
    first, last = m.groups()
    if first == "":  # huling N bytes
        if int(last) == 0:
            raise ValueError
        return max(size - int(last), 0), size - 1, True
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start >= size or start > end:
        raise ValueError
    return start, end, True


async def serve(request):
    client = request.app["client"]
    mode = request.match_info["mode"]
    msg_id = int(request.match_info["msg_id"])
    if not hmac.compare_digest(request.match_info["sig"].encode(), sign(msg_id).encode()):
        raise web.HTTPForbidden(text="Invalid link")

    msg = await client.get_messages(CHANNEL_ID, ids=msg_id)
    if not msg or not isinstance(msg.media, MessageMediaDocument):
        raise web.HTTPNotFound(text="Wala na ang file")

    size = msg.file.size
    try:
        start, end, partial = parse_range(request.headers.get("Range"), size)
    except ValueError:
        raise web.HTTPRequestRangeNotSatisfiable(headers={"Content-Range": f"bytes */{size}"})

    disposition = "inline" if mode == "stream" else "attachment"
    headers = {
        "Content-Type": msg.file.mime_type or "application/octet-stream",
        "Content-Length": str(end - start + 1),
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(file_name(msg), safe='')}",
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
    }
    # Hinaharang ng "sandbox" ang video player ng Chrome, kaya sa ibang file lang.
    if not headers["Content-Type"].startswith(("video/", "audio/")):
        headers["Content-Security-Policy"] = "sandbox"
    if partial:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    response = web.StreamResponse(status=206 if partial else 200, headers=headers)
    await response.prepare(request)
    if request.method == "HEAD":
        return response

    skip = start % CHUNK
    remaining = end - start + 1
    try:
        async for chunk in client.iter_download(
            msg.media, offset=start - skip, request_size=CHUNK, file_size=size
        ):
            data = bytes(chunk[skip:skip + remaining])
            skip = 0
            await response.write(data)
            remaining -= len(data)
            if remaining <= 0:
                break
    except ConnectionError:
        pass  # isinara ng viewer ang player o download
    return response


def make_app(client):
    app = web.Application()
    app["client"] = client
    app.router.add_get("/", lambda r: web.Response(text="OK"))
    app.router.add_get(r"/{mode:stream|dl}/{msg_id:\d+}/{sig}/{name}", serve)
    return app


async def on_upload(event):
    msg = event.message
    if not isinstance(msg.media, MessageMediaDocument):
        return
    if not BASE_URL:
        await event.reply("Wala pang domain. Mag-Generate Domain sa Railway, tapos redeploy.")
        return
    stream, download = links(msg)
    await event.reply(
        f"{file_name(msg)}\n\nMP4 / Stream:\n{stream}\n\nDirect Download:\n{download}",
        link_preview=False,
        parse_mode=None,
    )


async def on_start(event):
    await event.reply(
        "Gumagana ang bot. Mag-upload ng video o file sa storage channel "
        "at magre-reply ako doon ng stream at download link."
    )


async def main():
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    client.add_event_handler(on_upload, events.NewMessage(chats=CHANNEL_ID))
    client.add_event_handler(
        on_start,
        events.NewMessage(incoming=True, pattern=r"^/start", func=lambda e: e.is_private),
    )
    await client.start(bot_token=BOT_TOKEN)

    runner = web.AppRunner(make_app(client))
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    print(f"Bot running, port {PORT}, base URL: {BASE_URL or '(wala pa)'}", flush=True)
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
