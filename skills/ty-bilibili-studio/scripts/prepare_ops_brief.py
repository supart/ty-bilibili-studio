#!/usr/bin/env python3
"""Build a project-aware Bilibili operations brief.

The brief is the handoff between the generic video Skill and the Toy adapter.
It combines project evidence, the fixed Toy archive, and timestamped live
source records supplied by the assistant or a later collection step.  This
script never submits a Toy or a video.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any


SCHEMA_VERSION = "1.0.0"
PROFILE_NAMES = ("project_profile.json", "运营项目配置.json")
PROJECT_CONTEXT_NAMES = ("PROJECT_CONTEXT.md", "AGENTS.md")
TOY_FILE_NAMES = {
    "toy.yaml",
    "toy.yml",
    "toy.json",
    "toy.d.ts",
    "toy-ops.mjs",
    "toy-ops.js",
}
TOY_NAME_PARTS = ("toy", "小游戏", "小程序", "bilibilitoy")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def resolve_profile(project: Path, explicit: Path | None) -> tuple[dict[str, Any], Path | None]:
    candidates = [explicit] if explicit else [project / name for name in PROFILE_NAMES]
    for candidate in candidates:
        if candidate and candidate.is_file():
            value = load_json(candidate)
            if not isinstance(value, dict):
                raise ValueError(f"项目配置必须是 JSON 对象：{candidate}")
            return value, candidate
    return {}, None


def _contains_toy_name(value: str) -> bool:
    folded = value.casefold()
    return any(part in folded for part in TOY_NAME_PARTS)


def detect_mode(project: Path, profile: dict[str, Any], goal: str) -> dict[str, Any]:
    requested = str(profile.get("mode", "auto")).casefold()
    if requested in {"toy", "general"}:
        return {
            "mode": requested,
            "confidence": 1.0,
            "needs_user_choice": False,
            "reasons": ["项目配置显式指定模式"],
        }
    if requested not in {"", "auto"}:
        raise ValueError("project_profile.json 的 mode 必须是 auto、toy 或 general")

    strong_reasons: list[str] = []
    weak_reasons: list[str] = []
    score = 0
    for path in project.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        name = path.name.casefold()
        if name in TOY_FILE_NAMES:
            score += 4
            strong_reasons.append(f"发现 Toy 标志文件：{path.name}")
        elif _contains_toy_name(name):
            score += 1
            weak_reasons.append(f"文件名含 Toy 线索：{path.name}")

    if _contains_toy_name(project.name):
        score += 2
        strong_reasons.append(f"项目目录名含 Toy 线索：{project.name}")
    if _contains_toy_name(goal):
        score += 3
        strong_reasons.append("用户目标中出现 Toy 线索")

    reasons = (strong_reasons + weak_reasons)[:12]

    context_count = sum((project / name).is_file() for name in PROJECT_CONTEXT_NAMES)
    if score >= 4:
        return {
            "mode": "toy",
            "confidence": min(0.99, 0.75 + score * 0.04),
            "needs_user_choice": False,
            "reasons": reasons[:12],
        }
    if context_count or any(project.iterdir()):
        return {
            "mode": "general",
            "confidence": 0.86 if score == 0 else 0.68,
            "needs_user_choice": score in (2, 3),
            "reasons": reasons[:12] or ["未发现 Toy 专属项目证据，按通用 B 站视频处理"],
        }
    return {
        "mode": "general",
        "confidence": 0.45,
        "needs_user_choice": True,
        "reasons": ["项目目录为空或缺少可判断的项目资料"],
    }


def project_sources(project: Path) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    for name in PROJECT_CONTEXT_NAMES:
        path = project / name
        if path.is_file():
            sources.append(
                {
                    "kind": "project",
                    "path": str(path),
                    "title": name,
                    "status": "readable",
                }
            )
    return sources


def load_toy_archive(path: Path | None) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    warnings: list[str] = []
    if not path:
        return {}, [], ["未提供 Toy 知识库路径"]
    root = path.expanduser().resolve()
    rule_path = root / "knowledge" / "白皮书结构化规则.json"
    method_path = root / "knowledge" / "白皮书运营方法.md"
    if not rule_path.is_file():
        return {}, [], [f"Toy 知识库缺少结构化规则：{rule_path}"]
    value = load_json(rule_path)
    if not isinstance(value, dict):
        raise ValueError(f"Toy 结构化规则必须是 JSON 对象：{rule_path}")
    sources = [
        {
            "kind": "fixed",
            "path": str(rule_path),
            "title": value.get("source", {}).get("title", rule_path.name),
            "accessed": value.get("source", {}).get("accessed"),
            "status": "archived_reference",
        }
    ]
    if method_path.is_file():
        sources.append(
            {
                "kind": "fixed",
                "path": str(method_path),
                "title": "白皮书运营方法",
                "accessed": value.get("source", {}).get("accessed"),
                "status": "archived_reference",
            }
        )
    return value, sources, warnings


def load_live_sources(paths: list[Path]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for path in paths:
        value = load_json(path)
        entries = value if isinstance(value, list) else [value]
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"实时来源必须是 JSON 对象：{path}")
            result.append(
                {
                    "kind": "live",
                    "title": str(entry.get("title") or path.stem),
                    "url": str(entry.get("url") or ""),
                    "checked_at": entry.get("checked_at") or entry.get("accessed"),
                    "status": str(entry.get("status") or "unverified"),
                    "summary": str(entry.get("summary") or ""),
                    "claims": entry.get("claims") if isinstance(entry.get("claims"), list) else [],
                    "path": str(path),
                }
            )
    return result


def toy_strategy(rules: dict[str, Any]) -> dict[str, Any]:
    publish = rules.get("publish", {})
    distribution = rules.get("distribution", {})
    return {
        "primary_goal": "增加有效试玩和复玩",
        "secondary_goals": ["视频播放", "账号涨粉"],
        "hook": "先展示可核验的最终结果，再证明玩法过程",
        "formats": [
            {
                "name": "横屏主视频",
                "duration_hint": "白皮书历史建议：至少 60 秒",
                "purpose": "完整展示玩法、结果和试玩入口",
            },
            {
                "name": "竖屏爽点切片",
                "duration_hint": "白皮书历史建议：15–30 秒",
                "purpose": "快速展示一个结果并拉新",
            },
            {
                "name": "图文补充",
                "duration_hint": "按真实素材安排",
                "purpose": "用截图或结果海报补充入口",
            },
        ],
        "required_actions": [
            "Toy 公开性按当前发布页核对",
            "简介、置顶评论和视频绑定使用同一条完整 Toy 地址",
            "结果海报或可分享文字必须来自实际运行版本",
        ],
        "toy_constraints": {
            "visibility_hint": publish.get("visibility"),
            "url_suffix": publish.get("toyUrlMustEndWith"),
            "video_binding_path": distribution.get("videoBindingPath"),
            "after_binding": distribution.get("afterBinding"),
        },
        "historical_hypotheses": {
            "relative_pv": distribution.get("relativeToyPv", []),
            "warning": "白皮书页面自报数据只用于选题实验，不作为效果保证",
        },
    }


def general_strategy(goal: str) -> dict[str, Any]:
    primary = goal.strip() or "提高视频观看完成度和账号增长"
    return {
        "primary_goal": primary,
        "secondary_goals": ["清晰传达项目价值", "提高有效互动"],
        "hook": "先展示观众能看见的结果，再解释过程和依据",
        "formats": [
            {
                "name": "主视频",
                "duration_hint": "按证据和内容密度决定",
                "purpose": "完成一次清晰叙事",
            },
            {
                "name": "短切片",
                "duration_hint": "按最强单一结果决定",
                "purpose": "测试开场和主题吸引力",
            },
        ],
        "required_actions": [
            "标题、封面和开场指向同一个核心命题",
            "每个技术结论对应真实画面、记录或可复核数据",
            "投稿详情页只填写最终成片实际包含的内容",
        ],
    }


def build_brief(
    project: Path,
    profile: dict[str, Any],
    profile_path: Path | None,
    goal: str,
    toy_kb: Path | None,
    live_paths: list[Path],
) -> dict[str, Any]:
    detection = detect_mode(project, profile, goal)
    mode = detection["mode"]
    rules, fixed, warnings = load_toy_archive(toy_kb if mode == "toy" else None)
    live = load_live_sources(live_paths)
    if mode == "toy" and not live:
        warnings.append("本次未提供实时来源；选题、活动和投稿前仍需在线核查")
    strategy = toy_strategy(rules) if mode == "toy" else general_strategy(goal)
    submission = {
        "mode": "toy" if mode == "toy" else "normal",
        "required_fields": [
            "title",
            "description",
            "type",
            "categories",
            "tags",
            "ai_note",
            "covers",
        ],
        "manual_gate": "作者最终点击投稿",
        "draft_policy": "可在作者授权后填写并保存草稿",
    }
    if mode == "toy":
        submission["toy_fields"] = [
            "完整 Toy 蓝链",
            "视频绑定待办",
            "推流申请待办",
            "Toy 发布状态",
        ]
    brief = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "project_root": str(project),
        "profile": {
            "path": str(profile_path) if profile_path else None,
            "requested_mode": profile.get("mode", "auto"),
        },
        "mode": mode,
        "mode_detection": detection,
        "goal": goal.strip() or strategy["primary_goal"],
        "source_policy": {
            "priority": [
                "project_evidence",
                "current_official_source",
                "fixed_archive",
                "operating_hypothesis",
            ],
            "live_search_required_before": [
                "选题和活动选择",
                "打开投稿页前",
                "Toy 绑定或推流申请前",
            ],
        },
        "sources": {
            "project": project_sources(project),
            "fixed": fixed,
            "live": live,
        },
        "strategy": strategy,
        "submission": submission,
        "review_plan": {
            "record_after_publish": [
                "BVID 和最终标题",
                "视频公开页字段",
                "Toy 访问统计或作者导出数据",
                "试玩、复玩、分享和互动的可核验数据",
            ],
            "unknown_policy": "页面未显示或无法读取的值记录为未核实",
        },
        "warnings": warnings,
    }
    return brief


def render_markdown(brief: dict[str, Any]) -> str:
    detection = brief["mode_detection"]
    strategy = brief["strategy"]
    lines = [
        "# 项目运营简报",
        "",
        f"- 生成时间：`{brief['generated_at']}`",
        f"- 项目：`{brief['project_root']}`",
        f"- 模式：`{brief['mode']}`",
        f"- 识别置信度：`{detection['confidence']}`",
        f"- 需要作者确认模式：`{'是' if detection['needs_user_choice'] else '否'}`",
        f"- 本期目标：{brief['goal']}",
        "",
        "## 识别依据",
        "",
    ]
    lines.extend(f"- {item}" for item in detection["reasons"])
    lines.extend(
        [
            "",
            "## 运营策略",
            "",
            f"- 核心目标：{strategy['primary_goal']}",
            f"- 次要目标：{'、'.join(strategy.get('secondary_goals', []))}",
            f"- 开场方向：{strategy['hook']}",
            "",
            "### 内容形态",
            "",
        ]
    )
    for item in strategy.get("formats", []):
        lines.append(f"- **{item['name']}**：{item['purpose']}（{item['duration_hint']}）")
    lines.extend(["", "### 执行动作", ""])
    lines.extend(f"- [ ] {item}" for item in strategy.get("required_actions", []))
    lines.extend(
        [
            "",
            "## 投稿详情页",
            "",
            f"- 投稿模式：`{brief['submission']['mode']}`",
            f"- 最终发布：{brief['submission']['manual_gate']}",
            f"- 草稿：{brief['submission']['draft_policy']}",
        ]
    )
    for field in brief["submission"].get("toy_fields", []):
        lines.append(f"- [ ] Toy 字段：{field}")
    lines.extend(["", "## 发布后复盘", ""])
    lines.extend(f"- [ ] {item}" for item in brief["review_plan"]["record_after_publish"])
    lines.extend(["", f"> 未核实值处理：{brief['review_plan']['unknown_policy']}"])
    if brief.get("warnings"):
        lines.extend(["", "## 警告", ""])
        lines.extend(f"- {warning}" for warning in brief["warnings"])
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--mode", choices=("auto", "toy", "general"), default="auto")
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--goal", default="")
    parser.add_argument("--toy-kb", type=Path, default=None)
    parser.add_argument("--live-source", type=Path, action="append", default=[])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--markdown-out", type=Path)
    args = parser.parse_args(argv)

    project = args.project.expanduser().resolve()
    if not project.is_dir():
        parser.error(f"项目目录不存在：{project}")
    profile, profile_path = resolve_profile(project, args.profile)
    if args.mode != "auto":
        profile = dict(profile, mode=args.mode)
    toy_kb = args.toy_kb or (
        Path(os.environ["TOY_KNOWLEDGE_BASE"])
        if os.environ.get("TOY_KNOWLEDGE_BASE")
        else None
    )
    brief = build_brief(project, profile, profile_path, args.goal, toy_kb, args.live_source)
    output_dir = (args.output_dir or project / "运营资料").expanduser().resolve()
    json_out = (args.json_out or output_dir / "运营简报.json").resolve()
    markdown_out = (args.markdown_out or output_dir / "运营简报.md").resolve()
    write_json(json_out, brief)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.write_text(render_markdown(brief), encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "mode": brief["mode"],
                "confidence": brief["mode_detection"]["confidence"],
                "needs_user_choice": brief["mode_detection"]["needs_user_choice"],
                "json": str(json_out),
                "markdown": str(markdown_out),
                "warnings": brief["warnings"],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
