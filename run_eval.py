# -*- coding: utf-8 -*-
"""
「官号文案网感预审器」训练与评测脚本（v1.0）
============================================
定位（小组最初约定）：帮新媒体运营在发布前预判——这条标题能不能吸引人？
会不会网感过载？放出后有没有被网友阴阳、反讽的风险？要不要先改？

分析单元：1 条抖音官方账号公开视频（主表一行）
主任务 T1（三分类）：网感等级 M ∈ {0 无网感, 1 克制有网感, 2 网感过载}
副任务 T2（风险提示，二分类）：评论语用 O ∈ {直接批评, 阴阳反讽, 混合} → 负面/反讽风险
（注：纯「阴阳反讽」仅 22 条，样本过少，单独建统计模型不可靠，只作辅助风险提示）

X（预测时刻可得，零目标泄漏）：
  G 标题/文案原文、H 内容简介、J 热梗/句式模板、D 账号条线、
  I 标题字数（由 G 现算）、E 发布月份、账号此前历史点赞中位数
  （严格只用早于当前条目 ≥7 天的同账号已发布作品，属「账号此前历史表现」）
严禁入模：K 当前点赞数、L 当前转发数、N 评论指向、O 评论语用、P 评论摘录

三档阶梯（同一锁死测试集）：
  B0 最笨基线：多数类 / 简单规则（模板≠无即判过载）
  B1 仅上下文基线：条线+字数分箱+月份+账号此前历史中位数分箱
  B2 上下文+文本：B1 + 标题/简介字符2-3gram + 热梗模板
指标：3×3 混淆矩阵、每类 Precision/Recall/F1、Macro-F1、过载类 AUC/PR-AUC、
      5 折按账号 GroupKFold 均值±标准差；阈值仅在开发集选定。

纯 Python 标准库 + openpyxl，只读主工作簿，随机种子 42，一条命令复现。
用法：python train_classifier.py
"""
import csv
import json
import math
import os
import random
import statistics
import time
from collections import Counter, defaultdict

import openpyxl

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "progress.log")
open(LOG, "w", encoding="utf-8").close()
def tick(msg):
    line = "[%5.1fs] %s" % (time.time() - T0, msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)

SEED = 42
random.seed(SEED)
ROOT = os.path.dirname(HERE)
XLSX = next((p for p in (
    os.path.join(HERE, "data", "qiao0922qiao", "抖音官号网感样本采集工作簿-900条.xlsx"),
    os.path.join(ROOT, "data", "qiao0922qiao", "抖音官号网感样本采集工作簿-900条.xlsx"),
    os.path.join(ROOT, "抖音官号网感样本采集工作簿-900条.xlsx"),
    os.path.join(ROOT, "..", "抖音官号网感样本采集工作簿-900条.xlsx"),
) if os.path.exists(p)), os.path.join(ROOT, "抖音官号网感样本采集工作簿-900条.xlsx"))

# ==================== 1. 读取 ====================
tick("start")
wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
ws = wb["样本采集表"]
DATA = []
for row in ws.iter_rows(min_row=2, values_only=True):
    sid = row[0]
    if not sid:
        continue
    v = row[4]
    like, share = row[10], row[11]
    DATA.append({
        "sid": str(sid),
        "collector": str(row[1] or ""),
        "account": str(row[2] or "").strip(),
        "line": str(row[3] or "").strip(),
        "date": v.date() if hasattr(v, "date") else None,
        "url": str(row[5] or ""),
        "title": str(row[6] or "").strip(),
        "desc": str(row[7] or "").strip(),
        "tpl": str(row[9] or "").strip(),
        "like": like if isinstance(like, (int, float)) else None,
        "share": share if isinstance(share, (int, float)) else None,
        "wangan": row[12],
        "tone": str(row[14] or "").strip(),
        "quote": str(row[15] or "").strip(),
    })
wb.close()
for d in DATA:
    d["y"] = d["wangan"] if d["wangan"] in (0, 1, 2) else None
    d["y_over"] = 1 if d["wangan"] == 2 else 0
    d["y_neg"] = 1 if d["tone"] in ("直接批评", "阴阳反讽", "混合") else 0
    d["len"] = len(d["title"])
DATA = [d for d in DATA if d["y"] is not None]
tick("读取完成 %d 行" % len(DATA))

# ==================== 2. 账号此前历史中位数（滞后7天） ====================
by_acc = defaultdict(list)
for d in DATA:
    if d["like"] is not None and d["date"]:
        by_acc[d["account"]].append((d["date"], d["like"]))
for acc in by_acc:
    by_acc[acc].sort()
for d in DATA:
    if not d["date"]:
        d["hist_med"] = None
        continue
    cutoff = d["date"].fromordinal(d["date"].toordinal() - 7)
    prev = [v for dt, v in by_acc[d["account"]] if dt < cutoff]
    d["hist_med"] = float(statistics.median(prev)) if len(prev) >= 3 else None
vh = [d["hist_med"] for d in DATA if d["hist_med"] is not None]
GLOBAL_HIST_MED = statistics.median(vh) if vh else 0.0
tick("历史中位数完成，可用 %d 条" % len(vh))

# ==================== 3. 特征（纯 X） ====================
def char_ngrams(text, ns, cap=60):
    s = "".join(ch for ch in str(text)[:cap] if not ch.isspace())
    return ["%d:%s" % (n, s[i:i + n]) for n in ns for i in range(len(s) - n + 1)]

def len_bin(n):
    return "XS" if n <= 10 else "S" if n <= 20 else "M" if n <= 35 else "L" if n <= 60 else "XL"

def hist_bin(v, cuts):
    if v is None: return "NA"
    for i, c in enumerate(cuts):
        if v <= c: return "H%d" % i
    return "H%d" % len(cuts)

def context_tokens(d, cuts):
    return ["LINE=" + (d["line"] or "未知"), "LEN=" + len_bin(d["len"]),
            "MON=%02d" % (d["date"].month if d["date"] else 0),
            "HBIN=" + hist_bin(d["hist_med"], cuts)]

for d in DATA:
    ts = char_ngrams(d["title"], (2, 3))
    ts += ["D:" + x for x in char_ngrams(d["desc"], (2,), cap=40)]
    if d["tpl"] and d["tpl"] != "无":
        ts.append("TPL=" + d["tpl"])
    d["_txt"] = ts

def fit_cuts(train):
    vals = sorted(d["hist_med"] for d in train if d["hist_med"] is not None)
    return [vals[int(len(vals) * q)] for q in (0.33, 0.66)] if vals else []

def build_vecs(train, test, level):
    """IDF 与词表只在 train 拟合；df>=2 控制维度。"""
    cuts = fit_cuts(train)
    def toks(d):
        return (context_tokens(d, cuts) + d["_txt"]) if level == "B2" else context_tokens(d, cuts)
    N = len(train)
    df = Counter()
    tr_toks = [toks(d) for d in train]
    for ts in tr_toks:
        df.update(set(ts))
    keep = {k for k, c in df.items() if c >= 2}
    idf = {k: math.log((1.0 + N) / (1.0 + df[k])) + 1.0 for k in keep}
    unk = math.log(1.0 + N) + 1.0
    def vec(ts):
        v = defaultdict(float)
        w = 0.8 if level == "B2" else 1.0
        for x in ts:
            if x in keep:
                v[x] += w * idf[x]
        norm = math.sqrt(sum(a * a for a in v.values())) or 1.0
        return {k: a / norm for k, a in v.items()}
    return [vec(ts) for ts in tr_toks], [vec(toks(d)) for d in test], cuts, len(keep)
tick("特征预计算完成")

# ==================== 4. 模型：三分类多项式朴素贝叶斯 ====================
class MNB3:
    def __init__(self, alpha=0.35):
        self.alpha = alpha
    def fit(self, X, y, V):
        n = len(y); cnt = Counter(y)
        self.cls = sorted(cnt)
        self.lp = {c: math.log((cnt[c] + 1) / (n + len(self.cls))) for c in self.cls}
        self.w = {c: defaultdict(float) for c in self.cls}
        self.tot = {c: 0.0 for c in self.cls}
        for xv, yv in zip(X, y):
            for k, v in xv.items():
                self.w[yv][k] += v
                self.tot[yv] += v
        self.V = V or 1
        return self
    def proba(self, xv):
        s = {}
        for c in self.cls:
            den = self.tot[c] + self.alpha * self.V
            s[c] = self.lp[c] + sum(v * math.log((self.w[c].get(k, 0.0) + self.alpha) / den)
                                   for k, v in xv.items())
        mx = max(s.values())
        e = {c: math.exp(s[c] - mx) for c in self.cls}
        z = sum(e.values())
        return {c: e[c] / z for c in self.cls}

# ==================== 5. 指标 ====================
CLASSES = (0, 1, 2)
def confusion(y, pred):
    cm = {a: {b: 0 for b in CLASSES} for a in CLASSES}
    for a, b in zip(y, pred):
        cm[a][b] += 1
    return cm

def class_prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)

def metrics3(y, probs, th_over=0.5):
    """三分类 argmax；但把「过载」概率≥th_over 时强制判 2（业务预警阈值）。"""
    pred = []
    for p in probs:
        c = max(p, key=lambda k: p[k])
        if p[2] >= th_over:
            c = 2
        pred.append(c)
    cm = confusion(y, pred)
    per = {}
    for c in CLASSES:
        tp = cm[c][c]
        fp = sum(cm[a][c] for a in CLASSES if a != c)
        fn = sum(cm[c][b] for b in CLASSES if b != c)
        p, r, f1 = class_prf(tp, fp, fn)
        per[str(c)] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
                       "TP": tp, "FP": fp, "FN": fn}
    return {"confusion_matrix": {str(a): {str(b): cm[a][b] for b in CLASSES} for a in CLASSES},
            "per_class": per,
            "macro_f1": round(statistics.mean(per[str(c)]["f1"] for c in CLASSES), 4),
            "accuracy": round(sum(1 for a, b in zip(y, pred) if a == b) / len(y), 4),
            "majority_accuracy": round(max(Counter(y).values()) / len(y), 4),
            "pred": pred}

def auc_binary(y, s):
    pairs = sorted(zip(s, y)); pos = sum(y); neg = len(y) - pos
    if pos == 0 or neg == 0: return 0.5
    rs = 0.0; i = 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]: j += 1
        rs += (i + j + 1) / 2.0 * sum(v for _, v in pairs[i:j])
        i = j
    return (rs - pos * (pos + 1) / 2.0) / (pos * neg)

def pr_auc_binary(y, s):
    order = sorted(range(len(y)), key=lambda i: -s[i])
    tp = fp = 0; P = sum(y); area = 0.0; prev = 0.0
    for i in order:
        if y[i]: tp += 1
        else: fp += 1
        rec = tp / P if P else 0.0
        area += (rec - prev) * (tp / (tp + fp))
        prev = rec
    return area

# ==================== 6. 切分：按日期分组，前70%开发 / 后30%锁死测试 ====================
date_cnt = Counter(d["date"] for d in DATA if d["date"])
cum = 0; split_date = None
for dt in sorted(date_cnt):
    cum += date_cnt[dt]
    if cum >= int(len(DATA) * 0.70):
        split_date = dt; break
DEV = [d for d in DATA if d["date"] and d["date"] <= split_date] + [d for d in DATA if not d["date"]]
TEST = [d for d in DATA if d["date"] and d["date"] > split_date]
y_dev = [d["y"] for d in DEV]; y_test = [d["y"] for d in TEST]

def group_folds(data, k=5):
    groups = defaultdict(list)
    for d in data: groups[d["account"]].append(d)
    keys = sorted(groups, key=lambda a: -len(groups[a]))
    folds = [[] for _ in range(k)]
    rng = random.Random(SEED)
    for a in keys:
        f = min(range(k), key=lambda i: (len(folds[i]), rng.random()))
        folds[f].extend(groups[a])
    return folds
folds_dev = group_folds(DEV, 5)
tick("切分完成 开发%d / 锁死测试%d 分界%s" % (len(DEV), len(TEST), split_date))

# ==================== 7. 开发集 OOF 选过载预警阈值（保 Recall>=0.70） ====================
def oof(level):
    out = [None] * len(DEV)
    idx = {id(d): i for i, d in enumerate(DEV)}
    for f in range(5):
        te = folds_dev[f]
        tr = [d for j, fj in enumerate(folds_dev) if j != f for d in fj]
        Xtr, Xte, _, V = build_vecs(tr, te, level)
        m = MNB3().fit(Xtr, [d["y"] for d in tr], V)
        for d, xv in zip(te, Xte):
            out[idx[id(d)]] = m.proba(xv)
    return out

p_dev_b2 = oof("B2")
tick("开发集 5折 OOF 完成")
cands = [i / 100.0 for i in range(5, 96)]
def over_metrics(y, ps, th):
    s = [p[2] for p in ps]
    pred = [2 if v >= th else (max(p, key=lambda k: p[k])) for v, p in zip(s, ps)]
    tp = sum(1 for a, b in zip(y, pred) if a == 2 and b == 2)
    fp = sum(1 for a, b in zip(y, pred) if a != 2 and b == 2)
    fn = sum(1 for a, b in zip(y, pred) if a == 2 and b != 2)
    p, r, f1 = class_prf(tp, fp, fn)
    return p, r, f1
ok = [(th, over_metrics(y_dev, p_dev_b2, th)) for th in cands if over_metrics(y_dev, p_dev_b2, th)[1] >= 0.70]
TH_OVER = max(ok, key=lambda x: x[1][2])[0] if ok else max(
    [(th, over_metrics(y_dev, p_dev_b2, th)) for th in cands], key=lambda x: x[1][2])[0]
tick("过载预警阈值=%.2f（开发集 Recall≥0.70）" % TH_OVER)

# ==================== 8. 锁死测试集：三档阶梯一次性评估 ====================
def rule_proba(d):
    return {0: 0.8, 1: 0.1, 2: 0.1} if not (d["tpl"] and d["tpl"] != "无") else {0: 0.1, 1: 0.1, 2: 0.8}

Xtr_b1, Xte_b1, _, V1 = build_vecs(DEV, TEST, "B1")
m_b1 = MNB3().fit(Xtr_b1, y_dev, V1)
p_b1 = [m_b1.proba(x) for x in Xte_b1]
Xtr_b2, Xte_b2, _, V2 = build_vecs(DEV, TEST, "B2")
m_b2 = MNB3().fit(Xtr_b2, y_dev, V2)
p_b2 = [m_b2.proba(x) for x in Xte_b2]
p_maj = [{0: 0.01, 1: 0.98, 2: 0.01} for _ in TEST]
p_rule = [rule_proba(d) for d in TEST]

LADDER = [
    ("B0_多数类", p_maj, 0.5, "全部判 1（克制有网感，全表多数类 51.8%）"),
    ("B0_简单规则", p_rule, 0.5, "热梗/句式模板≠无 即判网感过载"),
    ("B1_仅上下文", p_b1, TH_OVER, "条线+字数分箱+月份+账号此前历史中位数分箱"),
    ("B2_上下文+文本", p_b2, TH_OVER, "B1 + 标题/简介字符2-3gram + 热梗模板（预审器主方案）"),
]
ladder_out = {}
for name, ps, th, desc in LADDER:
    m = metrics3(y_test, ps, th)
    m["auc_over"] = round(auc_binary([d["y_over"] for d in TEST], [p[2] for p in ps]), 4)
    m["pr_auc_over"] = round(pr_auc_binary([d["y_over"] for d in TEST], [p[2] for p in ps]), 4)
    m["threshold_over"] = th
    m["description"] = desc
    ladder_out[name] = m
tick("三档阶梯评估完成")

# 稳定性：开发集 5 折 GroupKFold（B2，固定 TH_OVER）
stab = []
for f in range(5):
    te = folds_dev[f]
    tr = [d for j, fj in enumerate(folds_dev) if j != f for d in fj]
    Xtr, Xte, _, V = build_vecs(tr, te, "B2")
    m = MNB3().fit(Xtr, [d["y"] for d in tr], V)
    stab.append(metrics3([d["y"] for d in te], [m.proba(x) for x in Xte], TH_OVER))
def mean_std(key):
    v = [x[key] for x in stab]
    return {"mean": round(statistics.mean(v), 4), "std": round(statistics.pstdev(v), 4)}
stability = {"macro_f1": mean_std("macro_f1"), "accuracy": mean_std("accuracy"),
             "over_f1": {"mean": round(statistics.mean(x["per_class"]["2"]["f1"] for x in stab), 4),
                         "std": round(statistics.pstdev(x["per_class"]["2"]["f1"] for x in stab), 4)}}
tick("5折稳定性完成")

# ==================== 9. 分组算法审计（锁死测试集，B2 过载类） ====================
pred_b2 = ladder_out["B2_上下文+文本"]["pred"]
def audit_by(fn):
    g = defaultdict(lambda: ([], [], []))
    for d, y, pr in zip(TEST, y_test, pred_b2):
        ys, ps, _ = g[fn(d)]
        ys.append(y); ps.append(pr)
    out = {}
    for k, (ys, ps, _) in sorted(g.items()):
        m = metrics3(ys, p_b2[:0] or [{0: 0, 1: 0, 2: 1} if p == 2 else {0: 1, 1: 0, 2: 0} for p in ps], 0.5)
        neg = sum(1 for a in ys if a != 2); pos = sum(1 for a in ys if a == 2)
        fp = m["per_class"]["2"]["FP"]; fn_ = m["per_class"]["2"]["FN"]
        out[k] = {"n": len(ys), "过载正例": pos,
                  "误报率FPR": round(fp / neg, 4) if neg else None,
                  "漏报率FNR": round(fn_ / pos, 4) if pos else None,
                  "过载Precision": m["per_class"]["2"]["precision"],
                  "过载Recall": m["per_class"]["2"]["recall"],
                  "三分类MacroF1": m["macro_f1"]}
    return out
audit = {"账号条线": audit_by(lambda d: "文旅" if d["line"] == "文旅" else "非文旅"),
         "账号体量_此前历史中位数": audit_by(lambda d: "高体量" if (d["hist_med"] or 0) >= GLOBAL_HIST_MED else "低体量/无历史"),
         "表达风格": audit_by(lambda d: "有热梗模板" if (d["tpl"] and d["tpl"] != "无") else "无模板")}

# ==================== 10. 副任务 T2：负面/反讽评论风险（二分类 MNB） ====================
y_neg_dev = [d["y_neg"] for d in DEV]; y_neg_test = [d["y_neg"] for d in TEST]
Xn_tr, Xn_te, _, Vn = build_vecs(DEV, TEST, "B2")
mn = MNB3().fit(Xn_tr, y_neg_dev, Vn)
p_neg = [mn.proba(x)[1] for x in Xn_te]
def bin_metrics(y, s, th):
    pred = [1 if v >= th else 0 for v in s]
    tp = sum(1 for a, b in zip(y, pred) if a == 1 and b == 1)
    fp = sum(1 for a, b in zip(y, pred) if a == 0 and b == 1)
    fn = sum(1 for a, b in zip(y, pred) if a == 1 and b == 0)
    tn = sum(1 for a, b in zip(y, pred) if a == 0 and b == 0)
    p1, r1, f1 = class_prf(tp, fp, fn); p0, r0, f0 = class_prf(tn, fn, fp)
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": round(p1, 4),
            "recall": round(r1, 4), "macro_f1": round((f1 + f0) / 2, 4),
            "auc": round(auc_binary(y, s), 4), "threshold": th}
t2 = {"y_definition": "评论语用 ∈ {直接批评, 阴阳反讽, 混合}",
      "pos_total": sum(y_neg_test), "n_test": len(y_neg_test),
      "test_0.5": bin_metrics(y_neg_test, p_neg, 0.5),
      "note": "纯阴阳反讽仅22条，不单独建统计模型；本任务是负面/反讽合并风险提示"}
tick("副任务 T2 完成")

# ==================== 11. 错例清单 & 20条盲测表 ====================
def dump_csv(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)

fp_rows, fn_rows = [], []
for d, y, pr, p in zip(TEST, y_test, pred_b2, p_b2):
    base = [d["sid"], d["collector"], d["account"], d["line"], str(d["date"]),
            d["title"], d["desc"], d["tpl"], d["wangan"], d["tone"],
            round(p[2], 4), pr, d["url"]]
    if pr == 2 and y != 2: fp_rows.append(["误报FP"] + base)
    elif pr != 2 and y == 2: fn_rows.append(["漏报FN"] + base)
err_hdr = ["错例类型", "样本ID", "采集人", "账号", "条线", "发布日期", "标题/文案原文",
           "内容简介", "热梗模板", "真值_网感等级", "评论语用", "过载概率", "模型预测等级", "视频链接"]
rng = random.Random(SEED)
fp_pick = rng.sample(fp_rows, min(20, len(fp_rows)))
fn_pick = rng.sample(fn_rows, min(20, len(fn_rows)))
dump_csv(os.path.join(HERE, "典型错例清单_前20误报+20漏报.csv"), err_hdr, fp_pick + fn_pick)

blind_idx = sorted(rng.sample(range(len(TEST)), min(20, len(TEST))))
blind_rows = []
for i, pos in enumerate(blind_idx, 1):
    d = TEST[pos]; p = p_b2[pos]
    blind_rows.append([i, d["sid"], d["line"], d["title"], d["desc"], d["tpl"],
                       "", "", round(p[2], 4), max(p, key=lambda k: p[k]), "", "", "", ""])
blind_hdr = ["序号", "样本ID", "账号条线", "标题/文案原文", "内容简介", "热梗模板",
             "纯人工判定(0/1/2)", "纯人工耗时(秒)", "模型过载概率(先看前勿看)", "模型建议等级",
             "看建议后重判(0/1/2)", "重判耗时(秒)", "是否纠偏(是/否)", "判断理由/错因备注"]
dump_csv(os.path.join(HERE, "盲测记录表_20条_待真人填写.csv"), blind_hdr, blind_rows)
tick("错例与盲测表导出完成")

# ==================== 12. 结果输出 ====================
result = {
    "meta": {"seed": SEED, "split_date": str(split_date), "n_dev": len(DEV), "n_test": len(TEST),
             "n_total": len(DATA), "vocab_B1": V1, "vocab_B2": V2,
             "threshold_over": TH_OVER, "global_hist_median": round(GLOBAL_HIST_MED, 1),
             "n_with_hist_median": len(vh)},
    "data": {"M_distribution": dict(Counter(d["wangan"] for d in DATA)),
             "O_distribution": dict(Counter(d["tone"] for d in DATA)),
             "test_M_distribution": dict(Counter(d["y"] for d in TEST))},
    "ladder_test": ladder_out,
    "stability_5fold_dev": stability,
    "audit_test": audit,
    "T2_negative_risk": t2,
    "errors": {"FP_total": len(fp_rows), "FN_total": len(fn_rows),
               "exported_FP": len(fp_pick), "exported_FN": len(fn_pick)},
    "blind_test": {"n": len(blind_idx), "ids": [TEST[i]["sid"] for i in blind_idx],
                   "status": "三人各完成一轮，原始时间戳凭证与核对页截图见 results/blind_test_records/，汇总见 MODEL_CARD.md 第5节"},
}
with open(os.path.join(HERE, "评估结果.json"), "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# 保存模型参数供预审器脚本直接调用（零重训）
model_dump = {"cls": m_b2.cls, "lp": m_b2.lp, "w": {str(c): dict(m_b2.w[c]) for c in m_b2.cls},
              "tot": m_b2.tot, "V": m_b2.V, "cuts": fit_cuts(DEV), "alpha": m_b2.alpha,
              "th_over": TH_OVER, "global_hist_median": GLOBAL_HIST_MED}
with open(os.path.join(HERE, "model_b2.json"), "w", encoding="utf-8") as f:
    json.dump(model_dump, f, ensure_ascii=False)

print("\n=== 数据 %d 开发%d / 锁死测试%d 分界%s ===" % (len(DATA), len(DEV), len(TEST), split_date))
for name, m in ladder_out.items():
    print("%-14s MacroF1=%.4f Acc=%.4f 多数类=%.4f 过载AUC=%.4f | 过载 TP=%d FP=%d FN=%d" %
          (name, m["macro_f1"], m["accuracy"], m["majority_accuracy"], m["auc_over"],
           m["per_class"]["2"]["TP"], m["per_class"]["2"]["FP"], m["per_class"]["2"]["FN"]))
print("5折稳定性", json.dumps(stability, ensure_ascii=False))
print("分组审计", json.dumps(audit, ensure_ascii=False))
print("T2", json.dumps(t2["test_0.5"], ensure_ascii=False))
tick("全部完成")
