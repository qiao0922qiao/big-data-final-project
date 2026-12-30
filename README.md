# 大数据期末作业

三人小组协作仓库。老师通过本仓库的提交记录、Pull Request 和 Issue 查看每位成员的实际贡献。

## 小组成员与分工

| 成员 | GitHub 用户名 | 负责模块 | 主要交付 |
| --- | --- | --- | --- |
| 成员 1（组长） | qiao0922qiao | 标题党案例库 | `data/qiao0922qiao/标题党案例库_300条.csv` |
| 成员 2 | The-W-8 | 网易标题党数据分析 | `data/The-W-8/网易_标题党_300条.csv` |
| 成员 3 | Tiam0219 | B站标题数据集 | `data/Tiam0219/title_dataset_300.csv` |

> 三份数据集的详细字段与归属见 [data/README.md](data/README.md)

## 协作流程（每人按这个来，贡献才能记到自己名下）

1. 接受协作者邀请后，把仓库克隆到本地：`gh repo clone qiao0922qiao/big-data-final-project`
2. 设置自己的 Git 身份（邮箱必须是 GitHub 绑定邮箱，否则提交不会计入本人贡献）：

```bash
git config user.name "自己的GitHub用户名"
git config user.email "自己的GitHub邮箱"
```

3. 从 main 分支开自己的分支：`git checkout -b feat-姓名`
4. 完成自己的部分后提交：`git add .` 然后 `git commit -m "feat: 完成了什么"`
5. 推送并发起 Pull Request：`git push -u origin feat-姓名`，然后 `gh pr create`（或在网页点 Compare & pull request）
6. 在 Issues 里领任务、记录进度，方便老师看到分工过程

## 提交信息前缀

- `feat:` 新增功能
- `fix:` 修复问题
- `docs:` 报告与文档
- `data:` 数据集或数据处理
- `test:` 测试与验证

## 老师查看贡献的入口

- `Insights → Contributors`：每位成员的提交次数、增删行数
- `Insights → Pulse / Network`：提交时间线、谁改了哪些文件
- `Pull requests`：每人负责的模块与合并评审记录
- `Issues`：任务分配与讨论记录

## 常用命令速查

```bash
git status                       # 查看改动
git add .                        # 暂存全部改动
git commit -m "feat: 说明"       # 提交
git push -u origin feat-姓名     # 推送到自己的分支
gh pr create                     # 发起 Pull Request
gh issue create                  # 新建任务 Issue
```
