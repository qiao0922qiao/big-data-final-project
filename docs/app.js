/* 官号文案网感预审器 · 纯前端推理（与根目录 预审器.py 逐行对齐） */
(function (global) {
  "use strict";
  const M = global.MODEL_B2;
  const LEX = global.RULES_LEXICON;
  const CLS = M.cls.map(Number);
  const LP = {};
  for (const k of Object.keys(M.lp)) LP[Number(k)] = M.lp[k];
  const W = {};
  for (const k of Object.keys(M.w)) W[Number(k)] = M.w[k];
  const TOT = {};
  for (const k of Object.keys(M.tot)) TOT[Number(k)] = M.tot[k];
  const V = M.V, ALPHA = M.alpha, TH_OVER = M.th_over, CUTS = M.cuts;
  const STOP = new Set(Array.from(LEX.STOP_CHARS));

  function chars(s) { return Array.from(String(s == null ? "" : s)); }
  function pyRound(x, n) {
    // Python round() 采用四舍六入五成双，避免与本地结果出现末位差异
    const f = Math.pow(10, n || 4);
    const y = x * f;
    const fl = Math.floor(y);
    const d = y - fl;
    let r = Math.abs(d - 0.5) < 1e-9 ? (fl % 2 === 0 ? fl : fl + 1) : Math.round(y);
    return (r < 0 ? -1 : 1) * Math.abs(r) / f;
  }
  function charNgrams(text, ns, cap) {
    cap = cap == null ? 60 : cap;
    const s = chars(text).slice(0, cap).filter(ch => !/\s/u.test(ch));
    const out = [];
    for (const n of ns) {
      for (let i = 0; i <= s.length - n; i++) out.push(n + ":" + s.slice(i, i + n).join(""));
    }
    return out;
  }
  function lenBin(n) { return n <= 10 ? "XS" : n <= 20 ? "S" : n <= 35 ? "M" : n <= 60 ? "L" : "XL"; }
  function histBin(v) {
    if (v == null || v === "") return "NA";
    for (let i = 0; i < CUTS.length; i++) if (v <= CUTS[i]) return "H" + i;
    return "H" + CUTS.length;
  }
  function proba(title, desc, line, month, histMed) {
    desc = desc || ""; line = line || "其他"; month = month == null ? 1 : Number(month);
    const t = charNgrams(title, [2, 3]).concat(charNgrams(desc, [2], 40).map(x => "D:" + x));
    const ctx = ["LINE=" + line, "LEN=" + lenBin(chars(title).length),
      "MON=" + String(month).padStart(2, "0"), "HBIN=" + histBin(histMed)];
    const v = Object.create(null);
    for (const x of ctx.concat(t)) v[x] = (v[x] || 0) + 0.8;
    let sq = 0;
    for (const k of Object.keys(v)) sq += v[k] * v[k];
    const norm = Math.sqrt(sq) || 1.0;
    const s = {};
    for (const c of CLS) {
      const den = TOT[c] + ALPHA * V;
      const wc = W[c];
      let acc = LP[c];
      for (const k of Object.keys(v)) {
        const cnt = Object.prototype.hasOwnProperty.call(wc, k) ? wc[k] : 0.0;
        acc += (v[k] / norm) * Math.log((cnt + ALPHA) / den);
      }
      s[c] = acc;
    }
    const mx = Math.max.apply(null, CLS.map(c => s[c]));
    const e = {};
    let z = 0;
    for (const c of CLS) { e[c] = Math.exp(s[c] - mx); z += e[c]; }
    const p = {};
    for (const c of CLS) p[c] = e[c] / z;
    return p;
  }

  function rules(title, desc, line) {
    const reasons = [], suggestions = [];
    const s = title || "";
    // 1) 强行谐音 / 叠字堆叠
    const cnt = Object.create(null);
    for (const c of chars(s)) {
      if (c >= "\u4e00" && c <= "\u9fff" && !STOP.has(c)) cnt[c] = (cnt[c] || 0) + 1;
    }
    const rep = Object.keys(cnt).filter(c => cnt[c] >= 3).map(c => c + "×" + cnt[c]);
    const xie = /.你太美|钵钵.|.[^，。！？]{0,2}冀|谐音/.test(s);
    if (rep.length || xie) {
      reasons.push("强行谐音/叠字堆叠（重复字：" + (rep.length ? rep.join("、") : "疑似谐音替换") + "）");
      suggestions.push("减少同一字的连续玩梗与谐音替换，先把核心信息说清楚");
    }
    // 2) 模板化句式
    const hits = LEX.TPL_WORDS.filter(w => s.includes(w));
    if (hits.length) {
      reasons.push("模板化句式（命中：" + hits.slice(0, 3).join("、") + "）");
      suggestions.push("避免套用高频网感模板，改用一句能落到具体事实的表述");
    }
    // 3) 空梗 / 信息不足
    const sd = s + (desc || "");
    const hasInfo = LEX.INFO_WORDS.some(w => sd.includes(w)) || /\p{Nd}/u.test(sd);
    if (!hasInfo && chars(s).length <= 30) {
      reasons.push("空梗/有效信息不足（标题与简介缺少具体地点、机构、事件或数字）");
      suggestions.push("在标题前 10 字补上地点、部门或具体事项，避免只玩梗不交代内容");
    }
    // 4) 本地身份冒犯风险
    if (LEX.LOCAL_WORDS.some(w => s.includes(w)) &&
        ["精神状态", "离谱", "抽象", "太美", "劝退", "慎入"].some(w => s.includes(w))) {
      reasons.push("本地身份冒犯/地域调侃风险");
      suggestions.push("涉及地域身份时去掉夸张调侃，改为中性介绍，防止评论区出现本地网友反对");
    }
    // 5) 低俗夸张
    const ex = LEX.EXAG_WORDS.filter(w => s.includes(w));
    if (ex.length) {
      reasons.push("夸张/擦边表达（命中：" + ex.slice(0, 3).join("、") + "）");
      suggestions.push("降低夸张形容词密度，与政务/公共服务账号身份保持匹配");
    }
    // 6) 情绪标点过载
    const bang = (s.match(/!/g) || []).length + (s.match(/！/g) || []).length;
    if (bang >= 2 || /[？！~]{3,}/.test(s)) {
      reasons.push("标点/情绪表达过载");
      suggestions.push("保留至多 1 个情绪标点");
    }
    if (!reasons.length) {
      reasons.push("未触发明显过载规则（表达相对克制）");
      suggestions.push("保持现有信息密度，无需大改；发布前仍建议核对事实与口径");
    }
    return { reasons: reasons, suggestions: suggestions };
  }

  function review(account, title, desc, line, month, histMed) {
    desc = desc || ""; line = line || "其他";
    const p = proba(title, desc, line, month, histMed);
    let level = CLS[0];
    for (const c of CLS) if (p[c] > p[level]) level = c;
    if (p[2] >= TH_OVER) level = 2;
    const r = rules(title, desc, line);
    const allReasons = r.reasons.join(" ");
    const needReview = (p[2] >= TH_OVER) || (level === 2) ||
      allReasons.includes("强行谐音") || allReasons.includes("本地身份") || allReasons.includes("空梗");
    const labels = { 0: "0 无网感", 1: "1 克制有网感", 2: "2 网感过载" };
    const probs = {};
    for (const c of CLS) probs[String(c)] = pyRound(p[c], 4);
    return {
      "账号": account || "", "标题/文案": title || "", "内容简介": desc,
      "网感等级": labels[level], "等级数字": level,
      "过载风险概率": pyRound(p[2], 4),
      "各等级概率": probs,
      "风险原因": r.reasons, "改写建议": r.suggestions,
      "是否需要人工复核": needReview ? "是" : "否",
      "提示": "过载阈值=" + TH_OVER.toFixed(2) + "（开发集保 Recall≥0.70 选定）；模型仅给历史相似信号，不替代编辑把关"
    };
  }

  global.GuanhaoReview = { review: review, proba: proba, rules: rules, pyRound: pyRound };
})(typeof window !== "undefined" ? window : globalThis);
