import hashlib, json, os, shutil, urllib.request
from datetime import datetime, timedelta, timezone

MAGADAN_TZ = timezone(timedelta(hours=11))
SNAP_DIR = "snapshots"

def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path, payload):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(path + ".tmp", path)

def fetch_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "KolymaBusUpdater/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()

def run_check():
    os.makedirs(SNAP_DIR, exist_ok=True)
    sources = load_json("sources.json", {"remote_routes_url": "", "watch_urls": []})
    status = load_json("status.json", {"hashes": {}, "changed_urls": [], "last_check": "", "message": ""})
    events, changed = [], []
    remote = (sources.get("remote_routes_url") or "").strip()
    if remote:
        try:
            parsed = json.loads(fetch_bytes(remote).decode("utf-8"))
            if isinstance(parsed.get("routes"), list) and parsed["routes"] and parsed != load_json("routes.json", {}):
                if os.path.exists("routes.json"):
                    shutil.copy2("routes.json", "routes.backup.json")
                save_json("routes.json", parsed)
                events.append("routes.json обновлён")
        except Exception as e:
            events.append(f"ошибка remote: {e}")
    for url in sources.get("watch_urls", []):
        try:
            body = fetch_bytes(url)
            digest = hashlib.sha256(body).hexdigest()
            prev = status["hashes"].get(url)
            status["hashes"][url] = digest
            if prev and prev != digest:
                changed.append(url)
                stamp = datetime.now(MAGADAN_TZ).strftime("%Y%m%d_%H%M%S")
                name = hashlib.md5(url.encode()).hexdigest()[:8]
                with open(os.path.join(SNAP_DIR, f"{stamp}_{name}.html"), "wb") as f:
                    f.write(body)
        except Exception as e:
            events.append(f"ошибка {url}: {e}")
    status["last_check"] = datetime.now(MAGADAN_TZ).strftime("%Y-%m-%d %H:%M")
    status["changed_urls"] = changed
    if changed:
        events.append(f"изменения на {len(changed)} стр.")
    elif not events:
        events.append("изменений нет")
    status["message"] = "; ".join(events)
    save_json("status.json", status)
    print(f"[{status['last_check']}] {status['message']}")
    return status

if __name__ == "__main__":
    run_check()
