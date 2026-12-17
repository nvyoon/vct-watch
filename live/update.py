"""Check which channels in channels.json are live on Chzzk / SOOP and write live.json.

Usage: python3 live/update.py   (run from the repository root or anywhere)
A channel whose check fails keeps its previous entry. Exits non-zero, writing nothing, if every check fails.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "channels.json")
OUT = os.path.join(HERE, "live.json")
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "ko"}
KST = dt.timezone(dt.timedelta(hours=9))


def get(url):
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(1)
    sys.stderr.write("FAIL %s %s\n" % (url, err))
    return None


def https(u):
    u = str(u or "")
    return "https:" + u if u.startswith("//") else u if u.startswith("https://") else ""


def chzzk(c):
    s = get("https://api.chzzk.naver.com/polling/v2/channels/%s/live-status" % c["id"])
    if not s or s.get("code") != 200:
        return None
    s = s.get("content") or {}
    info = (get("https://api.chzzk.naver.com/service/v1/channels/%s" % c["id"]) or {}).get("content") or {}
    live = s.get("status") == "OPEN"
    return {
        "name": info.get("channelName") or c["name"],
        "img": https(info.get("channelImageUrl")),
        "live": live,
        "title": (s.get("liveTitle") or "") if live else "",
        "cat": (s.get("liveCategoryValue") or "") if live else "",
        "viewers": int(s.get("concurrentUserCount") or 0) if live else 0,
        "url": "https://chzzk.naver.com/live/" + c["id"],
    }


def soop(c):
    s = get("https://chapi.sooplive.co.kr/api/%s/station" % c["id"])
    if not s or "station" not in s:
        return None
    b = s.get("broad") or None
    return {
        "name": (s.get("station") or {}).get("user_nick") or c["name"],
        "img": https(s.get("profile_image")),
        "live": bool(b),
        "title": (b or {}).get("broad_title") or "",
        "cat": "",
        "viewers": int((b or {}).get("current_sum_viewer") or 0),
        "url": "https://play.sooplive.co.kr/" + c["id"],
    }


def main():
    channels = json.load(open(SRC, encoding="utf-8"))
    try:
        prev = {(x["p"], x["id"]): x for x in json.load(open(OUT, encoding="utf-8"))["items"]}
    except Exception:  # noqa: BLE001
        prev = {}
    items, ok = [], 0
    for c in channels:
        r = (chzzk if c["p"] == "chzzk" else soop)(c)
        time.sleep(0.2)
        if r is None:
            old = prev.get((c["p"], c["id"]))
            r = dict(old, stale=True) if old else {"name": c["name"], "img": "", "live": False, "title": "", "cat": "", "viewers": 0, "url": "", "stale": True}
        else:
            ok += 1
        r.update(p=c["p"], id=c["id"])
        items.append(r)
    if not ok:
        sys.exit("no channel could be checked")
    out = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00"), "checked": ok, "items": items}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print("ok %d/%d checked, %d live" % (ok, len(items), sum(1 for x in items if x["live"])))


main()
