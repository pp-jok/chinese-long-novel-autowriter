#!/usr/bin/env python3
"""Local project-management helpers for the Chinese long-novel autowriter skill.

This script never writes creative deliverables. Codex writes the blueprint,
plans, chapters, reviews, reports, and state facts; the script only creates and
checks their filesystem protocol.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path


STATE_FILE = "工作流状态.yml"
REQUIRED_PATHS = (
    "项目信息.md",
    "小说蓝图.md",
    "当前卷规划.md",
    "滚动规划.md",
    STATE_FILE,
    "章节/草稿",
    "章节/审核",
    "章节/修改",
    "章节/正式",
    "状态/人物状态.md",
    "状态/剧情状态.md",
    "状态/伏笔状态.md",
    "阶段报告",
    "重大变更",
)


class WorkflowError(RuntimeError):
    """Raised when a project cannot safely continue."""


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def project_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


def write_text(path: Path, content: str, *, force: bool = False) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        return False
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
    return True


def append_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(content.rstrip() + "\n")


def read_state(project: Path) -> dict[str, str]:
    path = project / STATE_FILE
    if not path.exists():
        raise WorkflowError(f"缺少工作流状态文件：{path}")
    state: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        state[key.strip()] = value.strip().strip('"')
    return state


def write_state(project: Path, state: dict[str, str]) -> None:
    state = {**state, "updated_at": now_text()}
    keys = (
        "project_name", "theme", "stage", "current_chapter", "current_batch",
        "blueprint_confirmed", "volume_confirmed", "decision_file", "updated_at",
    )
    lines = [f'{key}: "{state[key]}"' for key in keys if key in state]
    lines.extend(f'{key}: "{state[key]}"' for key in sorted(set(state) - set(keys)))
    write_text(project / STATE_FILE, "\n".join(lines), force=True)


def missing_required(project: Path) -> list[str]:
    return [item for item in REQUIRED_PATHS if not (project / item).exists()]


def duplicate_foreshadowing_ids(project: Path) -> list[str]:
    path = project / "状态/伏笔状态.md"
    if not path.exists():
        return []
    seen: set[str] = set()
    duplicates: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        columns = [column.strip() for column in line.strip().split("|")]
        if len(columns) < 3 or not columns[1].startswith("F"):
            continue
        identifier = columns[1]
        if identifier in seen:
            duplicates.add(identifier)
        seen.add(identifier)
    return sorted(duplicates)


def formal_chapter_path(project: Path, chapter: int) -> Path:
    return project / f"章节/正式/第{chapter:03d}章.md"


def chapter_body_text(formal: Path) -> str:
    """Return visible chapter prose, excluding Markdown headings and internal appendix."""
    lines: list[str] = []
    in_appendix = False
    for raw_line in formal.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## ") and any(marker in line for marker in ("非正文附录", "内部附录")):
            in_appendix = True
            continue
        if in_appendix or line.startswith("#"):
            continue
        lines.append(line)
    return "".join(lines)


def chapter_character_count(formal: Path) -> int:
    """Count non-whitespace visible characters in a formal chapter's prose."""
    return len("".join(ch for ch in chapter_body_text(formal) if not ch.isspace()))


def length_policy(project: Path) -> tuple[int | None, str | None]:
    blueprint = project / "小说蓝图.md"
    if not blueprint.exists():
        return None, None
    text = blueprint.read_text(encoding="utf-8")
    minimum = re.search(r"^\s*-\s*单章最低字符数：\s*(\d+)", text, re.MULTILINE)
    target = re.search(r"^\s*-\s*单章目标字符数：\s*([^\n]+)", text, re.MULTILINE)
    return (int(minimum.group(1)) if minimum else None, target.group(1).strip() if target else None)


def approved_short_chapter_reason(project: Path, chapter: int) -> str | None:
    blueprint = project / "小说蓝图.md"
    if not blueprint.exists():
        return None
    match = re.search(r"^## 批准短章\s*$([\s\S]*?)(?=^## |\Z)", blueprint.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        return None
    number = f"第{chapter:03d}章"
    for line in match.group(1).splitlines():
        item = re.match(rf"\s*-\s*{re.escape(number)}\s*：\s*(.+)", line)
        if item:
            return item.group(1).strip()
    return None


def chapter_length_status(project: Path, chapter: int) -> tuple[int, int | None, str | None, str | None]:
    formal = formal_chapter_path(project, chapter)
    if not formal.exists() or not formal.read_text(encoding="utf-8").strip():
        raise WorkflowError(f"正式稿不存在或为空，无法统计正文：{formal}")
    count = chapter_character_count(formal)
    minimum, target = length_policy(project)
    reason = approved_short_chapter_reason(project, chapter)
    return count, minimum, target, reason


def init_project(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    project.mkdir(parents=True, exist_ok=True)
    for directory in ("章节/草稿", "章节/审核", "章节/修改", "章节/正式", "状态", "阶段报告", "重大变更"):
        (project / directory).mkdir(parents=True, exist_ok=True)

    files = {
        "项目信息.md": f"# 项目信息\n\n- 项目名称：{project.name}\n- 题材方向：{args.theme}\n- 创建时间：{now_text()}\n- 当前阶段：启动设计\n",
        "小说蓝图.md": "# 小说蓝图\n\n尚未生成。\n",
        "当前卷规划.md": "# 当前卷规划\n\n尚未生成。\n",
        "滚动规划.md": "# 滚动规划\n\n尚未生成。\n",
        "状态/人物状态.md": "# 人物状态\n\n仅记录正式稿中已发生的事实。\n",
        "状态/剧情状态.md": "# 剧情状态\n\n仅记录正式稿中已发生的事实。\n",
        "状态/伏笔状态.md": "# 伏笔状态\n\n| 编号 | 内容 | 当前状态 | 相关人物 | 计划用途 | 来源章节 |\n|---|---|---|---|---|---|\n",
    }
    for relative, content in files.items():
        write_text(project / relative, content, force=args.force)
    if args.force or not (project / STATE_FILE).exists():
        write_state(project, {
            "project_name": project.name,
            "theme": args.theme,
            "stage": "initialized",
            "current_chapter": "0",
            "current_batch": "0",
            "blueprint_confirmed": "false",
            "volume_confirmed": "false",
        })
    print(f"已初始化小说项目：{project}")
    return 0


def validate_project(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    missing = missing_required(project)
    if missing:
        raise WorkflowError("项目缺少必要路径：\n" + "\n".join(f"- {item}" for item in missing))
    duplicates = duplicate_foreshadowing_ids(project)
    if duplicates:
        raise WorkflowError("伏笔编号重复，请更新原条目而不是追加同编号：" + "、".join(duplicates))
    state = read_state(project)
    print(f"项目文件校验通过。当前阶段：{state.get('stage', '未知')}。")
    return 0


def show_status(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    missing = missing_required(project)
    if missing:
        raise WorkflowError("项目尚未完整初始化：\n" + "\n".join(f"- {item}" for item in missing))
    state = read_state(project)
    print("\n".join([
        f"项目：{state.get('project_name', project.name)}",
        f"题材：{state.get('theme', '未记录')}",
        f"阶段：{state.get('stage', '未知')}",
        f"正式章节：{state.get('current_chapter', '0')}",
        f"当前批次：{state.get('current_batch', '0')}",
    ]))
    return 0


def check_final(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    chapter = int(args.chapter)
    formal = formal_chapter_path(project, chapter)
    if not formal.exists():
        raise WorkflowError(f"正式稿不存在，不能提交或更新状态：{formal}")
    if not formal.read_text(encoding="utf-8").strip():
        raise WorkflowError(f"正式稿为空，不能提交或更新状态：{formal}")
    count, minimum, _, reason = chapter_length_status(project, chapter)
    if minimum is not None and count < minimum and reason is None:
        raise WorkflowError(
            f"正文字符数 {count} 低于最低线 {minimum}，且未在小说蓝图的“批准短章”中登记：{formal}"
        )
    print(f"正式稿可用：{formal}")
    return 0


def count_chars(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    chapter = int(args.chapter)
    count, _, _, _ = chapter_length_status(project, chapter)
    print(f"第{chapter:03d}章正文字符数：{count}")
    return 0


def validate_length(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    chapter = int(args.chapter)
    count, minimum, target, reason = chapter_length_status(project, chapter)
    if minimum is None:
        raise WorkflowError("小说蓝图未设置“单章最低字符数”，无法执行篇幅门禁。")
    if count < minimum and reason is None:
        raise WorkflowError(f"第{chapter:03d}章正文字符数 {count} 低于最低线 {minimum}。")
    if count < minimum:
        print(f"第{chapter:03d}章正文字符数：{count}；低于最低线 {minimum}，批准短章通过：{reason}")
        return 0
    print(f"第{chapter:03d}章正文字符数：{count}；达到最低线 {minimum}；目标：{target or '未设置'}。")
    return 0


def chapter_stats(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    formals = sorted((project / "章节/正式").glob("第*章.md"))
    if not formals:
        raise WorkflowError("没有可统计的正式稿。")
    minimum, target = length_policy(project)
    counts: list[int] = []
    for formal in formals:
        chapter_match = re.search(r"第(\d+)章", formal.name)
        if not chapter_match:
            continue
        chapter = int(chapter_match.group(1))
        count = chapter_character_count(formal)
        counts.append(count)
        status = "达标" if minimum is None or count >= minimum or approved_short_chapter_reason(project, chapter) else "低于最低线"
        print(f"第{chapter:03d}章\t{count}\t{status}")
    print(f"总正文字符数：{sum(counts)}")
    print(f"平均正文字符数：{sum(counts) // len(counts)}")
    print(f"单章最低字符数：{minimum if minimum is not None else '未设置'}")
    print(f"单章目标字符数：{target or '未设置'}")
    return 0


def record_pause(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = read_state(project)
    decision = project / "重大变更" / f"待决-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    write_text(decision, f"# 待生成决策包\n\n触发原因：{args.reason}\n\n请由 Codex 按 Skill 模板补全问题、影响、方案与推荐。\n")
    state.update({"stage": "paused_for_decision", "decision_file": str(decision)})
    write_state(project, state)
    print(f"已记录暂停：{decision}")
    return 0


def resume(args: argparse.Namespace) -> int:
    project = project_path(args.project)
    state = read_state(project)
    if state.get("stage") != "paused_for_decision":
        raise WorkflowError("项目未处于等待决策状态，不能恢复。")
    append_text(project / "重大变更/变更记录.md", f"- {now_text()}：用户选择 {args.choice}；由 Codex 更新相关蓝图或规划后恢复。")
    state.update({"stage": args.stage, "decision_file": ""})
    write_state(project, state)
    print(f"已记录选择并恢复到：{args.stage}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="中文长篇小说自动创作 Skill 的项目管理脚本")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="创建空白小说项目")
    init.add_argument("--project", required=True)
    init.add_argument("--theme", required=True)
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=init_project)

    validate = sub.add_parser("validate-project", help="检查项目必需路径")
    validate.add_argument("--project", required=True)
    validate.set_defaults(func=validate_project)

    status = sub.add_parser("status", help="显示项目进度")
    status.add_argument("--project", required=True)
    status.set_defaults(func=show_status)

    final = sub.add_parser("check-final", help="确认正式稿存在且非空")
    final.add_argument("--project", required=True)
    final.add_argument("--chapter", required=True)
    final.set_defaults(func=check_final)

    count = sub.add_parser("count-chars", help="统计正式稿正文字符数（不含标题和内部附录）")
    count.add_argument("--project", required=True)
    count.add_argument("--chapter", required=True)
    count.set_defaults(func=count_chars)

    length = sub.add_parser("validate-length", help="按小说蓝图检查单章最低字符数")
    length.add_argument("--project", required=True)
    length.add_argument("--chapter", required=True)
    length.set_defaults(func=validate_length)

    stats = sub.add_parser("chapter-stats", help="统计全部正式稿的正文字符数")
    stats.add_argument("--project", required=True)
    stats.set_defaults(func=chapter_stats)

    pause = sub.add_parser("pause", help="记录冻结项风险并暂停")
    pause.add_argument("--project", required=True)
    pause.add_argument("--reason", required=True)
    pause.set_defaults(func=record_pause)

    resume_cmd = sub.add_parser("resume", help="记录决策并恢复")
    resume_cmd.add_argument("--project", required=True)
    resume_cmd.add_argument("--choice", required=True)
    resume_cmd.add_argument("--stage", default="volume_confirmed")
    resume_cmd.set_defaults(func=resume)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except WorkflowError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
