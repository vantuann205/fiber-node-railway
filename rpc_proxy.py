#!/usr/bin/env python3
"""Lightweight HTTP reverse proxy for Fiber local RPC (127.0.0.1:8227)."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import urllib.error
import urllib.request

LISTEN_HOST = "::"
LISTEN_PORT = int(os.getenv("RPC_PROXY_PORT", "8080"))
UPSTREAM = "http://127.0.0.1:18227"
AUTH_TOKEN = os.getenv("RPC_AUTH_TOKEN", "").strip()


class DualStackServer(ThreadingHTTPServer):
    address_family = __import__("socket").AF_INET6

    def server_bind(self):
        import socket
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/health"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok","service":"fiber-node"}')
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        if AUTH_TOKEN:
            auth = self.headers.get("Authorization", "")
            if auth != f"Bearer {AUTH_TOKEN}":
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error":"Unauthorized"}')
                return

        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length) if length > 0 else b""
        req = urllib.request.Request(
            UPSTREAM + self.path,
            data=body,
            method="POST",
            headers={"Content-Type": self.headers.get("Content-Type", "application/json")},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
                self.send_response(resp.status)
                self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as err:
            data = err.read()
            self.send_response(err.code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)
        except Exception as err:
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(f'{{"error":"{err}"}}'.encode("utf-8"))

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    server = DualStackServer((LISTEN_HOST, LISTEN_PORT), ProxyHandler)
    print(f"RPC proxy listening on [{LISTEN_HOST}]:{LISTEN_PORT} -> {UPSTREAM}", flush=True)
    server.serve_forever()
