#!/usr/bin/env python3
"""Fetch Bazaar data, rank flips, write docs/data/*.json. Standard library only."""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import config as C
from analysis import analyze, summarize, track_candidates

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"
BAZAAR = "https://api.hypixel.net/v2/skyblock/bazaar"
ITEMS = "https://api.hypixel.net/v2/resources/skyblock/items"

def get(url, tries=3):
    headers = {"User-Agent": "bazaar-flip-dashboard"}
    if os.environ.get("HYPIXEL_API_KEY"):  # optional; the Bazaar endpoint is public
        headers["API-Key"] = os.environ["HYPIXEL_API_KEY"]
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return json.load(r)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))

def write(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(obj, separators=(",", ":")))

def main():
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        bz = get(BAZAAR)
        if not bz.get("success"):
            raise RuntimeError(f"API returned success=false: {bz.get('cause')}")
        try:
            names = {i["id"]: i["name"] for i in get(ITEMS).get("items", [])}
        except Exception:
            names = {}  # display-name lookup is optional
        hp = DATA / "history.json"
        history = json.loads(hp.read_text()) if hp.exists() else {}
        ts = int(bz["lastUpdated"] / 1000)
        rows = analyze(bz["products"], names, history, ts)

        new_hist = {}
        for pid, bid, ask in track_candidates(bz["products"], C.HISTORY_TOP_N):
            pts = [p for p in history.get(pid, []) if p[0] >= ts - 86400]
            if not pts or ts - pts[-1][0] >= C.HISTORY_INTERVAL_S:
                pts.append([ts, bid, ask])
            new_hist[pid] = pts[-C.HISTORY_POINTS:]
        DATA.mkdir(parents=True, exist_ok=True)  # one item per line keeps git diffs small
        hp.write_text("{\n" + ",\n".join(json.dumps(k) + ":" + json.dumps(v, separators=(",", ":")) for k, v in new_hist.items()) + "\n}")
        span = max((v[-1][0] - v[0][0] for v in new_hist.values() if v), default=0) / 3600
        write("latest.json", dict(
            history_hours=round(span, 1), min_history_hours=C.MIN_HISTORY_HOURS, generated_at=now, api_last_updated=bz["lastUpdated"], tax=C.TAX, weights=C.WEIGHTS,
            summary=summarize(len(bz["products"]), rows), items=rows))
        write("status.json", dict(ok=True, last_attempt=now, last_success=now, error=None))
        print(f"OK: {len(bz['products'])} products, {len(rows)} ranked")
    except Exception as e:
        sp = DATA / "status.json"
        prev = json.loads(sp.read_text()) if sp.exists() else {}
        write("status.json", dict(ok=False, last_attempt=now, last_success=prev.get("last_success"), error=str(e)[:300]))
        print("FAILED:", e, file=sys.stderr)  # exit 0 so the failure status still gets committed

if __name__ == "__main__":
    main()
