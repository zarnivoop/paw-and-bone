#!/usr/bin/env python3
"""Static server for Paw & Bone that forbids browser caching.

The game is plain files plus ES modules and a WASM binary. A normal
http.server sends no Cache-Control header, so a browser can keep a stale
module from an older build and mix it with a newer HTML page. Every
response here is no-store, so a reload always gets one consistent build.
"""
import os
import socket
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("[pawbone] %s %s\n" % (self.address_string(), fmt % args))


def lan_ip():
    """Best-effort LAN IPv4 address (the interface used for the default route)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return None


def main():
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except AttributeError:
        pass
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", "8080"))
    # Bind all interfaces by default so a Shield / TV browser on the same LAN
    # can reach the game. Pass 127.0.0.1 as the second argument for local-only.
    host = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("HOST", "0.0.0.0")
    web = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")
    os.chdir(web)
    server = ThreadingHTTPServer((host, port), NoCacheHandler)
    print(f"Paw & Bone: http://127.0.0.1:{port}/  (no-store; Ctrl/Cmd+Shift+R if you saw a stale page)")
    if host in ("0.0.0.0", "::", ""):
        lan = lan_ip()
        if lan and not lan.startswith("127."):
            print(f"Shield / LAN: http://{lan}:{port}/")
            print(f"  Open that URL in the Shield browser; both devices must be on the same network.")
            print(f"  If the PC firewall asks, allow TCP port {port} (or use `sh scripts/serve.sh {port} 127.0.0.1` for local-only).")
    elif host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Bound to {host}:{port}.")
    else:
        print("Local-only bind: Shield/LAN devices cannot connect. Run without the host argument to allow LAN.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
