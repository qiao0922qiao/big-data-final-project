# 大数据期末作业｜跨平台文案爆款潜力分类器

三人小组：战之乔 `qiao0922qiao`（组长）、吴娜 `The-W-8`、孙畅 `Tiam0219`
一句话选题：**把一条真实文案放进去，判断它在本平台能不能爆、有没有流量。**
对标岗位：新媒体内容运营（东风汽车集团·神龙汽车 MJ018974，智联招聘 2026-12-21；来源与岗位原文见 DATA_CARD.md）；分析单元：1 条公开真实文案/标题。

## 一键复现（核心指标）

在项目根目录执行，无需安装第三方依赖（仅 Python 3 标准库，固定随机种子 42）：

```bash
python build_dataset.py && python run_eval.py && python categorize_errors.py
```

`build_dataset.py` 将三份原始文案统一为 `data/merged_clean.csv`；
`run_eval.py` 重算三档阶梯对照、混淆矩阵、Precision/Recall/Macro-F1、分组审计与错例/盲测表，并刷新 `results/`；
`categorize_errors.py` 写回 45 条错例逐条归因并生成 `results/error_audit_45.md`。

## 三份真实文案与成员归属

| 成员 | 原始文件 | 平台 | 条数 | 热度反馈指标 |
| --- | --- | --- | :---: | --- |
| 吴娜 `The-W-8` | `data/The-W-8/网易_标题党_300条.csv` | 网易新闻 | 300 | 评论总数（频道内相对） |
| 战之乔 `qiao0922qiao`（组长） | `data/qiao0922qiao/标题党案例库_300条.csv` | 微博热搜 | 300 | 社会反响中的热度数值 |
| 孙畅 `Tiam0219` | `data/Tiam0219/title_dataset_300.csv` | B站 | 300 | 播放量（榜单内相对） |

标签：`y = 1[平台内相对热度倍率 >= 1.5 且发布满 24 小时]`。`X` 仅含发布前可得字段，互动指标禁入。
> 建模实际读取满窗版 `data/The-W-8/网易_标题党_300条_recap.csv` 与 `data/qiao0922qiao/标题党案例库_300条_recap.csv`（原采集表原样保留），补采来源见 `results/recapture_log.md`。

## 目录结构

| 路径 | 说明 |
| --- | --- |
| `12月31日课堂汇报.pptx` | 12 月 31 日课堂汇报演示文稿（12 页） |
| `build_dataset.py` | 三份满窗数据统一、打标与观察窗过滤 |
| `recapture_fast.py` / `recapture_final.py` | 满窗补采脚本：网易统一重采真实评论总数、微博补采归档真实话题，可复现 |
| `run_eval.py` | 留一平台测试 + 时间切分对照的一键复现评估 |
| `categorize_errors.py` | 45 条错例逐条人工归因（可复现） |
| `data/merged_clean.csv` | 统一分析表（900 条全部满 24h 观察窗，已脱敏） |
| `DATA_CARD.md` | 数据集说明卡（含逐列获取时间点、偏差说明） |
| `MODEL_CARD.md` | 模型说明卡（含三档对照、分组审计、盲测、边界清单） |
| `REFORMS精简自查清单.md` | 提交前 10 项自查 |
| `results/evaluation_summary.md` | 评测结果摘要 |
| `results/metrics.json` | 结构化指标 |
| `results/dataset_stat.json` | 各平台样本与标签统计 |
| `results/error_cases.csv` | 全部 581 条误判错例（其中 45 条已逐条归因） |
| `results/error_audit_45.md` | 45 条错因分类统计、典型错例与边界清单 |
| `results/recapture_log.md` | 满窗补采记录（网易重采口径、微博归档替换与来源说明） |
| `results/blind_test_tool.html` | 20 条盲测离线工具（自动计时、生成时间戳凭证；不内嵌真值，核对阶段须选择答案文件） |
| `results/blind_test_guide.md` | 盲测操作指南与凭证要求 |
| `results/blind_test_20.csv` | 20 条匿名盲测样本（不含标签与模型分数） |
| `results/blind_test_record_template.csv` | 纯人工 vs 模型辅助打分记录模板（工具导出凭证亦可） |
| `results/blind_test_answer_key.csv` | 盲测标准答案，仅第 2 阶段完成后核对使用 |
| `results/blind_test_summary.md` / `.csv` | 已完成一轮盲测的实测结果汇总与回填摘要 |
| `results/blind_test_records/` | 各成员本人盲测原始凭证（导出的 CSV 与核对页截图） |
| `results/supplement_plan.md` | 首轮补采方案（留档，供口径溯源） |
| `results/supplement_template.csv` | 补采填报空白模板（字段与统一分析表一致） |

## 核心发现（诚实汇报）

- 留一平台测试中，三档 Macro-F1 分别为：多数类 0.3976、仅上下文 0.3639、上下文+文本 0.3347。**复杂方案没有赢过最笨基线**；文本档虽把 Recall 提到 0.7745，但误报增至 512 条，Macro-F1 反而低于仅上下文基线，差异落在 3 折波动内。
- 分组审计显示三平台均有明显误报：B站误报率 0.80、网易 0.78、微博全判高潜力（TN=0，源于热搜样本强选择偏差）；满窗补采后网易漏报率从 0.87 降至 0.32，说明此前大面积漏报很大一部分来自观察窗不足导致的标签低估。
- 结论：仅凭文案文本难以跨平台预测流量，账号体量、封面、投流与平台推荐机制是关键未观测变量；模型只能作低置信度复核提示，必须保留编辑人工拍板。

## 待办与协作留痕

- [x] ≥20 条错因归类：已完成 45 条逐条归因，见 `results/error_audit_45.md` 与 `MODEL_CARD.md` 第 6 节。
- [x] 满窗补采：900 条全部满足 ≥24 小时观察窗（每人 300 条），补采口径与来源见 `results/recapture_log.md` 与 `DATA_CARD.md` 第 2、6 节。
- [x] 真人完成 20 条纯人工 vs 模型辅助盲测：三人各完成 1 轮（同一套 20 条、同一模型）——战之乔 45.0%→45.0%（50.1s→37.4s）、吴娜 20.0%→45.0%（54.9s→24.3s）、孙畅 60.0%→50.0%（10.0s→10.0s，快速复测、耗时不参与对比）；凭证在 `results/blind_test_records/`，三轮结果已回填 `MODEL_CARD.md` 第 5 节与汇报 PPT 第 7 页。
- [x] 每位成员均有 1 个关联真实 Issue 的个人 PR，并交叉互审：Issue #4/#6/#8 → PR #5/#7/#9 已全部合并，互审评论见 PR #5（孙畅、吴娜）、PR #9（战之乔）、PR #7（战之乔）；12/31 汇报后如老师有新意见，2027-01-01 18:00 前另开修订 PR 合入终版。
