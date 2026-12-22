"""Static server for the scratch dir that stores POSTed JSON results by browser."""
import http.server, json, sys, os
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 18951
class Handler(http.server.SimpleHTTPRequestHandler):
    """Serve files and accept POST /post."""
    def do_POST(self):
        """Store posted JSON under results/<browser>-<page>.json."""
        try:
            length = int(self.headers.get('Content-Length', 0))
            data = json.loads(self.rfile.read(length))
            ua = data.get('ua', '')
            browser = 'firefox' if 'Firefox' in ua else ('safari' if 'Safari' in ua and 'Chrome' not in ua else 'chrome')
            tag = data.get('tag', 'attack')
            os.makedirs('results', exist_ok=True)
            json.dump(data, open(f'results/{browser}-{tag}.json', 'w'), indent=1, ensure_ascii=False)
            self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
        except Exception as err:
            self.send_response(500); self.end_headers(); self.wfile.write(str(err).encode())
    def log_message(self, *args):
        """Silence logs."""
        return
http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
