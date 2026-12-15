#!/usr/bin/env python3
"""Dual-purpose reverse proxy on port 8080:
- Multiplexes WebSocket upgrades (ws/wss P2P) directly to Tentacle on 127.0.0.1:8228
- Forwards authenticated HTTP POST JSON-RPC requests to Fiber RPC on 127.0.0.1:18227
"""

import asyncio
import json
import os
import socket
import urllib.error
import urllib.request

LISTEN_HOST = "::"
LISTEN_PORT = int(os.getenv("RPC_PROXY_PORT", "8080"))
RPC_UPSTREAM = "http://127.0.0.1:18227"
P2P_HOST = "127.0.0.1"
P2P_PORT = 8228
AUTH_TOKEN = os.getenv("RPC_AUTH_TOKEN", "").strip()
MAX_HEADER_BYTES = 64 * 1024


def enable_keepalive(writer: asyncio.StreamWriter) -> None:
    sock = writer.get_extra_info("socket")
    if sock is not None:
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            pass


def forward_rpc_sync(path: str, content_type: str, body: bytes) -> tuple[int, str, bytes]:
    req = urllib.request.Request(
        RPC_UPSTREAM + path,
        data=body,
        method="POST",
        headers={"Content-Type": content_type or "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.headers.get("Content-Type", "application/json"), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, "application/json", err.read()
    except Exception as err:
        payload = json.dumps({"error": str(err)}).encode("utf-8")
        return 502, "application/json", payload


async def send_http_response(
    writer: asyncio.StreamWriter,
    status: int,
    reason: str,
    content_type: str,
    body: bytes,
) -> None:
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        f"Content-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: close\r\n"
        f"\r\n"
    ).encode("ascii")
    writer.write(head + body)
    await writer.drain()


async def pipe_stream(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            chunk = await reader.read(32768)
            if not chunk:
                break
            writer.write(chunk)
            await writer.drain()
    except Exception:
        pass
    finally:
        try:
            if writer.can_write_eof():
                writer.write_eof()
        except Exception:
            pass


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    up_writer: asyncio.StreamWriter | None = None
    try:
        buf = bytearray()
        sep_idx = -1
        while sep_idx == -1:
            chunk = await asyncio.wait_for(reader.read(4096), timeout=30)
            if not chunk:
                return
            buf.extend(chunk)
            sep_idx = buf.find(b"\r\n\r\n")
            if sep_idx == -1 and len(buf) > MAX_HEADER_BYTES:
                await send_http_response(
                    writer, 431, "Request Header Fields Too Large", "application/json", b'{"error":"Headers too large"}'
                )
                return

        header_block = bytes(buf[:sep_idx])
        remainder = bytes(buf[sep_idx + 4 :])
        lines = header_block.decode("latin1").split("\r\n")
        if not lines:
            return
        parts = lines[0].split(" ")
        if len(parts) < 2:
            return
        method = parts[0].upper()
        path = parts[1]

        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        if headers.get("upgrade", "").lower() == "websocket":
            up_reader, up_writer = await asyncio.open_connection(P2P_HOST, P2P_PORT)
            enable_keepalive(writer)
            enable_keepalive(up_writer)
            up_writer.write(header_block + b"\r\n\r\n" + remainder)
            await up_writer.drain()
            await asyncio.gather(
                pipe_stream(reader, up_writer),
                pipe_stream(up_reader, writer),
                return_exceptions=True,
            )
            return

        if method == "GET" and path in ("/", "/health"):
            await send_http_response(
                writer,
                200,
                "OK",
                "application/json",
                b'{"status":"ok","service":"fiber-node","wsP2p":true}',
            )
            return

        if method == "POST":
            if AUTH_TOKEN and headers.get("authorization", "") != f"Bearer {AUTH_TOKEN}":
                await send_http_response(
                    writer, 401, "Unauthorized", "application/json", b'{"error":"Unauthorized"}'
                )
                return

            content_length = int(headers.get("content-length", "0") or 0)
            body_chunks = [remainder] if remainder else []
            received = len(remainder)
            while received < content_length:
                more = await asyncio.wait_for(
                    reader.read(min(65536, content_length - received)),
                    timeout=30,
                )
                if not more:
                    break
                body_chunks.append(more)
                received += len(more)
            body = b"".join(body_chunks)[:content_length]
            status, ctype, resp_body = await asyncio.to_thread(
                forward_rpc_sync, path, headers.get("content-type", "application/json"), body
            )
            reason = "OK" if status == 200 else "Error"
            await send_http_response(writer, status, reason, ctype, resp_body)
            return

        await send_http_response(writer, 404, "Not Found", "application/json", b'{"error":"Not found"}')
    except Exception:
        pass
    finally:
        for w in (up_writer, writer):
            if w is not None:
                try:
                    w.close()
                except Exception:
                    pass


async def main() -> None:
    sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((LISTEN_HOST, LISTEN_PORT))
    sock.listen(128)
    sock.setblocking(False)

    server = await asyncio.start_server(handle_client, sock=sock)
    print(f"RPC+WS proxy listening on [{LISTEN_HOST}]:{LISTEN_PORT} -> RPC={RPC_UPSTREAM}, P2P={P2P_HOST}:{P2P_PORT}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
