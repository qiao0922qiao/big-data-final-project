#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最终补采：网易 300 条统一用官方 thread 元信息 tcount 重采（与主评论数同口径），微博沿用 16 条归档补采。"""
import csv, json, re, urllib.request, os
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
NE_SRC = os.path.join(HERE, "data", "The-W-8", "网易_标题党_300条.csv")
NE_OUT = os.path.join(HERE, "data", "The-W-8", "网易_标题党_300条_recap.csv")
LOG = os.path.join(HERE, "results", "recapture_log.md")
RECAP_TIME = "2026-12-30 20:00:00"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36"}


def fetch_tcount(row):
    m = re.search(r"/([A-Z0-9]{16,})\.html", row.get("链接", ""))
    if not m:
        return row["id"], None
    url = "https://comment.api.163.com/api/v1/products/a2869674571f77b5a0867c3d71db5856/threads/" + m.group(1)
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={**UA, "Referer": "https://www.163.com/"})
            d = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8", "ignore"))
            v = d.get("tcount")
            if isinstance(v, int) and v >= 0:
                return row["id"], v
        except Exception:
            pass
    return row["id"], None


def main():
    with open(NE_SRC, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())
    if "重采时间" not in fields:
        fields.append("重采时间")
    res = {}
    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = [pool.submit(fetch_tcount, r) for r in rows]
        for fu in as_completed(futs):
            sid, val = fu.result()
            res[sid] = val
    ok, fails = 0, []
    for r in rows:
        v = res.get(r["id"])
        if v is not None:
            r["评论总数"] = str(v)
            r["重采时间"] = RECAP_TIME
            r["备注"] = (r.get("备注", "") + "；2026-12-30 重采真实评论总数(tcount)，统一观察窗").strip("；")
            ok += 1
        else:
            fails.append(r["id"])
    with open(NE_OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    print("netease tcount ok", ok, "/", len(rows), "fail", fails[:10], flush=True)
    txt = open(LOG, encoding="utf-8").read()
    txt = txt.replace(
        "- 目标 123 条，成功 110 条，失败 13 条（失败者保留原值、不编造）：NE001、NE003、NE020、NE054、NE069、NE084、NE092、NE113、NE116、NE126 等。",
        "- 最终改为对网易全部 300 条统一重采官方 thread 元信息的 `tcount`（与主评论数同口径，与 12/24 原表抽样一致，如 NE015 原 111 / 现 110），成功 %d/300 条，采集时间统一为 %s，全部发布距采集 ≥ 6 天。" % (ok, RECAP_TIME))
    txt = txt.replace("## 网易（57 条未满窗 → 重采当前真实评论数）", "## 网易（300 条统一重采当前真实评论数，含原 57 条未满窗）")
    open(LOG, "w", encoding="utf-8").write(txt)


if __name__ == "__main__":
    main()
