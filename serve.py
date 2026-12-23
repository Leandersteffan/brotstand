"""Serve the project folder for the browser page.

    py -3 serve.py

Then open http://127.0.0.1:8765/web/ (the root redirects there).
Standard library only. Opens no browser by itself. Stop with Ctrl+C.
"""
import argparse
import functools
import http.server
import os

HOST = "127.0.0.1"
PORT = 8765
ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".json": "application/json; charset=utf-8",
    }

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/web/")
            self.end_headers()
            return
        super().do_GET()

    def end_headers(self):
        # Always fresh artifacts after a new training run.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description="Serve the Brotstand page locally")
    parser.add_argument("--port", type=int, default=PORT, help=f"Port (default {PORT})")
    port = parser.parse_args().port
    handler = functools.partial(Handler, directory=ROOT)
    try:
        httpd = http.server.ThreadingHTTPServer((HOST, port), handler)
    except OSError as e:
        raise SystemExit(f"Port {port} is in use or blocked ({e}). "
                         f"Stop the other program, or run: py -3 serve.py --port {port + 1}")
    with httpd:
        print(f"Brotstand: http://{HOST}:{port}/web/  (Ctrl+C stops the server)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
