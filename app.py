"""Run the local library staff demo: python app.py"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from circulation import Circulation, LibraryError

WEB = Path(__file__).parent / "web"
FILES = {"/": ("index.html","text/html"), "/app.js": ("app.js","text/javascript"),
         "/style.css": ("style.css","text/css")}


def handler_for(library):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, status=200, mime="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def json_reply(self, value, status=200):
            self.reply(json.dumps(value,ensure_ascii=False).encode("utf-8"),status)

        def do_GET(self):
            if self.path == "/api/state":
                self.json_reply(library.snapshot())
            elif self.path in FILES:
                name,mime = FILES[self.path]
                self.reply((WEB/name).read_bytes(),mime=mime)
            else:
                self.json_reply({"error":"Not found."},404)

        def do_POST(self):
            actions = {
                "/api/checkout": library.checkout, "/api/reserve": library.reserve,
                "/api/return": library.return_book, "/api/renew": library.renew,
                "/api/cancel": library.cancel_hold, "/api/settle": library.settle,
                "/api/titles": library.add_title, "/api/members": library.add_member,
            }
            if self.path not in actions:
                return self.json_reply({"error":"Not found."},404)
            if self.headers.get_content_type() != "application/json":
                return self.json_reply({"error":"JSON required."},415)
            try:
                size = int(self.headers.get("Content-Length","0"))
                if not 0 < size <= 16000:
                    raise LibraryError("Invalid request size.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data,dict):
                    raise LibraryError("Expected an object.")
                result = actions[self.path](**data)
                self.json_reply({"result":result})
            except (TypeError, ValueError, UnicodeError) as error:
                message = str(error) if isinstance(error,LibraryError) else "Invalid request."
                self.json_reply({"error":message},400)
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="library.sqlite3")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--empty", action="store_true", help="Do not populate demo records")
    args = parser.parse_args()
    library = Circulation(args.db)
    if not args.empty:
        library.seed_demo()
    with ThreadingHTTPServer(("127.0.0.1",args.port), handler_for(library)) as server:
        print(f"Library staff demo: http://127.0.0.1:{server.server_port}",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
