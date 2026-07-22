# 中文长篇小说自动创作 Skill

这是一个 Codex 原生 Skill：用户只提供题材方向，在少量关键节点选择，其余选题、蓝图、首卷规划、章节闭环、状态维护和阶段报告由 Codex 完成。

## 安装内容与开发资料

真正安装的内容只有 [技能/chinese-long-novel-autowriter](技能/chinese-long-novel-autowriter)：一个主 `SKILL.md`、5 份运行参考、3 个输出模板和 `agents/openai.yaml`。

将该目录复制到 Codex 的个人 Skill 目录即可安装：

```bash
cp -R 技能/chinese-long-novel-autowriter ~/.codex/skills/
```

仓库根目录的 `文档/`、`提示词/`、`规则/`、`模板/`、`tests/` 与示例项目属于开发资料或验证材料，不应整体复制到安装后的 Skill 目录。旧九份 Prompt 保留用于追溯和维护，不是运行时依赖。

## 实际使用

在 Codex 中直接表达意图即可：

```text
我想写一本男频都市异能小说。主角是普通上班族，不要后宫，不要无脑打脸。
```

未指定平台时，Skill 会先给出最多三个发布平台候选和推荐；随后按决策包选择平台、选题、确认蓝图重大方向并确认进入创作。以后可说：

```text
继续创作。
检查最近 5 章。
重写第 12 章，保留主角与姐姐的关系方向。
```

## 可选项目管理脚本

脚本不生成选题、蓝图、正文、审核报告或阶段报告；这些由 Codex 真实完成。它只创建和检查项目结构：

```bash
python3 scripts/novel_skill.py init --project ./我的小说 --theme "男频都市异能"
python3 scripts/novel_skill.py validate-project --project ./我的小说
python3 scripts/novel_skill.py status --project ./我的小说
python3 scripts/novel_skill.py check-final --project ./我的小说 --chapter 1
python3 scripts/novel_skill.py count-chars --project ./我的小说 --chapter 1
python3 scripts/novel_skill.py validate-length --project ./我的小说 --chapter 1
python3 scripts/novel_skill.py chapter-stats --project ./我的小说
python3 scripts/novel_skill.py pause --project ./我的小说 --reason "需要改变主角核心能力原理"
python3 scripts/novel_skill.py resume --project ./我的小说 --choice "采用推荐方案"
```

## 开发验证

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests -v
python3 /Users/lht/.codex/skills/.system/skill-creator/scripts/quick_validate.py 技能/chinese-long-novel-autowriter
```
