"""The only way out of a sandbox: CONNECT to api.anthropic.com, nothing else.

`serve` runs on the host and listens on a unix socket inside the run folder. `forward` runs in
the sandbox's empty network namespace and relays 127.0.0.1:8080 to that socket.
"""
import asyncio
import os
import sys
import urllib.parse

ALLOWED = {"api.anthropic.com:443"}


async def pump(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        writer.close()


async def serve(sock, log):
    async def handle(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            method, target = head.split(b" ")[:2]
            target = target.decode()
        except Exception:
            writer.close()
            return
        ok = method == b"CONNECT" and target in ALLOWED
        with open(log, "a") as f:
            f.write(f"{'allow' if ok else 'BLOCK'} {method.decode()} {target}\n")
        if not ok:
            writer.write(b"HTTP/1.1 403 Blocked by the experiment sandbox\r\n\r\n")
            await writer.drain()
            writer.close()
            return
        up = urllib.parse.urlparse(os.environ["HTTPS_PROXY"])
        up_r, up_w = await asyncio.open_connection(up.hostname, up.port)
        up_w.write(head)
        await asyncio.gather(pump(reader, up_w), pump(up_r, writer))

    server = await asyncio.start_unix_server(handle, sock)
    os.chmod(sock, 0o666)
    async with server:
        await server.serve_forever()


async def forward(sock):
    async def handle(reader, writer):
        up_r, up_w = await asyncio.open_unix_connection(sock)
        await asyncio.gather(pump(reader, up_w), pump(up_r, writer))

    server = await asyncio.start_server(handle, "127.0.0.1", 8080)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(serve(*sys.argv[2:]) if sys.argv[1] == "serve" else forward(sys.argv[2]))
