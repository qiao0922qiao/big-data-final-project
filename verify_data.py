#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""原始数据核验与脱敏分析表生成（仅 Python 标准库）。"""
import csv, hashlib, os, re, zipfile, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "Tiam0219", "title_dataset_300_raw.xlsx")
CLEAN = os.path.join(HERE, "data", "Tiam0219", "title_dataset_300.csv")
OUT = os.path.join(HERE, "results", "analysis_table_desensitized.csv")
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xlsx_as_rows(path):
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
    return rows[0], rows[1:]


def main():
    # 若本地拿到的是原始 xlsx（PK 头），先与仓库 CSV 全量比对
    if open(RAW, "rb").read(2) == b"PK":
        hdr, raw_rows = read_xlsx_as_rows(RAW)
        with open(CLEAN, "r", encoding="utf-8-sig", newline="") as f:
            clean_rows = list(csv.reader(f))
        assert clean_rows[0] == hdr, "表头不一致"
        assert len(clean_rows) - 1 == len(raw_rows), "行数不一致"
        keys = ["bvid", "title", "view", "pubdate_str"]
        ki = [hdr.index(k) for k in keys]
        diff = sum(1 for a, b in zip(raw_rows, clean_rows[1:]) if [a[i] for i in ki] != [b[i] for i in ki])
        print("原始 xlsx 与仓库 CSV 全量比对：%d 行，关键列差异 %d 行" % (len(raw_rows), diff))
        assert diff == 0

    with open(CLEAN, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    bvids = [r["bvid"] for r in rows]
    empty_title = sum(1 for r in rows if not r["title"].strip())
    print("总行数 %d | 唯一 bvid %d | 空标题 %d | 空 multi_label %d" % (
        len(rows), len(set(bvids)), empty_title,
        sum(1 for r in rows if not r.get("multi_label", "").strip())))

    # 脱敏：mid / author 哈希化，url 仅保留 bvid，移除账号主页线索
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fields = [k for k in rows[0].keys() if k not in ("author", "url")]
    fields = ["sample_id", "author_hash", "bvid"] + [k for k in fields if k not in ("mid", "bvid")]
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i, r in enumerate(rows):
            out = {k: v for k, v in r.items() if k not in ("author", "url", "mid")}
            out["sample_id"] = "B%03d" % (i + 1)
            out["author_hash"] = "U_" + hashlib.sha256(r["mid"].encode("utf-8")).hexdigest()[:10]
            out["bvid"] = r["bvid"]
            w.writerow(out)
    print("脱敏分析表已写入:", OUT)


if __name__ == "__main__":
    main()
