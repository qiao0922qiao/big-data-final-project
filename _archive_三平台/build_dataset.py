#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
三平台真实文案统一分析表构建脚本（仅 Python 3 标准库）。
输出 data/merged_clean.csv：统一分析单元 = 1 条公开文案/标题，标签 = 平台内相对热度 >= 1.5 倍。
"""
import csv, re, os, json, hashlib, zipfile, statistics, collections
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = {
    "bilibili": os.path.join(HERE, "data", "Tiam0219", "title_dataset_300.csv"),
    "netease":  os.path.join(HERE, "data", "The-W-8", "网易_标题党_300条_recap.csv"),
    "weibo":    os.path.join(HERE, "data", "qiao0922qiao", "标题党案例库_300条_recap.csv"),
}
OUT = os.path.join(HERE, "data", "merged_clean.csv")
LABEL_RATIO = 1.5
MIN_AGE_DAYS = 1.0   # 稳定观察窗：至少发布满 24 小时
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xlsx(path):
    z = zipfile.ZipFile(path)
    shared = ["".join(t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)]
    rows = []
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//m:sheetData/m:row", NS):
        cells = {}
        for c in row.findall("m:c", NS):
            col = re.match(r"([A-Z]+)", c.get("r") or "")
            idx = 0
            if col:
                for ch in col.group(1):
                    idx = idx * 26 + (ord(ch) - 64)
                idx -= 1
            v = c.find("m:v", NS)
            val = shared[int(v.text)] if c.get("t") == "s" and v is not None else (v.text if v is not None and v.text is not None else "")
            cells[idx] = val
        rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return list(csv.DictReader([rows[0]] + [r + [""] * (len(rows[0]) - len(r)) for r in rows[1:]]))


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def text_struct(title):
    return {
        "title_len": len(title.strip()),
        "has_digit": int(bool(re.search(r"\d", title))),
        "has_question": int("?" in title or "？" in title),
        "has_exclaim": int("!" in title or "！" in title),
        "has_quote": int(any(q in title for q in ("“", "”", "\"", "《", "》"))),
    }


def hour_bucket(t):
    h = int(t[11:13])
    return "h%d" % min(h // 4, 5)


def load_all():
    items = []
    # 1) B站：原始文件实为 xlsx 改后缀
    b = read_xlsx(SRC["bilibili"]) if open(SRC["bilibili"], "rb").read(2) == b"PK" else read_csv(SRC["bilibili"])
    for r in b:
        items.append({
            "platform": "bilibili", "channel": r["tname"], "group_key": "B_" + r["source"],
            "source_id": r["bvid"], "author_hash": "U_" + hashlib.sha256(r["mid"].encode()).hexdigest()[:10],
            "title": r["title"], "publish_time": r["pubdate_str"], "crawl_time": r["crawl_time"],
            "age_days": float(r["age_days"]), "feedback_value": float(r["view"]),
            "feedback_metric": "view", "extra_context": r["duration"],
        })
    # 2) 网易：评论总数作为热度反馈，频道内相对比较
    for r in read_csv(SRC["netease"]):
        items.append({
            "platform": "netease", "channel": r["频道"], "group_key": "N_" + r["频道"],
            "source_id": r["id"], "author_hash": "",
            "title": r["标题"], "publish_time": r["发布时间"], "crawl_time": r.get("重采时间") or "2026-12-24 18:00:00",
            "age_days": None, "feedback_value": float(r["评论总数"]),
            "feedback_metric": "comment_count", "extra_context": "",
        })
    # 3) 微博热搜案例库：从社会反响文本提取"热度 XX 万"作为可量化反馈
    for r in read_csv(SRC["weibo"]):
        m = re.search(r"热度([\d.]+)万", r["社会反响"])
        if not m:
            continue
        items.append({
            "platform": "weibo", "channel": "微博热搜", "group_key": "W_热搜榜",
            "source_id": r["id"], "author_hash": "",
            "title": r["标题"], "publish_time": r["发布日期"] + " 12:00:00", "crawl_time": r["采集时间"],
            "age_days": None, "feedback_value": float(m.group(1)),
            "feedback_metric": "weibo_heat_10k", "extra_context": r["标题党手法"],
        })
    return items


def main():
    from datetime import datetime
    items = load_all()
    # 统一计算观察窗（发布至采集天数）与组内中位数
    def parse_dt(s):
        s = s.strip()[:19]
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                pass
        raise ValueError("无法解析时间: " + s)

    for it in items:
        dt = parse_dt(it["publish_time"])
        ct = parse_dt(it["crawl_time"])
        it["age_days"] = round(max((ct - dt).total_seconds() / 86400.0, 0.0), 3)
        it["hour_bucket"] = hour_bucket(it["publish_time"])
        wd = dt.weekday()
        it["weekday"] = "d%d" % wd
        it.update(text_struct(it["title"]))
    by = collections.defaultdict(list)
    for it in items:
        by[it["group_key"]].append(it["feedback_value"])
    med = {k: statistics.median(v) for k, v in by.items()}
    for it in items:
        it["group_median"] = round(med[it["group_key"]], 3)
        it["ratio"] = round(it["feedback_value"] / med[it["group_key"]], 4)
        it["window_ok"] = int(it["age_days"] >= MIN_AGE_DAYS)
        it["y"] = int(it["window_ok"] == 1 and it["ratio"] >= LABEL_RATIO)

    fields = ["sample_id", "platform", "channel", "group_key", "source_id", "author_hash", "title",
              "publish_time", "crawl_time", "age_days", "window_ok", "feedback_metric",
              "feedback_value", "group_median", "ratio", "y", "title_len", "hour_bucket", "weekday",
              "has_digit", "has_question", "has_exclaim", "has_quote", "extra_context"]
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i, it in enumerate(items):
            it["sample_id"] = "%s_%03d" % ({"bilibili": "B", "netease": "N", "weibo": "W"}[it["platform"]], i + 1)
            w.writerow({k: it.get(k, "") for k in fields})

    stat = {"total_raw": len(items), "label_ratio": LABEL_RATIO, "min_age_days": MIN_AGE_DAYS, "by_platform": {}}
    for p in ("bilibili", "netease", "weibo"):
        sub = [x for x in items if x["platform"] == p]
        ok = [x for x in sub if x["window_ok"] == 1]
        stat["by_platform"][p] = {
            "raw": len(sub), "window_ok": len(ok), "dropped_by_window": len(sub) - len(ok),
            "pos": sum(x["y"] for x in ok), "neg": sum(1 - x["y"] for x in ok),
            "feedback_metric": sub[0]["feedback_metric"], "groups": len(set(x["group_key"] for x in sub)),
            "date_min": min(x["publish_time"][:10] for x in sub), "date_max": max(x["publish_time"][:10] for x in sub),
        }
    stat["valid_total"] = sum(v["window_ok"] for v in stat["by_platform"].values())
    stat["pos_total"] = sum(v["pos"] for v in stat["by_platform"].values())
    with open(os.path.join(HERE, "results", "dataset_stat.json"), "w", encoding="utf-8") as f:
        json.dump(stat, f, ensure_ascii=False, indent=2)
    print(json.dumps(stat, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    main()
