#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
选题潜力初筛分类器 —— 一键复现评估脚本
仅使用 Python 3 标准库，无需安装第三方依赖。

运行：python run_eval.py
输出：results/ 下的指标 JSON、评测摘要、错例清单、分组审计表与 20 条盲测表
"""
import csv
import json
import math
import os
import random
import statistics
import collections
from datetime import datetime

SEED = 42
HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "data", "Tiam0219", "title_dataset_300.csv")
OUT_DIR = os.path.join(HERE, "results")
LABEL_RATIO = 1.5      # 相对同榜单历史中位数倍率阈值
MIN_AGE_DAYS = 30      # 稳定观察窗：剔除发布不满 30 天的内容
DEV_RATIO = 0.70       # 按发布时间前 70% 为开发集，后 30% 为锁死测试集
RECALL_TARGET = 0.70   # 选题初筛业务取舍：优先保 Recall（少漏潜力选题）


# ---------------------------------------------------------------- 数据读取与打标
def load_rows(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise RuntimeError("数据文件为空: " + path)
    return rows


def build_labels(rows):
    """y=1 表示相对同榜单中位数 >= 1.5 倍的潜力选题；仅用发布后 view 打标，不入模。"""
    by_source = collections.defaultdict(list)
    for r in rows:
        by_source[r["source"]].append(float(r["view"]))
    med = {k: statistics.median(v) for k, v in by_source.items()}
    for i, r in enumerate(rows):
        r["sample_id"] = "B%03d" % (i + 1)
        r["group_median_view"] = med[r["source"]]
        r["view_ratio"] = float(r["view"]) / med[r["source"]]
        r["age_days"] = float(r["age_days"])
        r["y"] = 1 if (r["age_days"] >= MIN_AGE_DAYS and r["view_ratio"] >= LABEL_RATIO) else 0
    return rows, med


def time_split(rows):
    rows = sorted(rows, key=lambda r: (r["pubdate_str"], r["bvid"]))
    cut = int(len(rows) * DEV_RATIO)
    dev, test = rows[:cut], rows[cut:]
    assert not set(r["bvid"] for r in dev) & set(r["bvid"] for r in test)
    assert not set(r["mid"] for r in dev) & set(r["mid"] for r in test)
    assert dev[-1]["pubdate_str"] <= test[0]["pubdate_str"]
    return dev, test


def follower_tier(rows):
    """按账号粉丝数三分位划分审计子群体（仅用于分组审计，不入模）。"""
    vals = sorted(float(r["follower"]) for r in rows)
    q1, q2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
    def tier(r):
        v = float(r["follower"])
        return "小号(<%.0f)" % q1 if v < q1 else ("中号(%.0f-%.0f)" % (q1, q2) if v < q2 else "大号(>=%.0f)" % q2)
    return tier


# ---------------------------------------------------------------- 特征变换（拟合只在训练集）
def std_scale(train_vals, test_vals):
    mu = statistics.mean(train_vals) if train_vals else 0.0
    sd = statistics.pstdev(train_vals) if train_vals else 1.0
    sd = sd if sd > 1e-9 else 1.0
    return [(v - mu) / sd for v in train_vals], [(v - mu) / sd for v in test_vals]


def hour_bucket(s):
    h = int(s[11:13])
    return "h%d" % min(h // 4, 5)


class ContextVectorizer:
    """发布前可得的上下文特征：时长、标题长度、发布时段、星期、分区。"""
    def fit(self, train):
        self.tids = [k for k, _ in collections.Counter(r["tid"] for r in train).most_common(12)]
        self.hours = ["h%d" % i for i in range(6)]
        self.days = ["d%d" % i for i in range(7)]
        dur = [math.log1p(float(r["duration"])) for r in train]
        tlen = [float(r["title_len"]) for r in train]
        self.dur_mu, self.dur_sd = statistics.mean(dur), (statistics.pstdev(dur) or 1.0)
        self.len_mu, self.len_sd = statistics.mean(tlen), (statistics.pstdev(tlen) or 1.0)
        return self

    def transform(self, rows):
        out = []
        for r in rows:
            dt = datetime.strptime(r["pubdate_str"], "%Y-%m-%d %H:%M:%S")
            v = [
                (math.log1p(float(r["duration"])) - self.dur_mu) / self.dur_sd,
                (float(r["title_len"]) - self.len_mu) / self.len_sd,
            ]
            v += [1.0 if hour_bucket(r["pubdate_str"]) == h else 0.0 for h in self.hours]
            v += [1.0 if ("d%d" % dt.weekday()) == d else 0.0 for d in self.days]
            v += [1.0 if r["tid"] == t else 0.0 for t in self.tids]
            out.append(v)
        return out


class CharTfidfVectorizer:
    """标题中文字符 1-2 gram TF-IDF；词表与 idf 只在训练集拟合，防测试集泄漏。"""
    def __init__(self, min_df=2, max_features=3000):
        self.min_df, self.max_features = min_df, max_features

    @staticmethod
    def grams(text):
        t = "".join(ch for ch in text if not ch.isspace())
        return [t[i:i + 1] for i in range(len(t))] + [t[i:i + 2] for i in range(len(t) - 1)]

    def fit(self, train):
        df = collections.Counter()
        for r in train:
            df.update(set(self.grams(r["title"])))
        keep = [g for g, c in df.items() if c >= self.min_df]
        keep.sort(key=lambda g: (-df[g], g))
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
    """L2 正则逻辑回归（批量梯度下降，固定迭代次数与种子，结果确定）。"""
    def __init__(self, lr=0.5, epochs=400, l2=0.01):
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


# ---------------------------------------------------------------- 指标
def metrics(y_true, y_pred, probs=None, threshold=0.5):
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    # Macro-F1 = 两类 F1 的算术平均；类别 0 的 F1 按 TN/(TN+FP+FN) 等计算
    p0 = tn / (tn + fn) if (tn + fn) else 0.0
    r0 = tn / (tn + fp) if (tn + fp) else 0.0
    f0 = 2 * p0 * r0 / (p0 + r0) if (p0 + r0) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": round(prec, 4), "recall": round(rec, 4),
        "macro_f1": round((f0 + f1) / 2, 4),
        "positive_hit": "%d/%d" % (tp, tp + fn),
        "threshold": round(threshold, 3),
    }


def choose_threshold(y_true, probs):
    """开发集上选阈值：满足 Recall >= 0.70 的最高 Precision，否则取 Macro-F1 最大。"""
    cands = [i / 20.0 for i in range(5, 19)]
    valid = [metrics(y_true, [1 if p >= t else 0 for p in probs], threshold=t) for t in cands]
    ok = [m for m in valid if m["recall"] >= RECALL_TARGET]
    return (max(ok, key=lambda m: (m["precision"], m["macro_f1"])) if ok
            else max(valid, key=lambda m: m["macro_f1"]))["threshold"]


def fit_predict(kind, train, predict_rows):
    """在 train 上拟合、对 predict_rows 输出概率；所有拟合均只用 train。"""
    ctx = ContextVectorizer().fit(train)
    Xtr = ctx.transform(train)
    Xte = ctx.transform(predict_rows)
    if kind == "context":
        clf = LogisticRegression().fit(Xtr, [r["y"] for r in train])
        return clf.predict_proba(Xte)
    tf = CharTfidfVectorizer().fit(train)
    Ttr = tf.transform(train)
    Tte = tf.transform(predict_rows)
    Xtr = [a + b for a, b in zip(Xtr, Ttr)]
    Xte = [a + b for a, b in zip(Xte, Tte)]
    clf = LogisticRegression().fit(Xtr, [r["y"] for r in train])
    return clf.predict_proba(Xte)


def cv_macro_f1(kind, dev):
    """开发集按时间顺序 5 折（连续时间段），报 Macro-F1 均值 ± 标准差。"""
    scores = []
    n = len(dev)
    for k in range(5):
        va_s, va_e = k * n // 5, (k + 1) * n // 5
        tr = dev[:va_s] + dev[va_e:]
        va = dev[va_s:va_e]
        if not va or len(set(r["y"] for r in tr)) < 2:
            continue
        p = fit_predict(kind, tr, va)
        scores.append(metrics([r["y"] for r in va], [1 if x >= 0.5 else 0 for x in p])["macro_f1"])
    return round(statistics.mean(scores), 4), round(statistics.pstdev(scores), 4)


# ---------------------------------------------------------------- 输出
def write_csv(path, fieldnames, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    random.seed(SEED)
    rows, group_med = build_labels(load_rows(DATA_PATH))
    dev, test = time_split(rows)
    tier_fn = follower_tier(rows)
    y_dev = [r["y"] for r in dev]
    y_test = [r["y"] for r in test]

    # 三档模型：在开发集拟合、选阈值，锁死测试集只评一次
    majority = 1 if sum(y_dev) > len(y_dev) / 2 else 0
    p_dev_ctx, p_test_ctx = fit_predict("context", dev, dev), fit_predict("context", dev, test)
    p_dev_txt, p_test_txt = fit_predict("context_text", dev, dev), fit_predict("context_text", dev, test)
    t_ctx = choose_threshold(y_dev, p_dev_ctx)
    t_txt = choose_threshold(y_dev, p_dev_txt)

    results = {
        "baseline_majority": metrics(y_test, [majority] * len(y_test), threshold=0.5),
        "context_only": metrics(y_test, [1 if p >= t_ctx else 0 for p in p_test_ctx], p_test_ctx, t_ctx),
        "context_plus_text": metrics(y_test, [1 if p >= t_txt else 0 for p in p_test_txt], p_test_txt, t_txt),
    }
    cv = {k: cv_macro_f1(k, dev) for k in ("context", "context_text")}
    results["cv_dev_macro_f1"] = {
        "context_only": "%0.4f ± %0.4f" % cv["context"],
        "context_plus_text": "%0.4f ± %0.4f" % cv["context_text"],
    }
    results["data"] = {
        "total": len(rows), "dev": len(dev), "test": len(test),
        "dev_date_range": [dev[0]["pubdate_str"][:10], dev[-1]["pubdate_str"][:10]],
        "test_date_range": [test[0]["pubdate_str"][:10], test[-1]["pubdate_str"][:10]],
        "label_ratio": LABEL_RATIO, "min_age_days": MIN_AGE_DAYS,
        "pos_total": sum(r["y"] for r in rows), "pos_test": sum(y_test),
        "neg_test": len(y_test) - sum(y_test), "group_count": len(group_med),
        "seed": SEED,
    }

    # 分组误差审计（按账号体量三分位，仅用于审计，不入模）
    pred_final = [1 if p >= t_txt else 0 for p in p_test_txt]
    groups = collections.defaultdict(list)
    for r, y, p in zip(test, y_test, pred_final):
        groups[tier_fn(r)].append((y, p, r["view_ratio"]))
    audit = []
    for g in sorted(groups):
        m = metrics([x[0] for x in groups[g]], [x[1] for x in groups[g]], threshold=t_txt)
        fp_rate = m["FP"] / (m["FP"] + m["TN"]) if (m["FP"] + m["TN"]) else 0.0
        fn_rate = m["FN"] / (m["FN"] + m["TP"]) if (m["FN"] + m["TP"]) else 0.0
        audit.append({"subgroup": g, "n": len(groups[g]), "fp_rate": round(fp_rate, 4),
                      "fn_rate": round(fn_rate, 4), "macro_f1": m["macro_f1"],
                      "TP": m["TP"], "FP": m["FP"], "FN": m["FN"], "TN": m["TN"]})
    results["audit_by_follower_tier"] = audit

    # 错例清单：优先测试集，不足 20 条时补开发集错例（标明 split）
    errs = []
    for split_name, subset, ys, ps in [("test", test, y_test, pred_final),
                                        ("dev", dev, y_dev, [1 if p >= t_txt else 0 for p in p_dev_txt])]:
        for r, yt, yp, sc in zip(subset, ys, ps, p_test_txt if split_name == "test" else p_dev_txt):
            if yt != yp:
                errs.append({"split": split_name, "sample_id": r["sample_id"], "title": r["title"],
                             "source": r["source"], "follower": r["follower"], "view_ratio": round(r["view_ratio"], 3),
                             "y_true": yt, "y_pred": yp, "error_type": "漏报(FN)" if yt == 1 else "误报(FP)",
                             "model_score": round(sc, 4), "cause_category": "待人工归类", "note": ""})
    write_csv(os.path.join(OUT_DIR, "error_cases.csv"),
              ["split", "sample_id", "title", "source", "follower", "view_ratio", "y_true", "y_pred",
               "error_type", "model_score", "cause_category", "note"], errs[:60])

    # 20 条纯人工 vs 模型辅助盲测（匿名抽样，不预填结果，防事后补编）
    blind = random.Random(SEED).sample(test, min(20, len(test)))
    blind_ids = set(r["sample_id"] for r in blind)
    write_csv(os.path.join(OUT_DIR, "blind_test_20.csv"),
              ["sample_id", "title", "duration", "pubdate_str", "tname", "tid", "title_len"],
              [{k: r[k] for k in ["sample_id", "title", "duration", "pubdate_str", "tname", "tid", "title_len"]} for r in blind])
    key_map = {r["sample_id"]: (r["y"], round(sc, 4), "建议判为潜力选题" if sc >= t_txt else "建议判为普通选题") for r, sc in zip(test, p_test_txt)}
    write_csv(os.path.join(OUT_DIR, "blind_test_answer_key.csv"),
              ["sample_id", "y_true", "model_score", "model_suggestion"],
              [{"sample_id": r["sample_id"], "y_true": key_map[r["sample_id"]][0],
                "model_score": key_map[r["sample_id"]][1], "model_suggestion": key_map[r["sample_id"]][2]} for r in blind])
    write_csv(os.path.join(OUT_DIR, "blind_test_record_template.csv"),
              ["sample_id", "pure_human_label", "pure_human_seconds", "model_suggestion_seen",
               "assisted_label", "assisted_seconds", "case_note", "timestamp"],
              [{"sample_id": r["sample_id"], "pure_human_label": "", "pure_human_seconds": "",
                "model_suggestion_seen": "否", "assisted_label": "", "assisted_seconds": "",
                "case_note": "", "timestamp": ""} for r in blind])

    with open(os.path.join(OUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    lines = ["# 一键复现评测结果摘要", "", "复现命令：`python run_eval.py`（Python 3 标准库，随机种子 42）", "",
             "## 数据与时切分", "",
             "- 有效样本 %d 条；开发集 %d 条（%s ~ %s）；锁死测试集 %d 条（%s ~ %s）" % (
                 len(rows), len(dev), results["data"]["dev_date_range"][0], results["data"]["dev_date_range"][1],
                 len(test), results["data"]["test_date_range"][0], results["data"]["test_date_range"][1]),
             "- 标签：相对同榜单中位数倍率 >= %.1f 且发布满 %d 天；测试集正例 %d 条、负例 %d 条" % (
                 LABEL_RATIO, MIN_AGE_DAYS, sum(y_test), len(y_test) - sum(y_test)), "",
             "## 三档阶梯对照（同一锁死测试集）", "",
             "| 档位 | 阈值 | TP | FP | FN | TN | Precision | Recall | Macro-F1 | 命中情况 |",
             "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |"]
    for name, label in [("baseline_majority", "最笨基线（多数类）"),
                        ("context_only", "仅上下文基线"),
                        ("context_plus_text", "上下文 + 文本")]:
        m = results[name]
        lines.append("| %s | %.2f | %d | %d | %d | %d | %.4f | %.4f | %.4f | %s |" % (
            label, m["threshold"], m["TP"], m["FP"], m["FN"], m["TN"],
            m["precision"], m["recall"], m["macro_f1"], m["positive_hit"]))
    lines += ["", "开发集 5 折 Macro-F1（均值 ± 标准差）：仅上下文 %s；上下文+文本 %s" % (
        results["cv_dev_macro_f1"]["context_only"], results["cv_dev_macro_f1"]["context_plus_text"]), "",
        "## 分组审计（账号体量三分位，最终方案）", "",
        "| 子群体 | 样本数 | 误报率 FP | 漏报率 FN | Macro-F1 | 混淆矩阵(TP/FP/FN/TN) |",
        "| --- | :---: | :---: | :---: | :---: | --- |"]
    for a in audit:
        lines.append("| %s | %d | %.4f | %.4f | %.4f | %d/%d/%d/%d |" % (
            a["subgroup"], a["n"], a["fp_rate"], a["fn_rate"], a["macro_f1"],
            a["TP"], a["FP"], a["FN"], a["TN"]))
    lines += ["", "## 交付凭证", "",
              "- `error_cases.csv`：错例清单（测试集优先，不足 20 条补开发集），错因待人工归类",
              "- `blind_test_20.csv`：20 条匿名盲测样本（不含标签与模型分数）",
              "- `blind_test_record_template.csv`：纯人工 vs 模型辅助打分记录模板（须手填并附时间戳凭证）",
              "- `blind_test_answer_key.csv`：标准答案与模型建议，仅最终核对时使用，勿提前给盲测者", ""]
    with open(os.path.join(OUT_DIR, "evaluation_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("==== 复现完成 ====")
    print("样本 %d | 开发集 %d | 锁死测试集 %d | 正例 %d" % (
        len(rows), len(dev), len(test), sum(y_test)))
    for k in ("baseline_majority", "context_only", "context_plus_text"):
        m = results[k]
        print("%-20s P=%.4f R=%.4f MacroF1=%.4f  TP/FP/FN/TN=%d/%d/%d/%d" % (
            k, m["precision"], m["recall"], m["macro_f1"], m["TP"], m["FP"], m["FN"], m["TN"]))
    print("结果已写入 results/")


if __name__ == "__main__":
    main()
