# 大数据期末作业｜选题潜力初筛分类器

三人小组：`qiao0922qiao`（组长）、`The-W-8`、`Tiam0219`
对标岗位：内容选题策划岗；分析单元：1 篇 B站历史公开作品。

## 一键复现（核心指标）

在项目根目录执行，无需安装第三方依赖（仅 Python 3 标准库，固定随机种子 42）：

```bash
python run_eval.py
```

脚本会重算三档阶梯对照、混淆矩阵、Precision/Recall/Macro-F1、开发集 5 折稳定性、分组审计，并刷新 `results/` 下的全部结果表。

辅助核验（原始 Excel 与标准 CSV 全量比对 + 生成脱敏分析表）：

```bash
python verify_data.py
```

## 目录结构

| 路径 | 说明 |
| --- | --- |
| `run_eval.py` | 一键复现评估脚本（零第三方依赖） |
| `verify_data.py` | 数据核验与脱敏表生成 |
| `DATA_CARD.md` | 数据集说明卡（含防目标泄漏字段表） |
| `MODEL_CARD.md` | 模型说明卡（含三档对照、分组审计、盲测） |
| `REFORMS精简自查清单.md` | 提交前 10 项自查 |
| `data/README.md` | 三份原始数据集的成员归属说明 |
| `data/Tiam0219/title_dataset_300.csv` | 主数据：B站作品 300 条（标准 UTF-8 CSV） |
| `data/Tiam0219/title_dataset_300_raw.xlsx` | Tiam0219 原始 Excel 表（溯源用，实为改后缀的 xlsx） |
| `data/The-W-8/网易_标题党_300条.csv` | The-W-8 的网易标题党数据集 |
| `data/qiao0922qiao/标题党案例库_300条.csv` | 组长的多平台标题党案例库 |
| `results/evaluation_summary.md` | 评测结果摘要 |
| `results/metrics.json` | 结构化指标 |
| `results/error_cases.csv` | 误判错例清单（错因待人工归类） |
| `results/blind_test_20.csv` | 20 条匿名盲测样本（不含标签与模型分数） |
| `results/blind_test_record_template.csv` | 纯人工 vs 模型辅助打分记录模板（须手填并附时间戳） |
| `results/blind_test_answer_key.csv` | 盲测标准答案，仅最终核对使用 |
| `results/analysis_table_desensitized.csv` | 脱敏分析表（UID/昵称哈希化） |

## 核心边界提醒

- `X` 仅含发布前可得信息：标题、标题长度、时长、发布时段、星期、分区。
- 发布后结果（`view`、点赞/评论/转发/收藏、`follower`、`age_days`）与事后标题标注全部禁入 `X`。
- 标签 `y = 1[view / 同榜单中位数 >= 1.5]`，观察窗 ≥30 天。
- 按时间切分：开发集 210 条，锁死测试集 90 条（正例 20 / 负例 70）。

## 协作留痕与待办

- 每人须有至少 1 个关联真实 Issue 的个人提交或 PR（对应数据、建模、审计或盲测工作），2–3 人组互审对方 PR 并各提至少 1 条实质意见。
- 12 月 31 日课堂汇报后，于 2027 年 1 月 1 日 18:00 前通过修订 PR 合入终版。
- 未完成项见 `REFORMS精简自查清单.md`：20 条盲测实测与原始凭证、≥20 条错因归类、3 人组同口径样本由 300 条补至 900 条。
