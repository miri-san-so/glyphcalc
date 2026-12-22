"""Static file server that delays responses whose path starts with /slow/<milliseconds>/."""
import http.server
import os
import socketserver
import time

SERVE_ROOT = os.path.join(os.path.dirname(__file__), "..")


class DelayHandler(http.server.SimpleHTTPRequestHandler):
    """Request handler that sleeps for /slow/<ms>/ prefixed paths and adds CORS + cache headers."""

    def __init__(self, *arguments, **keyword_arguments):
        """Serve files from the study root."""
        try:
            super().__init__(*arguments, directory=SERVE_ROOT, **keyword_arguments)
        except Exception as error:
            print("handler init failed", error)

    def translate_path(self, path):
        """Strip the /slow/<ms> prefix after sleeping."""
        try:
            if path.startswith("/slow/"):
                path_parts = path.split("/", 3)
                time.sleep(int(path_parts[2]) / 1000.0)
                path = "/" + path_parts[3]
            return super().translate_path(path)
        except Exception as error:
            print("translate_path failed", error)
            return super().translate_path(path)

    def end_headers(self):
        """Disable caching and allow cross-origin font loads."""
        try:
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            super().end_headers()
        except Exception as error:
            print("end_headers failed", error)

    def log_message(self, format_string, *arguments):
        """Silence logging."""
        return


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    """Threaded HTTP server so slow responses do not block others."""
    daemon_threads = True


if __name__ == "__main__":
    try:
        ThreadingServer(("127.0.0.1", 8766), DelayHandler).serve_forever()
    except Exception as error:
        print("server failed", error)
