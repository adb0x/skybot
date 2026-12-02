#!/usr/bin/env python3
"""Fetch Bazaar data, rank flips, write docs/data/*.json. Standard library only."""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import config as C
from analysis import analyze, summarize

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
        rows = analyze(bz["products"], names, history)

        ts = int(bz["lastUpdated"] / 1000)
        new_hist = {}
        for r in rows[:C.HISTORY_TOP_N]:
            pts = history.get(r["id"], [])
            if not pts or pts[-1][0] != ts:
                pts = pts + [[ts, r["bid"], r["ask"]]]
            new_hist[r["id"]] = pts[-C.HISTORY_POINTS:]
        write("history.json", new_hist)
        write("latest.json", dict(
            generated_at=now, api_last_updated=bz["lastUpdated"], tax=C.TAX, weights=C.WEIGHTS,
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
