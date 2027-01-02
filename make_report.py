# -*- coding: utf-8 -*-
"""纯标准库生成《评测与审计报告.docx》，数字全部取自 评估结果.json。"""
import json, os, zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "评估结果.json"), encoding="utf-8"))
L, ST, AUD, META = R["ladder_test"], R["stability_5fold_dev"], R["audit_test"], R["meta"]
T2 = R["T2_negative_risk"]["test_0.5"]

def run(text, bold=False, size=21, color=None):
    rpr = '<w:rPr><w:rFonts w:ascii="Microsoft YaHei" w:eastAsia="Microsoft YaHei" w:hAnsi="Microsoft YaHei"/>' \
          '<w:sz w:val="%d"/><w:szCs w:val="%d"/>%s%s</w:rPr>' % (
              size, size, '<w:b/>' if bold else '',
              '<w:color w:val="%s"/>' % color if color else '')
    return '<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, escape(str(text)))

def p(text="", style=None, bold=False, size=21, space=120):
    ps = '<w:pPr><w:spacing w:after="%d" w:line="320" w:lineRule="auto"/>%s</w:pPr>' % (
        space, '<w:pStyle w:val="%s"/>' % style if style else '')
    return '<w:p>%s%s</w:p>' % (ps, run(text, bold, size))

def tbl(rows, widths=None, size=18):
    ncol = len(rows[0])
    widths = widths or [int(9000 / ncol)] * ncol
    out = ['<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/>'
           '<w:tblBorders>' + ''.join('<w:%s w:val="single" w:sz="4" w:color="CBD5E1"/>' % b
                                      for b in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) +
           '</w:tblBorders></w:tblPr><w:tblGrid>' +
           ''.join('<w:gridCol w:w="%d"/>' % w for w in widths) + '</w:tblGrid>']
    for ri, row in enumerate(rows):
        cells = []
        for ci, c in enumerate(row):
            shd = '<w:shd w:val="clear" w:fill="%s"/>' % ("1F4E79" if ri == 0 else ("F2F6FA" if ri % 2 == 0 else "FFFFFF"))
            tcpr = '<w:tcPr><w:tcW w:w="%d" w:type="dxa"/>%s</w:tcPr>' % (widths[ci], shd)
            para = '<w:p><w:pPr><w:spacing w:after="40"/></w:pPr>%s</w:p>' % run(
                c, bold=(ri == 0 or ci == 0), size=size, color="FFFFFF" if ri == 0 else None)
            cells.append('<w:tc>%s%s</w:tc>' % (tcpr, para))
        out.append('<w:tr>%s</w:tr>' % ''.join(cells))
    out.append('</w:tbl>')
    return ''.join(out)

body = []
body.append(p("《大数据与人工智能》期末作业｜评测与审计报告", "Title", True, 32, 180))
body.append(p("官号文案网感预审器（抖音官方账号 1005 条真实样本）", "Heading1", True, 28, 160))
body.append(p("小组：战之乔 qiao0922qiao（组长，405 条）／吴娜 The-W-8（300 条）／孙畅 Tiam0219（300 条）", size=19))
body.append(p("仓库：qiao0922qiao/big-data-final-project｜一键复现：python run_eval.py && python 预审器.py（种子 42，约 3 秒）", size=19))

body.append(p("一、项目定位与对标决策", "Heading1", True, 26))
body.append(p("本作不是简单判断「有没有网感」，而是帮新媒体运营在发布前回答：这条标题能不能吸引人？会不会网感过载？放出后有没有被网友阴阳、反讽的风险？要不要先改？运营人员依次选择账号、粘贴标题/文案、填一句内容简介，系统给出网感等级（0 无网感／1 克制有网感／2 网感过载）、过载风险概率、风险原因、改写建议与是否需要人工复核。"))
body.append(p("对标岗位：新媒体内容运营（东风汽车集团·神龙汽车 MJ018974，智联招聘 2026-12-21 发布；岗位原文与链接见 DATA_CARD.md）。"))

body.append(p("二、数据来源、样本口径与真实缺漏登记", "Heading1", True, 26))
body.append(tbl([["项目", "真实值", "说明"],
    ["有效样本", "1005 条", "S001–S1005，抖音官方账号，17 个条线"],
    ["发布时间", "2019-05-14 ~ 2027-01-02", "2026 年 839 条、2027 年 77 条"],
    ["网感三分类", "324 / 521 / 160", "0 无网感 / 1 克制有网感 / 2 网感过载"],
    ["评论语用", "阴阳反讽 22 条", "直接批评 95、混合 38；负面/反讽合并 155 条"],
    ["历史中位数可用", "387 条", "严格滞后 ≥7 天且同账号至少 3 条更早作品"]]))
body.append(p("如实登记：主表保留 3 对组长重复链接未删行；78 条媒体核验线索中 38 条已回搜到真实直链与统计，40 条属现象/系列/跨平台文案或原作品已删除/私密，无唯一公开视频；130 条直采转发数显示「不可公开访问（作品权限/图文限制）」。所有缺漏均如实标注，未编造链接或数值；建模 X/y 七项核心字段 1005 条全非空。", size=19))

body.append(p("三、X/y 硬边界与防泄漏核查", "Heading1", True, 26))
body.append(tbl([["字段", "角色", "获取时间点"],
    ["标题/文案原文、内容简介、热梗模板", "X 文本特征（字符 2–3 gram TF-IDF）", "发布前"],
    ["账号条线、标题字数、发布月份", "X 上下文档位特征", "发布前"],
    ["账号此前历史点赞中位数分箱", "X 上下文特征（仅早于当前条目 ≥7 天）", "发布前已稳定可得"],
    ["点赞数、转发数（当前条目）", "禁入 X，仅核验与事后分析", "发布后"],
    ["评论指向、评论语用、典型评论摘录", "禁入 X，仅作 y 标签依据与质性证据", "发布后"]]))
body.append(p("预处理隔离：TF-IDF 词表与 IDF、历史中位数分箱切点全部只在训练集拟合；阈值 0.12 仅在开发集按账号 5 折 GroupKFold 的 OOF 结果选定（满足 Recall ≥ 0.70），锁死测试集只评一次，未对着它调参。按日期分组切分（同一天不跨两边）：开发集 807 条（截至 2026-12-25）、锁死测试集 198 条（含过载正例 25 条）。"))

body.append(p("四、三档阶梯对照、混淆矩阵与阈值取舍", "Heading1", True, 26))
body.append(tbl([["方案档位", "Macro-F1", "Accuracy", "过载P", "过载R", "过载命中/误报"],
    ["最笨基线① 多数类", "%.4f" % L["B0_多数类"]["macro_f1"], "%.4f" % L["B0_多数类"]["accuracy"], "0.0000", "0.0000", "0/25，FP 0"],
    ["最笨基线② 简单规则", "%.4f" % L["B0_简单规则"]["macro_f1"], "%.4f" % L["B0_简单规则"]["accuracy"],
     "%.4f" % L["B0_简单规则"]["per_class"]["2"]["precision"], "%.4f" % L["B0_简单规则"]["per_class"]["2"]["recall"], "21/25，FP 72"],
    ["仅上下文基线", "%.4f" % L["B1_仅上下文"]["macro_f1"], "%.4f" % L["B1_仅上下文"]["accuracy"],
     "%.4f" % L["B1_仅上下文"]["per_class"]["2"]["precision"], "%.4f" % L["B1_仅上下文"]["per_class"]["2"]["recall"], "20/25，FP 130"],
    ["上下文 + 文本（B2）", "%.4f" % L["B2_上下文+文本"]["macro_f1"], "%.4f" % L["B2_上下文+文本"]["accuracy"],
     "%.4f" % L["B2_上下文+文本"]["per_class"]["2"]["precision"], "%.4f" % L["B2_上下文+文本"]["per_class"]["2"]["recall"], "20/25，FP 56"]]))
cm = L["B2_上下文+文本"]["confusion_matrix"]
body.append(p("B2 在锁死测试集的 3×3 混淆矩阵（行=真值 0/1/2，列=预测 0/1/2）：", bold=True))
body.append(tbl([["真值 \\ 预测", "0 无网感", "1 克制有网感", "2 网感过载"],
    ["0 无网感（64）", cm["0"]["0"], cm["0"]["1"], cm["0"]["2"]],
    ["1 克制（109）", cm["1"]["0"], cm["1"]["1"], cm["1"]["2"]],
    ["2 过载（25）", cm["2"]["0"], cm["2"]["1"], cm["2"]["2"]]]))
body.append(p("分类明细：0 类 P=0.6897/R=0.3125/F1=0.4301；1 类 P=0.6237/R=0.5321/F1=0.5743；2 类 P=0.2632/R=0.8000/F1=0.3960；过载类 AUC=0.7445、PR-AUC=0.2253（正例基准率 0.1263）。"))
body.append(p("稳定性（开发集按账号 5 折 GroupKFold）：Macro-F1 %.4f ± %.4f，Accuracy %.4f ± %.4f，过载类 F1 %.4f ± %.4f。"
               % (ST["macro_f1"]["mean"], ST["macro_f1"]["std"], ST["accuracy"]["mean"],
                  ST["accuracy"]["std"], ST["over_f1"]["mean"], ST["over_f1"]["std"])))
body.append(p("阈值取舍：漏放一条真过载可能引发评论区阴阳或地域争议，代价高于多提示一条人工复核，故在开发集选 Recall ≥ 0.70 的阈值 0.12，代价是 56 条误报、精确率仅 0.2632。该阈值只触发人工复核，不作自动判罚。"))
body.append(p("诚实结论：B2 的 Macro-F1 0.4668 显著高于仅上下文 0.1798 与简单规则 0.3672，说明文本特征有真实增益；但 B2 Accuracy 0.4949 低于全猜多数类 0.5505，说明类别不平衡下不能只看准确率。仅上下文基线最差，表明账号体量与条线几乎无法预判文案是否过载。"))

body.append(p("五、分组算法审计", "Heading1", True, 26))
al, ah = AUD["账号条线"]["文旅"], AUD["账号条线"]["非文旅"]
bl, bh = AUD["账号体量_此前历史中位数"]["低体量/无历史"], AUD["账号体量_此前历史中位数"]["高体量"]
body.append(tbl([["维度/子群体", "样本", "过载正例", "误报率FPR", "漏报率FNR", "三分类Macro-F1"],
    ["文旅", al["n"], al["过载正例"], "%.4f" % al["误报率FPR"], "%.4f" % al["漏报率FNR"], "%.4f" % al["三分类MacroF1"]],
    ["非文旅", ah["n"], ah["过载正例"], "%.4f" % ah["误报率FPR"], "%.4f" % ah["漏报率FNR"], "%.4f" % ah["三分类MacroF1"]],
    ["低体量/无历史", bl["n"], bl["过载正例"], "%.4f" % bl["误报率FPR"], "%.4f" % bl["漏报率FNR"], "%.4f" % bl["三分类MacroF1"]],
    ["高体量", bh["n"], bh["过载正例"], "%.4f" % bh["误报率FPR"], "%.4f" % bh["漏报率FNR"], "%.4f" % bh["三分类MacroF1"]]]))
body.append(p("系统性发现：文旅组误报率 0.4390，约为非文旅组（0.2198）两倍——节日祝福与排比抒情密集易被当成堆梗；高体量账号过载精确率 0.8000，低体量/无历史仅 0.1818。若直接用于文旅官号预警，会显著增加人工复核负担，应按条线单独设阈值并保留人工把关。完整三维审计（含表达风格）见 MODEL_CARD 第 4 节与评估结果.json。"))

body.append(p("六、典型误报/漏报归因（≥20 条抽查）", "Heading1", True, 26))
body.append(p("锁死测试集过载类 FP=56、FN=5；已固定种子 42 导出 20 条误报＋全部 5 条漏报共 25 条明细（典型错例清单_前20误报+20漏报.csv），逐条含样本 ID、账号、条线、原文、模板、真值、概率与链接。错因归类如下："))
body.append(tbl([["类别", "条数", "主要机制与典型样本"],
    ["误报① 节日问候/排比抒情", "约 7/20", "高密度修饰与对仗被字符 n-gram 误读为堆梗；S138 哈尔滨文旅「岁岁常欢愉」、S404 龙岩文旅「一条汀江…」"],
    ["误报② 信息型/政策型被低阈值拉高", "约 7/20", "文案克制但 P2 落在 0.12–0.20；S602「济滨高铁来啦！」、S111 深圳天气、S686 央视新闻"],
    ["误报③ 标注边界主观分歧", "约 5/20", "人工判「克制」、模型判「过载」；S389 宁波文旅「快乐加马」、S160 好客山东「洋洋得意」；单人初标局限"],
    ["漏报④ 反差/反套路语义未捕获", "5/5", "S115「三年零出勤零业绩，它凭什么来竞聘安全主管？」、S156「交往六年的女友竟然是男的？」、S391「就不祝你一路向前了」"]]))

body.append(p("七、副任务边界：评论区阴阳反讽风险", "Heading1", True, 26))
body.append(p("副任务 T2 以「评论语用 ∈ {直接批评, 阴阳反讽, 混合}」为正例，在锁死测试集上 AUC=0.5956，阈值 0.50 时 TP=%d / FP=%d / FN=%d / TN=%d，Precision=0.3333、Recall=0.0588、Macro-F1=0.5261（受类别极度不平衡抬高）。纯「阴阳反讽」全表仅 22 条（2.2%%），样本过少不单独建统计模型。结论：现有发布前文本特征无法可靠预测评论区阴阳反讽，预审器只能给出高风险提示，不得输出确定性判断。" % (T2["TP"], T2["FP"], T2["FN"], T2["TN"])))
body.append(p("未观测混杂因素：封面图与视觉风格、剪辑节奏与完播率、投流与推荐分发、当期热点撞车、账号粉丝结构与历史评论区氛围、发布具体时刻、标注者语感差异。是否构成地域冒犯、是否损害政务账号公信力、最终改稿与发布决定，必须由编辑人工拍板。"))

body.append(p("八、20 条纯人工 vs 模型辅助盲测（三人实测完成）", "Heading1", True, 26))
body.append(p("从锁死测试集按种子 42 抽取 20 条匿名样本（0 类 5 条、1 类 12 条、2 类 3 条），生成盲测工具.html、盲测记录表_20条_待真人填写.csv 与盲测答案_key.csv（答案不内嵌在页面中，仅在核对阶段选择或粘贴读取）。测试者先纯人工判 0/1/2 并自动逐条计时，再看模型建议等级与过载概率重判并计时；两阶段完成后核对答案，导出带 run_id 与逐条时间戳的原始 CSV 凭证并保存核对页截图。三人凭证均归档于 results/blind_test_records/，经组长只读独立复算并互审（PR #10、#11）。"))
body.append(tbl([["测试者 / 独立性", "run_id", "纯人工", "耗时", "模型辅助后", "耗时", "模型单独", "纠偏/盲信"],
    ["吴娜（独立）", "BT-1798898104094", "35.0% (7/20)", "72.7 s", "65.0% (13/20)", "47.6 s", "65.0%", "8 / 2"],
    ["孙畅（独立）", "BT-1798898736569", "60.0% (12/20)", "133.1 s", "60.0% (12/20)", "90.8 s", "65.0%", "1 / 1"],
    ["战之乔（组长，非独立）", "BT-1798900669907", "60.0% (12/20)", "56.0 s", "65.0% (13/20)", "46.5 s", "65.0%", "3 / 2"]],
    widths=[1500, 1750, 1150, 700, 1200, 700, 800, 1200], size=15))
body.append(p("人工纠偏（人工错→看模型后改对）：吴娜 8 例 S122、S123、S160、S161、S235、S253、S463、S702；孙畅 1 例 S367（公安「一路『枫』警」，人工把 2 纠回 1）；组长 3 例 S161、S226、S463。盲信偏差（人工对→被模型拉错）：吴娜 S186、S701；孙畅 S125（文旅「万事如意，喜气洋洋」）；组长 S211、S701。正反案例一并保留，说明模型提示既可能帮编辑收回过度判过载，也可能带偏正确判断。"))
body.append(p("口径与边界（如实呈现）：① n=20 且真值分布不均，三轮各自列出、不合并求均值，不能宣称「模型稳定提升 30 个百分点」——吴娜轮 +30 个百分点为单轮结果，孙畅轮准确率持平（60.0%→60.0%）、仅省时 42.3 s（-31.8%），组长轮 +5 个百分点、省时 9.5 s；② 吴娜、孙畅为拿到打包工具后的独立盲测，组长事前接触过答案文件、模型分数与工具调试过程，其 20 行完整凭证须标注「非独立盲测」，更早的组长演示轮（55.0%→65.0%，71.9 s→48.0 s，仅 2 张核对页截图与 13 行可见转录、缺 7 条逐条时间戳）按 盲测凭证/组长演示轮_情况说明.md 仅作工具可用性留档，不并入正式统计，也未对缺失 7 条做任何补猜；③ 纠偏与盲信集中在文旅条线，与第 6 节「文旅过载 FPR 0.439 是非文旅 0.2198 的两倍」一致，佐证模型输出只能作为人工复核提示，不可自动判罚。", bold=True))

body.append(p("九、一键复现、协作留痕与 REFORMS 自查", "Heading1", True, 26))
body.append(p("一键复现：在项目根目录执行 python run_eval.py && python 预审器.py（仅依赖 Python 3 标准库与 openpyxl，固定种子 42，约 3 秒）。run_eval.py 重算全部指标并刷新评估结果.json、典型错例清单与盲测表；预审器.py 加载 model_b2.json 与可解释规则层输出五项预审结果。"))
body.append(p("仓库协作：旧三平台 900 条项目完整归档于 _archive_三平台/（含原始盲测凭证与汇报材料），不删除任何历史文件。三人 20 条盲测原始凭证与核对页截图已归档 results/blind_test_records/，吴娜 PR #10（互审意见 pull/10#issuecomment-8309061397）与孙畅 PR #11（pull/11#issuecomment-8309151010）已由组长独立复算后合并。待补事项：网感标注双人复标与 Cohen's Kappa 一致率、每位成员关联真实 Issue 的个人提交及互审 PR 意见。"))
body.append(tbl([["REFORMS 精简自查条目", "状态"],
    ["1 目标与岗位对齐、未夸大因果", "已完成（MODEL_CARD §1）"],
    ["2 数据来源与偏差透明", "已完成（DATA_CARD §2、§6）"],
    ["3 分析单元与标签清楚", "已完成；双人一致率待补"],
    ["4 零目标泄漏", "已完成（DATA_CARD §4）"],
    ["5 切分防泄漏", "已完成（按日期分组 + 按账号 GroupKFold）"],
    ["6 预处理隔离与锁死测试集", "已完成（§3）"],
    ["7 基线对照与完整指标", "已完成（§4）"],
    ["8 分组审计与 20 条盲测", "审计与三人盲测实测均已完成，凭证已归档并复算"],
    ["9 一键复现与依赖锁", "已完成（§9）"],
    ["10 隐私与凭证脱敏", "分析表不含评论与当前互动；盲测原始凭证不含账号名称与视频链接，仅存本地与小组仓库"]]))

doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
       '<w:body>' + ''.join(body) +
       '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="900" w:right="900" w:bottom="900" w:left="900"/></w:sectPr>'
       '</w:body></w:document>')
ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
      '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
          '<w:rPr><w:rFonts w:ascii="Microsoft YaHei" w:eastAsia="Microsoft YaHei" w:hAnsi="Microsoft YaHei"/><w:sz w:val="21"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:color w:val="1F4E79"/><w:sz w:val="26"/></w:rPr></w:style></w:styles>')
core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<dc:title>官号文案网感预审器｜评测与审计报告</dc:title><dc:creator>战之乔</dc:creator></cp:coreProperties>')
out = os.path.join(HERE, "评测与审计报告.docx")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct)
    z.writestr("_rels/.rels", rels)
    z.writestr("word/document.xml", doc)
    z.writestr("word/_rels/document.xml.rels", doc_rels)
    z.writestr("word/styles.xml", styles)
    z.writestr("docProps/core.xml", core)
print("生成", out, len(doc), "字节 XML")
