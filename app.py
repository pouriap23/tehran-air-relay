"""Small cached data relay for the TehranAir desktop app."""
import json
import os
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CACHE_SECONDS = 600
_cached = None
_cached_at = 0

def upstream(path, params):
    url = f"https://{ 'api.open-meteo.com' if path == 'weather' else 'air-quality-api.open-meteo.com' }/v1/{ 'forecast' if path == 'weather' else 'air-quality' }?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "TehranAirRelay/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["current"]

def get_data():
    global _cached, _cached_at
    if _cached is not None and time.time() - _cached_at < CACHE_SECONDS:
        return _cached
    common = {"latitude": 35.6892, "longitude": 51.3890, "timezone": "Asia/Tehran"}
    errors = []
    data = {"weather": None, "air": None}
    for key, path, fields in (
        ("weather", "weather", "weather_code,temperature_2m,is_day"),
        ("air", "air", "european_aqi,pm2_5"),
    ):
        try:
            data[key] = upstream(path, {**common, "current": fields})
        except Exception as e:
            errors.append(f"{key}: {e}")
            if _cached:
                data[key] = _cached.get(key)
    data["updated_at"] = int(time.time())
    data["errors"] = errors
    if data["weather"] is None and data["air"] is None:
        raise RuntimeError("; ".join(errors) or "upstream unavailable")
    _cached, _cached_at = data, time.time()
    return data

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health", "/v1/tehran"):
            self.send_error(404); return
        if self.path == "/health": payload = {"ok": True}
        else:
            try: payload = get_data()
            except Exception as e:
                self.send_response(502); self.send_header("Content-Type", "application/json; charset=utf-8"); self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode()); return
        body = json.dumps(payload).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Cache-Control", f"public, max-age={CACHE_SECONDS}"); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(body)
    def log_message(self, fmt, *args): print(fmt % args)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
