# -*- coding: utf-8 -*-
"""
「官号文案网感预审器」——发布前交互式预审
========================================
按小组最初约定，运营人员输入：选择账号、粘贴标题/文案、填一句视频内容简介。
系统输出：
  1. 网感等级：0 无网感 / 1 克制有网感 / 2 网感过载
  2. 过载风险概率 P(M=2)
  3. 风险原因：空梗、强行谐音、模板化、本地身份冒犯、低俗夸张、信息不足等
  4. 改写建议
  5. 是否需要人工复核

模型部分来自 train_classifier.py 保存的 model_b2.json（三分类 MNB，纯 X 特征）；
风险原因与改写建议为可解释规则层，不依赖点赞/转发/评论等发布后数据。
用法：
  python 预审器.py                       # 运行内置示例
  python 预审器.py "账号" "标题" "简介"   # 自定义输入
"""
import json
import math
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(HERE, "model_b2.json"), encoding="utf-8"))
CLS = [int(c) for c in M["cls"]]
LP = {int(k): v for k, v in M["lp"].items()}
W = {int(k): {f: v for f, v in d.items()} for k, d in M["w"].items()}
TOT = {int(k): v for k, v in M["tot"].items()}
V = M["V"]
ALPHA = M["alpha"]
TH_OVER = M["th_over"]
CUTS = M["cuts"]
GLOBAL_HIST_MED = M["global_hist_median"]

def char_ngrams(text, ns, cap=60):
    s = "".join(ch for ch in str(text)[:cap] if not ch.isspace())
    return ["%d:%s" % (n, s[i:i + n]) for n in ns for i in range(len(s) - n + 1)]

def len_bin(n):
    return "XS" if n <= 10 else "S" if n <= 20 else "M" if n <= 35 else "L" if n <= 60 else "XL"

def hist_bin(v):
    if v is None: return "NA"
    for i, c in enumerate(CUTS):
        if v <= c: return "H%d" % i
    return "H%d" % len(CUTS)

def proba(title, desc="", line="其他", month=1, hist_med=None):
    t = char_ngrams(title, (2, 3)) + ["D:" + x for x in char_ngrams(desc, (2,), cap=40)]
    ctx = ["LINE=" + (line or "其他"), "LEN=" + len_bin(len(title)),
           "MON=%02d" % month, "HBIN=" + hist_bin(hist_med)]
    v = defaultdict(float)
    for x in ctx + t:
        v[x] += 0.8
    norm = math.sqrt(sum(a * a for a in v.values())) or 1.0
    vec = {k: a / norm for k, a in v.items()}
    s = {}
    for c in CLS:
        den = TOT[c] + ALPHA * V
        s[c] = LP[c] + sum(val * math.log((W[c].get(k, 0.0) + ALPHA) / den) for k, val in vec.items())
    mx = max(s.values())
    e = {c: math.exp(s[c] - mx) for c in CLS}
    z = sum(e.values())
    return {c: e[c] / z for c in CLS}

# ---------- 可解释规则层（纯发布前文本） ----------
TPL_WORDS = ["不是", "而是", "谁懂", "正确打开方式", "很想你", "申请出战", "家人们",
             "直接封神", "狠狠拿捏", "一键生成", "我不允许", "赶SHI", "整活", "离谱"]
EXAG_WORDS = ["性感", "猛男", "赤膊", "太美", "封神", "绝了", "天花板", "全网", "震撼"]
LOCAL_WORDS = ["冀", "鲁", "豫", "粤", "川", "湘", "鄂", "苏", "浙", "皖", "赣", "闽", "晋",
               "陕", "甘", "辽", "吉", "黑", "云南", "贵州", "广西", "海南", "新疆", "西藏",
               "内蒙", "哈尔滨", "淄博", "随州", "嵩山", "河北", "河南", "山东", "山西"]
INFO_WORDS = ["景区", " Museum", "博物馆", "文旅", "公安", "消防", "卫健", "天气", "铁路",
              "政策", "通知", "公告", "服务", "活动", "门票", "开放", "提醒", "科普", "预警",
              "高铁", "车站", "医院", "门诊", "机场", "消防员", "民警", "急救", "招生", "大学"]
STOP_CHARS = set("的一是不了在人有我他这个们中来上大为和国地到以说时要就出会可也你对生能而子那得于着下自之年过发后作里用道行所然家种事成方多经么去法学如都同现当没动面起看定天分还进好小部其些主样理心她本前开但因只从想实日军者意无力它与长把机十民第公此已工使情明性知全三又相关点正业外将两高间由问很最重并物手应战向头文体政美相见被利什二等产或新己制身果加西斯月话合回特代内信表化老给世位次度门任常先海通教儿原东声提立及比员解水名真论处走义各入几口认条平系气题活尔更别打女变四神总何电数安少报才结反受目太量再感建务做接必场件计管期市直德资命山金指克许统区保至队形社便空决治展马科司五基眼书非则听白却界达光放强即像难且权思王象完设式色路记南品住告类求据程北边死张该交规万取拉格望觉术领共确传师观清今切院让识候带导争运笑飞风步改收根干造言联持组每济车亲极林服快办议往元英士证近失转夫令准布始怎呢存未远叫台单影具罗字爱击流备兵连调深商算质团集百需价花党华城石级整府离况亚请技际约示复病息究线似官火断精满支视消越器容照须九增研写称企功包片史委乎查轻易早曾除农找装广显吧阿李标谈吃图念六引历首医局突程")
# 上面字符串里的空格/Museum 只是注释样例，下面清洗
INFO_WORDS = [w for w in INFO_WORDS if w.strip() and w.strip() != "Museum"]

def rules(title, desc, line):
    reasons, suggestions = [], []
    s = title or ""
    # 1) 强行谐音 / 叠字堆叠
    zh = [c for c in s if "\u4e00" <= c <= "\u9fff" and c not in STOP_CHARS]
    cnt = defaultdict(int)
    for c in zh: cnt[c] += 1
    rep = [(c, n) for c, n in cnt.items() if n >= 3]
    xie = bool(re.search(r".你太美|钵钵.|.[^，。！？]{0,2}冀|谐音", s))
    if rep or xie:
        reasons.append("强行谐音/叠字堆叠（重复字：%s）" % ("、".join(c + "×%d" % n for c, n in rep) or "疑似谐音替换"))
        suggestions.append("减少同一字的连续玩梗与谐音替换，先把核心信息说清楚")
    # 2) 模板化句式
    hits = [w for w in TPL_WORDS if w in s]
    if hits:
        reasons.append("模板化句式（命中：%s）" % "、".join(hits[:3]))
        suggestions.append("避免套用高频网感模板，改用一句能落到具体事实的表述")
    # 3) 空梗 / 信息不足
    has_info = any(w in (s + desc) for w in INFO_WORDS) or bool(re.search(r"\d", s + desc))
    if not has_info and len(s) <= 30:
        reasons.append("空梗/有效信息不足（标题与简介缺少具体地点、机构、事件或数字）")
        suggestions.append("在标题前 10 字补上地点、部门或具体事项，避免只玩梗不交代内容")
    # 4) 本地身份冒犯风险
    if any(w in s for w in LOCAL_WORDS) and any(w in s for w in ("精神状态", "离谱", "抽象", "太美", "劝退", "慎入")):
        reasons.append("本地身份冒犯/地域调侃风险")
        suggestions.append("涉及地域身份时去掉夸张调侃，改为中性介绍，防止评论区出现本地网友反对")
    # 5) 低俗夸张
    ex = [w for w in EXAG_WORDS if w in s]
    if ex:
        reasons.append("夸张/擦边表达（命中：%s）" % "、".join(ex[:3]))
        suggestions.append("降低夸张形容词密度，与政务/公共服务账号身份保持匹配")
    # 6) 情绪标点过载
    if s.count("!") + s.count("！") >= 2 or re.search(r"[？！~]{3,}", s):
        reasons.append("标点/情绪表达过载")
        suggestions.append("保留至多 1 个情绪标点")
    if not reasons:
        reasons.append("未触发明显过载规则（表达相对克制）")
        suggestions.append("保持现有信息密度，无需大改；发布前仍建议核对事实与口径")
    return reasons, suggestions

def review(account, title, desc="", line="其他", month=1, hist_med=None):
    p = proba(title, desc, line, month, hist_med)
    level = max(p, key=lambda k: p[k])
    if p[2] >= TH_OVER:
        level = 2
    reasons, suggestions = rules(title, desc, line)
    need_review = (p[2] >= TH_OVER) or (level == 2) or any(
        k in " ".join(reasons) for k in ("强行谐音", "本地身份", "空梗"))
    return {
        "账号": account, "标题/文案": title, "内容简介": desc,
        "网感等级": {0: "0 无网感", 1: "1 克制有网感", 2: "2 网感过载"}[level],
        "过载风险概率": round(p[2], 4),
        "各等级概率": {str(k): round(v, 4) for k, v in p.items()},
        "风险原因": reasons, "改写建议": suggestions,
        "是否需要人工复核": "是" if need_review else "否",
        "提示": "过载阈值=%.2f（开发集保 Recall≥0.70 选定）；模型仅给历史相似信号，不替代编辑把关" % TH_OVER,
    }

if __name__ == "__main__":
    if len(sys.argv) >= 3:
        out = review(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "", "文旅")
    else:
        out = review("河北文旅", "冀冀棒、钵钵冀、冀你太美", "介绍河北文旅资源与特色美食", "文旅")
    print(json.dumps(out, ensure_ascii=False, indent=2))
