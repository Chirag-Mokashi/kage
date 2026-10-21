import http.server
import threading

from kage import http as _http


def start_server(redirect_location=None):
    class RequestHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/go":
                self.send_response(302)
                self.send_header("Location", self.server.redirect_location_holder[0])
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self.server.headers_received[self.path] = self.headers
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK")

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), RequestHandler)
    server.headers_received = {}
    redirect_location_holder = [redirect_location]
    server.redirect_location_holder = redirect_location_holder
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_port, server.headers_received, server.redirect_location_holder




def test_redirect_drops_credentials():
    # Guards that redirect to different origin drops credential headers
    recording_server, recording_port, headers_received, _ = start_server()
    redirect_url = f"http://localhost:{recording_port}/landing"
    redirect_server, redirect_port, _, redirect_location_holder = start_server(redirect_url)
    redirect_location_holder[0] = redirect_url

    try:
        _http._get(f"http://127.0.0.1:{redirect_port}/go", headers={
            "Authorization": "Bearer FAKE-TEST-TOKEN",
            "Proxy-Authorization": "PROXY-HEADER",
            "Cookie": "SESSION=123"
        }, timeout=5)

        assert len(headers_received) > 0
        for key in headers_received.values():
            assert "Authorization" not in key
            assert "Proxy-Authorization" not in key
            assert "Cookie" not in key
    finally:
        recording_server.shutdown()
        redirect_server.shutdown()


def test_same_origin_keeps_authorization():
    # Guards that redirect on same origin keeps Authorization header
    server, port, headers_received, redirect_location_holder = start_server()
    redirect_url = f"http://127.0.0.1:{port}/landing"
    redirect_location_holder[0] = redirect_url

    try:
        _http._get(f"http://127.0.0.1:{port}/go", headers={
            "Authorization": "Bearer FAKE-TEST-TOKEN"
        }, timeout=5)

        assert len(headers_received) > 0
        for key in headers_received.values():
            assert "Authorization" in key
    finally:
        server.shutdown()


# Guards against unparseable redirect target being treated as same-origin
def test_unparseable_redirect_target_does_not_keep_credentials():
    handler = _http._NoCredentialRedirect()
    req = _http.urllib.request.Request("https://example.com/secure", headers={
        "Authorization": "Basic fake",
        "Proxy-Authorization": "Basic fake",
        "Cookie": "session=fake"
    })
    for target in ["http://[", "mailto:someone@example.com", "", "https://evil.example/x"]:
        new_req = handler.redirect_request(req, None, 302, "Found", {}, target)
        if new_req is None:
            continue
        assert all(key.lower() not in ["authorization", "proxy-authorization", "cookie"] for key in new_req.headers.keys())
        assert all(key.lower() not in ["authorization", "proxy-authorization", "cookie"] for key in new_req.unredirected_hdrs.keys())
        req = _http.urllib.request.Request("https://example.com/secure", headers={
            "Authorization": "Basic fake",
            "Proxy-Authorization": "Basic fake",
            "Cookie": "session=fake"
        })
