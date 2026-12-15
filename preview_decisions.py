"""Run the decision UI alone, with its own notes and no model or microphone."""
import os
from pathlib import Path
import webbrowser
from http.server import ThreadingHTTPServer

PREVIEW = Path.home() / "Stanley Decision Preview"
os.environ.update(STANLEY_VAULT_DIR=str(PREVIEW), STANLEY_STATE_DIR=str(PREVIEW / ".state"),
                  STANLEY_PASSWORD="", STANLEY_REMOTE_PORT="0")
import server  # configuration is read at import


class Preview(server.H):
    def do_GET(self):
        if self.path == "/decisions.js":
            return super().do_GET()
        if self.path != "/":
            return self.send_error(404)
        page = (server.AVATAR / "index.html").read_text(encoding="utf-8")
        css = page.split("<style>", 1)[1].split("</style>", 1)[0]
        dialog = page[page.index('<dialog id="decisions"'):page.index("</dialog>") + 9]
        dialog = dialog.replace('<svg><use href="#i-x"/></svg>', "×")
        html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Stanley · Decisions</title><style>{css}
body {{display:grid;place-items:center;background:var(--bg2)}}
main {{max-width:440px;padding:32px}} main p {{color:var(--text-2)}}
</style><main><small>STANLEY / LOCAL PREVIEW</small><h1>Decisions</h1>
<p>Record what you chose, why, and when to revisit it. Notes stay in the
Stanley Decision Preview folder in your home directory.</p>
<button class="btn primary" id="decisionBtn">Open decisions</button></main>
<ol id="logList" hidden></ol>{dialog}<script src="/decisions.js"></script>
<script>document.getElementById("decisionBtn").click()</script></html>"""
        data = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path.startswith("/api/decisions/"):
            return super().do_POST()
        self.send_error(404)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Preview) as httpd:
        url = f"http://127.0.0.1:{httpd.server_port}/"
        print(f"Stanley preview: {url}\nNotes: {PREVIEW}\nPress Ctrl+C to stop.", flush=True)
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
