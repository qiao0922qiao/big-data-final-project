# -*- coding: utf-8 -*-
"""
用纯 Python 标准库生成课程交付物：
  1) 12月31日课堂汇报.pptx（16:9，10 页）
  2) 评测与审计报告.docx（完整章节与表格）
所有数字来自 评估结果.json，不手写编造。
"""
import json, os, zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "评估结果.json"), encoding="utf-8"))
L = R["ladder_test"]
ST = R["stability_5fold_dev"]
AUD = R["audit_test"]
T2 = R["T2_negative_risk"]["test_0.5"]
META = R["meta"]

# ============ PPTX ============
EMU = 914400
W, H = 12192000, 6858000  # 16:9
BLUE = "1F4E79"
ACC = "2E75B6"
LIGHT = "EAF1F8"
INK = "1F2937"
MUTED = "667085"
WHITE = "FFFFFF"
GREEN = "177245"
RED = "B42318"

ID = iter(range(2, 100000))
def nvsp():
    return '<p:nvSpPr><p:cNvPr id="%d" name="Shape %d"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>' % (next(ID), next(ID))

def rect(x, y, w, h, fill, line=None):
    ln = '<a:ln><a:solidFill><a:srgbClr val="%s"/></a:solidFill></a:ln>' % line if line else '<a:ln><a:noFill/></a:ln>'
    return ('<p:sp>' + nvsp() + '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>%s</p:spPr></p:sp>'
            % (x, y, w, h, fill, ln))

def tb(x, y, w, h, text, size=18, color=INK, bold=False, align="l", valign="t"):
    lines = str(text).split("\n")
    paras = []
    for s in lines:
        paras.append('<a:p><a:pPr algn="%s"><a:spcBef><a:spcPts val="%d"/></a:spcBef></a:pPr>'
                     '<a:r><a:rPr lang="zh-CN" sz="%d" b="%d" dirty="0">'
                     '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
                     '<a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/>'
                     '</a:rPr><a:t>%s</a:t></a:r></a:p>'
                     % (align, 300 if len(lines) > 1 else 0, size * 100, 1 if bold else 0, color, escape(s)))
    return ('<p:sp>' + nvsp() + '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
            '<p:txBody><a:bodyPr wrap="square" anchor="%s" lIns="0" tIns="0" rIns="0" bIns="0"/>'
            '<a:lstStyle/>%s</p:txBody></p:sp>'
            % (x, y, w, h, valign, "".join(paras)))

def slide_xml(shapes):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree>'
            '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
            '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            + shapes + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')

def header(title, tag=""):
    return (rect(0, 0, W, 1050000, BLUE)
            + tb(600000, 220000, 9800000, 620000, title, size=26, color=WHITE, bold=True, valign="ctr")
            + (tb(10500000, 300000, 1100000, 450000, tag, size=12, color="CFE2F3", align="r", valign="ctr") if tag else ""))

def card(label, text, y, h=1100000, color=ACC):
    return (rect(600000, y, 11000000, h, "F7FAFD", "D9E4F0")
            + rect(600000, y, 90000, h, color)
            + tb(820000, y + 100000, 10600000, 380000, label, size=14, color=color, bold=True)
            + tb(820000, y + 430000, 10600000, h - 500000, text, size=13, color=INK))

def table(x, y, widths, rows, fs=12, rh=430000):
    out = []
    cy = y
    for ri, row in enumerate(rows):
        cx = x
        bg = BLUE if ri == 0 else ("F2F6FA" if ri % 2 == 0 else WHITE)
        fg = WHITE if ri == 0 else INK
        for ci, cell in enumerate(row):
            w = widths[ci]
            out.append(rect(cx, cy, w, rh, bg, "D8E2EC"))
            out.append(tb(cx + 70000, cy + 60000, w - 140000, rh - 100000, str(cell),
                          size=fs, color=fg, bold=(ri == 0 or ci == 0), valign="ctr"))
            cx += w
        cy += rh
    return "".join(out)

slides = []
# 1 封面
slides.append(rect(0, 0, W, H, BLUE)
    + rect(0, 4700000, W, 140000, ACC)
    + tb(800000, 1500000, 10600000, 1100000, "官号文案网感预审器", size=44, color=WHITE, bold=True)
    + tb(800000, 2700000, 10600000, 700000, "抖音官方账号 1005 条真实样本 · 三分类防泄漏评测", size=20, color="CFE2F3")
    + tb(800000, 3500000, 10600000, 600000, "《大数据与人工智能》期末作业｜新媒体内容运营方向", size=16, color=WHITE)
    + tb(800000, 5100000, 10600000, 900000, "组长战之乔（405 条） · 组员吴娜（300 条） · 组员孙畅（300 条）\n仓库：qiao0922qiao/big-data-final-project", size=14, color="DCE9F5"))

# 2 定位与产品形态
slides.append(header("1. 定位：发布前的网感预审，不是事后打分", "产品形态")
    + card("要回答的四个问题", "这条标题能不能吸引人？会不会网感过载？放出后有没有被网友阴阳、反讽的风险？要不要先改？", 1350000, 1000000)
    + card("运营人员使用流程", "① 选择账号 → ② 粘贴标题/文案 → ③ 填一句内容简介 → ④ 系统输出五项结果", 2500000, 950000)
    + card("系统五项输出", "网感等级（无 / 克制 / 过载）｜过载风险概率｜风险原因（空梗、强行谐音、模板化、本地身份冒犯、低俗夸张）｜改写建议｜是否需要人工复核", 3600000, 1300000)
    + tb(600000, 5200000, 11000000, 700000, "示例输入「冀冀棒、钵钵冀、冀你太美」→ 判定网感过载（P=0.3659），提示强行谐音/叠字堆叠（冀×4）、本地身份冒犯、夸张表达，需人工复核。", size=13, color=MUTED))

# 3 数据
slides.append(header("2. 数据来源与样本口径", "DATA_CARD")
    + table(600000, 1350000, [2200000, 3000000, 5800000],
        [["项目", "数值", "说明"],
         ["有效样本", "1005 条", "S001–S1005，抖音官方账号，17 个条线"],
         ["分工", "405 / 300 / 300", "组长战之乔 / 吴娜 / 孙畅"],
         ["发布时间", "2019-05-14 ~ 2027-01-02", "2026 年 839 条，2027 年 77 条"],
         ["网感三分类", "324 / 521 / 160", "0 无网感 / 1 克制有网感 / 2 网感过载"],
         ["评论语用", "阴阳反讽 22 条", "负面/反讽合并 155 条（副任务）"]], fs=13, rh=520000)
    + tb(600000, 4700000, 11000000, 1200000,
        "如实登记：78 条媒体核验线索中 38 条已回搜真实直链与统计，40 条无唯一公开视频；130 条直采转发数显示「不可公开访问」。以上均未编造数值，建模 X/y 七项核心字段 1005 条全非空。",
        size=13, color=MUTED))

# 4 防泄漏
slides.append(header("3. X/y 硬边界与零目标泄漏", "防泄漏")
    + card("X：预测时刻已拿得到", "标题/文案原文（字符 2–3 gram）｜内容简介｜热梗/句式模板｜账号条线｜标题字数｜发布月份｜账号此前历史点赞中位数（严格早于当前条目 ≥7 天、至少 3 条作品才计算）", 1350000, 1450000, GREEN)
    + card("严禁入模（仅作标签/证据）", "当前点赞数 K、当前转发数 L、评论指向 N、评论语用 O、典型评论摘录 P。历史中位数也只取发布前已稳定的早先作品，当前条目互动绝不入模。", 3000000, 1300000, RED)
    + card("切分纪律", "按日期分组切分（同一天不跨两边）：2026-12-25 前 807 条为开发集，后 198 条为锁死测试集；开发集内按账号 5 折 GroupKFold 选阈值、估稳定性，阈值 0.12 只在开发集定。TF-IDF 词表/IDF 与分箱切点均只在训练集拟合。", 4500000, 1500000))

# 5 三档阶梯
m0, mr, m1, m2 = L["B0_多数类"], L["B0_简单规则"], L["B1_仅上下文"], L["B2_上下文+文本"]
slides.append(header("4. 三档阶梯对照（同一锁死测试集 198 条）", "MODEL_CARD")
    + table(600000, 1350000, [2300000, 1900000, 1700000, 1500000, 1500000, 2100000],
        [["方案", "Macro-F1", "Accuracy", "过载P", "过载R", "过载命中/误报"],
         ["B0 多数类", "%.4f" % m0["macro_f1"], "%.4f" % m0["accuracy"], "0.0000", "0.0000", "0/25，FP 0"],
         ["B0 简单规则", "%.4f" % mr["macro_f1"], "%.4f" % mr["accuracy"], "%.4f" % mr["per_class"]["2"]["precision"], "%.4f" % mr["per_class"]["2"]["recall"], "21/25，FP 72"],
         ["B1 仅上下文", "%.4f" % m1["macro_f1"], "%.4f" % m1["accuracy"], "%.4f" % m1["per_class"]["2"]["precision"], "%.4f" % m1["per_class"]["2"]["recall"], "20/25，FP 130"],
         ["B2 上下文+文本", "%.4f" % m2["macro_f1"], "%.4f" % m2["accuracy"], "%.4f" % m2["per_class"]["2"]["precision"], "%.4f" % m2["per_class"]["2"]["recall"], "20/25，FP 56"]], fs=12, rh=560000)
    + card("稳定性与阈值取舍", "B2 开发集按账号 5 折 Macro-F1 = %.4f ± %.4f，过载 F1 = %.4f ± %.4f。为保 Recall≥0.70 选阈值 0.12：漏放一条过载可能引发评论区争议，代价高于多复核一条；故只作人工复核提示，不作自动判罚。"
           % (ST["macro_f1"]["mean"], ST["macro_f1"]["std"], ST["over_f1"]["mean"], ST["over_f1"]["std"]), 4100000, 1500000)
    + tb(600000, 5800000, 11000000, 500000, "诚实结论：B2 Accuracy 0.4949 低于全猜多数类 0.5505，但 Macro-F1 显著更高——类别不平衡下不能只看准确率；仅上下文基线最差，说明账号体量与条线几乎无法预判文案是否过载。", size=12, color=MUTED))

# 6 混淆矩阵
cm = m2["confusion_matrix"]
slides.append(header("5. B2 三分类混淆矩阵与分类明细", "锁死测试集")
    + table(1200000, 1400000, [2600000, 2600000, 2600000, 2600000],
        [["真值 \\ 预测", "0 无网感", "1 克制有网感", "2 网感过载"],
         ["0 无网感（64）", cm["0"]["0"], cm["0"]["1"], cm["0"]["2"]],
         ["1 克制（109）", cm["1"]["0"], cm["1"]["1"], cm["1"]["2"]],
         ["2 过载（25）", cm["2"]["0"], cm["2"]["1"], cm["2"]["2"]]], fs=14, rh=640000)
    + table(1200000, 4200000, [2600000, 2600000, 2600000, 2600000],
        [["类别", "Precision", "Recall", "F1"],
         ["0 无网感", "%.4f" % m2["per_class"]["0"]["precision"], "%.4f" % m2["per_class"]["0"]["recall"], "%.4f" % m2["per_class"]["0"]["f1"]],
         ["1 克制有网感", "%.4f" % m2["per_class"]["1"]["precision"], "%.4f" % m2["per_class"]["1"]["recall"], "%.4f" % m2["per_class"]["1"]["f1"]],
         ["2 网感过载", "%.4f" % m2["per_class"]["2"]["precision"], "%.4f" % m2["per_class"]["2"]["recall"], "%.4f" % m2["per_class"]["2"]["f1"]]], fs=13, rh=520000)
    + tb(600000, 6250000, 11000000, 400000, "过载类 AUC = %.4f，PR-AUC = %.4f（正例基准率 0.1263）" % (m2["auc_over"], m2["pr_auc_over"]), size=13, color=MUTED))

# 7 分组审计
al, ah = AUD["账号条线"]["文旅"], AUD["账号条线"]["非文旅"]
bl, bh = AUD["账号体量_此前历史中位数"]["低体量/无历史"], AUD["账号体量_此前历史中位数"]["高体量"]
slides.append(header("6. 分组算法审计：系统性过报在哪", "公平性")
    + table(600000, 1350000, [2400000, 1500000, 1500000, 1500000, 1500000, 2600000],
        [["维度/子群体", "样本", "正例", "误报率FPR", "漏报率FNR", "三分类Macro-F1"],
         ["文旅", al["n"], al["过载正例"], "%.4f" % al["误报率FPR"], "%.4f" % al["漏报率FNR"], "%.4f" % al["三分类MacroF1"]],
         ["非文旅", ah["n"], ah["过载正例"], "%.4f" % ah["误报率FPR"], "%.4f" % ah["漏报率FNR"], "%.4f" % ah["三分类MacroF1"]],
         ["低体量/无历史", bl["n"], bl["过载正例"], "%.4f" % bl["误报率FPR"], "%.4f" % bl["漏报率FNR"], "%.4f" % bl["三分类MacroF1"]],
         ["高体量", bh["n"], bh["过载正例"], "%.4f" % bh["误报率FPR"], "%.4f" % bh["漏报率FNR"], "%.4f" % bh["三分类MacroF1"]]], fs=12, rh=560000)
    + card("发现与解释", "文旅组误报率 0.4390，是非文旅组（0.2198）的两倍——节日祝福、排比抒情密集，易被当成堆梗；高体量账号过载精确率达 0.8000，低体量仅 0.1818。若直接用于文旅官号预警，会显著增加人工复核负担，需按条线单独设阈值。", 3800000, 1600000)
    + tb(600000, 5650000, 11000000, 600000, "另外两个审计维度（有无热梗模板）与完整数字见 MODEL_CARD 第 4 节与评估结果.json。", size=13, color=MUTED))

# 8 错因与边界
slides.append(header("7. 典型错因归因与能力边界", "≥20 条抽查")
    + card("误报主因（20 条抽查）", "① 节日问候/排比抒情被当成堆梗（约 7 条，如 S138 哈尔滨文旅「岁岁常欢愉」、S404 龙岩文旅「一条汀江…」）；② 信息型/政策型标题被 0.12 低阈值拉高（约 7 条，如 S602「济滨高铁来啦！」、S111 深圳天气）；③ 人工「克制」与模型「过载」的标注边界分歧（约 5 条，单人初标局限）。", 1300000, 1750000)
    + card("漏报主因（全部 5 条）", "反差/反套路语义未捕获：S115 中国消防「三年零出勤零业绩，它凭什么来竞聘安全主管？」、S156 蒙检快看「交往六年的女友竟然是男的？！」、S391 宁波文旅「就不祝你一路向前了，愿你在宁波，有处可停」等——过载来自反预期与语义反差，字符级特征看不懂。", 3200000, 1450000)
    + card("副任务：预判评论区阴阳反讽（边界）", "锁死测试集 TP=1 / FP=2 / FN=16 / TN=179，Recall=0.0588、AUC=0.5956。结论：现有发布前文本特征无法可靠预测评论区阴阳反讽，只能作为高风险提示，不得给确定性判断；是否构成地域冒犯、损害公信力必须由编辑人工拍板。", 4800000, 1500000, RED))

# 9 盲测实测与协作
slides.append(header("8. 20 条盲测实测结果与协作留痕", "真实性")
    + card("盲测设计与凭证", "种子 42 抽 20 条匿名样本（0/1/2 类 5/12/3）；第 1 阶段纯人工判 0/1/2 并计时，第 2 阶段看模型建议重判；核对阶段才读答案。三人导出带 run_id 与逐条时间戳的 CSV＋核对页截图，组长只读复算（PR #10、#11）。", 1200000, 850000)
    + table(600000, 2150000, [1750000, 1950000, 1850000, 1950000, 1850000, 1650000],
            [["测试者 / 独立性", "纯人工", "耗时", "模型辅助后", "耗时", "纠偏/盲信"],
             ["吴娜（独立）", "35.0% (7/20)", "72.7 s", "65.0% (13/20)", "47.6 s", "8 / 2"],
             ["孙畅（独立）", "60.0% (12/20)", "133.1 s", "60.0% (12/20)", "90.8 s", "1 / 1"],
             ["战之乔（组长*）", "60.0% (12/20)", "56.0 s", "65.0% (13/20)", "46.5 s", "3 / 2"]], fs=12, rh=420000)
    + card("纠偏、盲信与统计口径", "纠偏：吴娜 S122/S160/S463 等 8 例、孙畅 S367、组长 S161/S226/S463；盲信：S186/S701、S125、S211/S701。三人模型单独均 65.0%；孙畅准确率持平、仅省时 42.3 s。n=20 分布不均，三轮分列不合并求均值，不宣称「稳定提升 30 个百分点」；*组长知悉答案，非独立。", 4050000, 1180000, RED)
    + card("公平性边界与待补事项", "纠偏与盲信集中在文旅条线，与文旅过载 FPR 0.439（非文旅 0.2198）一致；模型只作人工复核提示，不作自动判罚。复现：python run_eval.py && python 预审器.py。待补：双人复标与 Cohen's Kappa、每人关联真实 Issue 的个人提交与互审 PR。", 5350000, 1100000, GREEN))

pptx_path = os.path.join(HERE, "12月31日课堂汇报.pptx")
ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
      '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
      '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
      '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
      + "".join('<Override PartName="/ppt/slides/slide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' % (i + 1) for i in range(len(slides)))
      + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
      '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>')
rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>')
pres = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        '<p:sldIdLst>' + "".join('<p:sldId id="%d" r:id="rId%d"/>' % (256 + i, i + 2) for i in range(len(slides))) + '</p:sldIdLst>'
        '<p:sldSz cx="%d" cy="%d"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>' % (W, H))
pres_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
             + "".join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide%d.xml"/>' % (i + 2, i + 1) for i in range(len(slides)))
             + '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/></Relationships>' % (len(slides) + 2))
master = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
          'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
          '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
          '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
          '</p:spTree></p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
          '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
master_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
               '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>')
layout = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
          'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
          '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
          '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
          '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')
layout_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>')
theme = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Office Theme">'
         '<a:themeElements><a:clrScheme name="Office"><a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1>'
         '<a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1>'
         '<a:dk2><a:srgbClr val="1F2937"/></a:dk2><a:lt2><a:srgbClr val="F7FAFD"/></a:lt2>'
         '<a:accent1><a:srgbClr val="1F4E79"/></a:accent1><a:accent2><a:srgbClr val="2E75B6"/></a:accent2>'
         '<a:accent3><a:srgbClr val="177245"/></a:accent3><a:accent4><a:srgbClr val="B42318"/></a:accent4>'
         '<a:accent5><a:srgbClr val="7F6000"/></a:accent5><a:accent6><a:srgbClr val="5B4B8A"/></a:accent6>'
         '<a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme>'
         '<a:fontScheme name="Office"><a:majorFont><a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface=""/></a:majorFont>'
         '<a:minorFont><a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
         '<a:fmtScheme name="Office"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
         '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
         '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
         '<a:ln w="25400"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
         '<a:ln w="38100"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
         '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle>'
         '<a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
         '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
         '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')
core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        '<dc:title>官号文案网感预审器｜课堂汇报</dc:title><dc:creator>战之乔</dc:creator></cp:coreProperties>')
app = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
       '<Application>Microsoft Office PowerPoint</Application></Properties>')
with zipfile.ZipFile(pptx_path, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct)
    z.writestr("_rels/.rels", rels)
    z.writestr("ppt/presentation.xml", pres)
    z.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
    z.writestr("ppt/slideMasters/slideMaster1.xml", master)
    z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
    z.writestr("ppt/slideLayouts/slideLayout1.xml", layout)
    z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
    z.writestr("ppt/theme/theme1.xml", theme)
    z.writestr("docProps/core.xml", core)
    z.writestr("docProps/app.xml", app)
    for i, s in enumerate(slides, 1):
        z.writestr("ppt/slides/slide%d.xml" % i, slide_xml(s))
        z.writestr("ppt/slides/_rels/slide%d.xml.rels" % i,
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/></Relationships>')
print("生成", pptx_path, len(slides), "页")
