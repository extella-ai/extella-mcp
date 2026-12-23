"""Local stand-ins for the five APIs, response shapes taken from the vendors' public docs. Not the real services. python3 mock_servers.py"""
import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"); load = lambda n: json.load(open(os.path.join(D, n)))
G, H, P, K, Z = (load(n + ".json") for n in ("gorgias", "helpscout", "pipedrive", "kommo", "zoho")); WRITES = []
def gorgias(p, q):
    if p.startswith("/api/tickets/"): return G["tickets"].get(p.split("/")[3])
    if p == "/api/messages": r = G["messages"].get(q["ticket_id"][0], []); return {"object": "list", "uri": p, "data": r, "meta": {"prev_cursor": None, "next_cursor": None, "total_resources": len(r)}}
def helpscout(p, q):
    if p.startswith("/v3/conversations/"): return H.get(p.split("/")[3])
def pipedrive(p, q):
    if p not in ("/api/v2/deals", "/api/v2/activities"): return None
    r = P[p.split("/")[-1]]; r = [d for d in r if "pipeline_id" not in q or d["pipeline_id"] == int(q["pipeline_id"][0])]
    s, n = int(q.get("cursor", ["0"])[0]), int(q.get("limit", ["100"])[0]); return {"success": True, "data": r[s:s + n], "additional_data": {"next_cursor": str(s + n) if s + n < len(r) else None}}
def kommo(p, q):
    if p == "/api/v4/leads": ids = q.get("filter[id][]", []); return {"_page": 1, "_embedded": {"leads": [K[i] for i in ids if i in K]}}
def zoho(p, q):
    key = p.split("/")[-1]
    if not p.startswith("/books/v3/") or key not in Z or "organization_id" not in q: return None
    r = [x for x in Z[key] if "account_id" not in q or x["account_id"] == q["account_id"][0]]; n, k = int(q.get("page", ["1"])[0]), int(q.get("per_page", ["200"])[0])
    return {"code": 0, "message": "success", key: r[(n - 1) * k:n * k], "page_context": {"page": n, "per_page": k, "has_more_page": n * k < len(r)}}
def server(port, fn, header, value):
    class S(BaseHTTPRequestHandler):
        def go(self):
            u = urlparse(self.path); body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.headers.get(header) != value: code, out = 401, {"error": "unauthorized"}
            elif self.command == "GET": out = fn(u.path, parse_qs(u.query)); code = 200 if out is not None else 404
            else: WRITES.append((port, self.command, u.path)); print("WRITE", port, self.command, u.path, body.decode()[:200], flush=True); code, out = 201, {}
            b = json.dumps(out).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        do_GET = do_POST = do_PATCH = do_PUT = go
        def log_message(self, *a): pass
    return ThreadingHTTPServer(("127.0.0.1", port), S)
if __name__ == "__main__":
    S = [server(18101, gorgias, "Authorization", "Basic ZGVtb0BleGFtcGxlLmNvbTp0ZXN0LWtleQ=="), server(18102, helpscout, "Authorization", "Bearer test-token"), server(18103, pipedrive, "x-api-token", "test-token"), server(18104, kommo, "Authorization", "Bearer test-token"), server(18105, zoho, "Authorization", "Zoho-oauthtoken test-token")]
    [threading.Thread(target=s.serve_forever, daemon=True).start() for s in S]; print("ready 18101-18105", flush=True); threading.Event().wait()
