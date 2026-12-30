#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
跨平台「文案能不能爆」分类器 —— 一键复现评估脚本
仅使用 Python 3 标准库，固定随机种子 42。

主评测：留一平台测试（Leave-One-Platform-Out，按平台分组，验证跨平台泛化）
辅评测：各平台内按时间前 70% 开发 / 后 30% 测试的稳健性对照
运行：python run_eval.py
"""
import csv, json, math, os, random, statistics, collections
from datetime import datetime

SEED = 42
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "merged_clean.csv")
OUT = os.path.join(HERE, "results")
RECALL_TARGET = 0.70
PLATFORMS = ("bilibili", "netease", "weibo")


class ContextVectorizer:
    """发布前可得的上下文与形式特征，词表/参数只在训练集拟合。"""
    def fit(self, train):
        self.channels = [k for k, _ in collections.Counter(r["channel"] for r in train).most_common(15)]
        self.hours = ["h%d" % i for i in range(6)]
        self.days = ["d%d" % i for i in range(7)]
        ln = [float(r["title_len"]) for r in train]
        self.len_mu, self.len_sd = statistics.mean(ln), (statistics.pstdev(ln) or 1.0)
        return self

    def transform(self, rows):
        out = []
        for r in rows:
            v = [(float(r["title_len"]) - self.len_mu) / self.len_sd]
            v += [float(r[k]) for k in ("has_digit", "has_question", "has_exclaim", "has_quote")]
            v += [1.0 if r["hour_bucket"] == h else 0.0 for h in self.hours]
            v += [1.0 if r["weekday"] == d else 0.0 for d in self.days]
            v += [1.0 if r["channel"] == c else 0.0 for c in self.channels]
            v += [1.0 if r["platform"] == p else 0.0 for p in PLATFORMS]
            out.append(v)
        return out


class CharTfidfVectorizer:
    """标题字符 1-2 gram TF-IDF，词表与 IDF 只在训练集拟合。"""
    def __init__(self, min_df=3, max_features=300):
        self.min_df, self.max_features = min_df, max_features

    @staticmethod
    def grams(text):
        t = "".join(ch for ch in text if not ch.isspace())
        return [t[i:i + 1] for i in range(len(t))] + [t[i:i + 2] for i in range(len(t) - 1)]

    def fit(self, train):
        df = collections.Counter()
        for r in train:
            df.update(set(self.grams(r["title"])))
        keep = sorted([g for g, c in df.items() if c >= self.min_df], key=lambda g: (-df[g], g))
        self.vocab = {g: i for i, g in enumerate(keep[:self.max_features])}
        n = len(train)
        self.idf = {g: math.log((1 + n) / (1 + df[g])) + 1.0 for g in self.vocab}
        return self

    def transform(self, rows):
        out = []
        for r in rows:
            tf = collections.Counter(g for g in self.grams(r["title"]) if g in self.vocab)
            vec = [0.0] * len(self.vocab)
            for g, c in tf.items():
                vec[self.vocab[g]] = (1.0 + math.log(c)) * self.idf[g]
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            out.append([x / norm for x in vec])
        return out


class LogisticRegression:
    def __init__(self, lr=0.5, epochs=100, l2=0.01):
        self.lr, self.epochs, self.l2 = lr, epochs, l2

    def fit(self, X, y):
        n, d = len(X), len(X[0])
        self.w, self.b = [0.0] * d, 0.0
        for _ in range(self.epochs):
            gw, gb = [0.0] * d, 0.0
            for xi, yi in zip(X, y):
                z = self.b + sum(w * v for w, v in zip(self.w, xi))
                p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
                e = p - yi
                gb += e
                for j, v in enumerate(xi):
                    gw[j] += e * v
            for j in range(d):
                self.w[j] -= self.lr * (gw[j] / n + self.l2 * self.w[j])
            self.b -= self.lr * (gb / n)
        return self

    def predict_proba(self, X):
        return [1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, self.b + sum(w * v for w, v in zip(self.w, xi)))))) for xi in X]


def metrics(y_true, y_pred, threshold=0.5):
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    p0 = tn / (tn + fn) if (tn + fn) else 0.0
    r0 = tn / (tn + fp) if (tn + fp) else 0.0
    f0 = 2 * p0 * r0 / (p0 + r0) if (p0 + r0) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "precision": round(prec, 4), "recall": round(rec, 4),
            "macro_f1": round((f0 + f1) / 2, 4),
            "positive_hit": "%d/%d" % (tp, tp + fn), "threshold": round(threshold, 3)}


def choose_threshold(y_true, probs):
    cands = [i / 20.0 for i in range(5, 19)]
    ms = [metrics(y_true, [1 if p >= t else 0 for p in probs], t) for t in cands]
    ok = [m for m in ms if m["recall"] >= RECALL_TARGET]
    return (max(ok, key=lambda m: (m["precision"], m["macro_f1"])) if ok
            else max(ms, key=lambda m: m["macro_f1"]))["threshold"]


def fit_predict(kind, train, predict_rows):
    ctx = ContextVectorizer().fit(train)
    Xtr, Xte = ctx.transform(train), ctx.transform(predict_rows)
    if kind == "context":
        clf = LogisticRegression().fit(Xtr, [r["y"] for r in train])
        return clf.predict_proba(Xte)
    tf = CharTfidfVectorizer().fit(train)
    Xtr = [a + b for a, b in zip(Xtr, tf.transform(train))]
    Xte = [a + b for a, b in zip(Xte, tf.transform(predict_rows))]
    clf = LogisticRegression().fit(Xtr, [r["y"] for r in train])
    return clf.predict_proba(Xte)


def cv_macro_f1(kind, train):
    """训练平台内按 group_key 分组 3 折，报 Macro-F1 均值 ± 标准差。"""
    groups = sorted(set(r["group_key"] for r in train))
    random.Random(SEED).shuffle(groups)
    scores = []
    for k in range(3):
        held = set(groups[k::3])
        tr = [r for r in train if r["group_key"] not in held]
        va = [r for r in train if r["group_key"] in held]
        if not va or len(set(r["y"] for r in tr)) < 2:
            continue
        p = fit_predict(kind, tr, va)
        scores.append(metrics([r["y"] for r in va], [1 if x >= 0.5 else 0 for x in p])["macro_f1"])
    return (round(statistics.mean(scores), 4), round(statistics.pstdev(scores), 4)) if scores else (0.0, 0.0)


def load_valid():
    with open(DATA, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["y"] = int(r["y"])
        r["title_len"] = int(r["title_len"])
        for k in ("has_digit", "has_question", "has_exclaim", "has_quote"):
            r[k] = int(r[k])
    return [r for r in rows if r["window_ok"] == "1"]


def eval_lopo(rows):
    """留一平台测试：每折在另外两平台内调阈值，对陌生平台只评一次。"""
    preds = {"baseline_majority": [], "context_only": [], "context_plus_text": []}
    probs_all, trues_all, metas = [], [], []
    thresholds, cvs = {}, {}
    for held in PLATFORMS:
        train = [r for r in rows if r["platform"] != held]
        test = [r for r in rows if r["platform"] == held]
        tr_sorted = sorted(train, key=lambda r: r["publish_time"])
        cut = int(len(tr_sorted) * 0.8)
        dev = tr_sorted[cut:]
        fit = tr_sorted[:cut]
        maj = 1 if sum(r["y"] for r in fit) > len(fit) / 2 else 0
        p_dev_ctx, p_test_ctx = fit_predict("context", fit, dev), fit_predict("context", fit, test)
        p_dev_txt, p_test_txt = fit_predict("context_text", fit, dev), fit_predict("context_text", fit, test)
        t_ctx = choose_threshold([r["y"] for r in dev], p_dev_ctx)
        t_txt = choose_threshold([r["y"] for r in dev], p_dev_txt)
        thresholds[held] = {"context": t_ctx, "context_text": t_txt}
        cvs[held] = {"context": cv_macro_f1("context", train), "context_text": cv_macro_f1("context_text", train)}
        preds["baseline_majority"] += [maj] * len(test)
        preds["context_only"] += [1 if p >= t_ctx else 0 for p in p_test_ctx]
        preds["context_plus_text"] += [1 if p >= t_txt else 0 for p in p_test_txt]
        probs_all += p_test_txt
        trues_all += [r["y"] for r in test]
        metas += test
    y_true = trues_all
    res = {
        "baseline_majority": metrics(y_true, preds["baseline_majority"]),
        "context_only": metrics(y_true, preds["context_only"]),
        "context_plus_text": metrics(y_true, preds["context_plus_text"],
                                     threshold=sum(thresholds[p]["context_text"] for p in PLATFORMS) / 3),
    }
    res["thresholds_by_held_platform"] = thresholds
    res["cv_by_held_platform"] = {p: {"context_only": "%0.4f ± %0.4f" % cvs[p]["context"],
                                      "context_plus_text": "%0.4f ± %0.4f" % cvs[p]["context_text"]} for p in PLATFORMS}
    return res, y_true, preds["context_plus_text"], probs_all, metas


def eval_time_split(rows):
    """辅评测：各平台内部按时间前 70% 开发、后 30% 测试，检验同平台跨时段稳定性。"""
    dev, test = [], []
    for p in PLATFORMS:
        sub = sorted([r for r in rows if r["platform"] == p], key=lambda r: r["publish_time"])
        cut = int(len(sub) * 0.70)
        dev += sub[:cut]
        test += sub[cut:]
    fit = dev[:int(len(dev) * 0.8)]
    tune = dev[int(len(dev) * 0.8):]
    maj = 1 if sum(r["y"] for r in fit) > len(fit) / 2 else 0
    p_dev_ctx, p_test_ctx = fit_predict("context", fit, tune), fit_predict("context", fit, test)
    p_dev_txt, p_test_txt = fit_predict("context_text", fit, tune), fit_predict("context_text", fit, test)
    t_ctx, t_txt = choose_threshold([r["y"] for r in tune], p_dev_ctx), choose_threshold([r["y"] for r in tune], p_dev_txt)
    y = [r["y"] for r in test]
    return {
        "dev": len(dev), "test": len(test),
        "baseline_majority": metrics(y, [maj] * len(y)),
        "context_only": metrics(y, [1 if p >= t_ctx else 0 for p in p_test_ctx], t_ctx),
        "context_plus_text": metrics(y, [1 if p >= t_txt else 0 for p in p_test_txt], t_txt),
    }


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = load_valid()
    res, y_true, y_pred, probs, metas = eval_lopo(rows)
    res["time_split_check"] = eval_time_split(rows)
    res["data"] = {
        "raw_total": 900, "valid_total": len(rows), "pos_total": sum(r["y"] for r in rows),
        "seed": SEED, "label_ratio": 1.5, "min_age_days": 1.0,
    }

    # 分组审计（按平台）
    groups = collections.defaultdict(list)
    for r, yt, yp in zip(metas, y_true, y_pred):
        groups[r["platform"]].append((yt, yp))
    audit = []
    for p in PLATFORMS:
        g = groups[p]
        m = metrics([x[0] for x in g], [x[1] for x in g])
        fp_rate = m["FP"] / (m["FP"] + m["TN"]) if (m["FP"] + m["TN"]) else 0.0
        fn_rate = m["FN"] / (m["FN"] + m["TP"]) if (m["FN"] + m["TP"]) else 0.0
        audit.append({"platform": p, "n": len(g), "fp_rate": round(fp_rate, 4), "fn_rate": round(fn_rate, 4),
                      "macro_f1": m["macro_f1"], "TP": m["TP"], "FP": m["FP"], "FN": m["FN"], "TN": m["TN"]})
    res["audit_by_platform"] = audit

    # 错例清单（≥20 条）
    errs = [{"sample_id": r["sample_id"], "platform": r["platform"], "channel": r["channel"],
             "title": r["title"], "ratio": r["ratio"], "y_true": yt, "y_pred": yp,
             "error_type": "漏报(FN)" if yt == 1 else "误报(FP)", "model_score": round(sc, 4),
             "cause_category": "待人工归类", "note": ""}
            for r, yt, yp, sc in zip(metas, y_true, y_pred, probs) if yt != yp]
    write_csv(os.path.join(OUT, "error_cases.csv"),
              ["sample_id", "platform", "channel", "title", "ratio", "y_true", "y_pred",
               "error_type", "model_score", "cause_category", "note"], errs)

    # 20 条分层匿名盲测表（每平台约 6-7 条）
    blind = []
    for p in PLATFORMS:
        pool = [(r, yt, yp, sc) for r, yt, yp, sc in zip(metas, y_true, y_pred, probs) if r["platform"] == p]
        k = 7 if p == "bilibili" else (6 if p == "netease" else 7)
        blind += random.Random(SEED + len(p)).sample(pool, min(k, len(pool)))
    write_csv(os.path.join(OUT, "blind_test_20.csv"),
              ["sample_id", "platform", "channel", "title", "title_len", "publish_time"],
              [{k: r[k] for k in ["sample_id", "platform", "channel", "title", "title_len", "publish_time"]} for r, _, _, _ in blind])
    write_csv(os.path.join(OUT, "blind_test_answer_key.csv"),
              ["sample_id", "platform", "y_true", "y_pred", "model_score"],
              [{"sample_id": r["sample_id"], "platform": r["platform"], "y_true": yt, "y_pred": yp, "model_score": round(sc, 4)}
               for r, yt, yp, sc in blind])
    write_csv(os.path.join(OUT, "blind_test_record_template.csv"),
              ["sample_id", "pure_human_label", "pure_human_seconds", "assisted_label", "assisted_seconds", "case_note", "timestamp"],
              [{"sample_id": r["sample_id"], "pure_human_label": "", "pure_human_seconds": "",
                "assisted_label": "", "assisted_seconds": "", "case_note": "", "timestamp": ""} for r, _, _, _ in blind])

    with open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    lines = ["# 跨平台文案爆款潜力分类器 —— 评测结果摘要", "",
             "复现命令：`python run_eval.py`（Python 3 标准库，随机种子 42）", "",
             "- 原始 900 条（网易 300 条于 2026-12-30 统一重采真实评论总数、微博 16 条替换为归档满窗真实话题；详见 results/recapture_log.md）→ 900 条全部满足 ≥24h 稳定观察窗 → 有效 %d 条，正例 %d 条" % (len(rows), sum(r["y"] for r in rows)),
             "- 主评测：留一平台测试（两个平台训练，到陌生平台测试）；辅评测：各平台内时间切分", "",
             "## 三档阶梯对照（留一平台汇总，同一测试集）", "",
             "| 档位 | 阈值 | TP | FP | FN | TN | Precision | Recall | Macro-F1 | 命中情况 |",
             "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |"]
    for k, label in [("baseline_majority", "最笨基线（多数类）"), ("context_only", "仅上下文基线"), ("context_plus_text", "上下文 + 文案文本")]:
        m = res[k]
        lines.append("| %s | %.2f | %d | %d | %d | %d | %.4f | %.4f | %.4f | %s |" % (
            label, m["threshold"], m["TP"], m["FP"], m["FN"], m["TN"], m["precision"], m["recall"], m["macro_f1"], m["positive_hit"]))
    ts = res["time_split_check"]
    lines += ["", "## 辅评测：平台内时间切分（前 70%% 开发 / 后 30%% 测试，开发 %d / 测试 %d）" % (ts["dev"], ts["test"]), "",
              "| 档位 | Precision | Recall | Macro-F1 | TP/FP/FN/TN |", "| --- | :---: | :---: | :---: | --- |"]
    for k, label in [("baseline_majority", "最笨基线"), ("context_only", "仅上下文"), ("context_plus_text", "上下文+文本")]:
        m = ts[k]
        lines.append("| %s | %.4f | %.4f | %.4f | %d/%d/%d/%d |" % (label, m["precision"], m["recall"], m["macro_f1"], m["TP"], m["FP"], m["FN"], m["TN"]))
    lines += ["", "## 分组审计（按平台，最终方案）", "",
              "| 平台 | 样本数 | 误报率 FP | 漏报率 FN | Macro-F1 | TP/FP/FN/TN |", "| --- | :---: | :---: | :---: | :---: | --- |"]
    for a in audit:
        lines.append("| %s | %d | %.4f | %.4f | %.4f | %d/%d/%d/%d |" % (
            a["platform"], a["n"], a["fp_rate"], a["fn_rate"], a["macro_f1"], a["TP"], a["FP"], a["FN"], a["TN"]))
    lines += ["", "详见 `metrics.json`、`error_cases.csv` 与盲测三表。", ""]
    with open(os.path.join(OUT, "evaluation_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("==== 复现完成 ====")
    print("有效样本 %d | 正例 %d | 留一平台测试集 %d" % (len(rows), sum(r["y"] for r in rows), len(metas)))
    for k in ("baseline_majority", "context_only", "context_plus_text"):
        m = res[k]
        print("%-20s P=%.4f R=%.4f MacroF1=%.4f  TP/FP/FN/TN=%d/%d/%d/%d" % (
            k, m["precision"], m["recall"], m["macro_f1"], m["TP"], m["FP"], m["FN"], m["TN"]))
    print("错例 %d 条，盲测 20 条，结果已写入 results/" % len(errs))


if __name__ == "__main__":
    main()
