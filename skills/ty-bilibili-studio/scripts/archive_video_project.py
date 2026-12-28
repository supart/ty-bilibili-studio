#!/usr/bin/env python3
"""Create a non-destructive inventory and handoff bundle for a local video project."""

from __future__ import annotations

import argparse
import csv
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


TEXT_SUFFIXES = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".py", ".js", ".cjs", ".mjs", ".ts", ".html", ".css", ".xml",
    ".ps1", ".cmd", ".bat", ".sh", ".srt", ".ass", ".vtt", ".csv",
}
ABSOLUTE_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/][^\r\n\"'<>|]+|/(?:Users|home|opt|usr|Volumes)/[^\r\n\"'<>|]+)"
)
DEPENDENCY_HINTS = {
    "ffmpeg": "FFmpeg / FFprobe",
    "playwright": "Playwright / 浏览器运行时",
    "chromium": "Chromium / Chrome",
    "ty-tts": "TY TTS Skill / 配音工具",
    "ty_voice": "TY Voice / 配音工具",
    "jizura": "JIZURA 字幕动效工具",
    "python": "Python 运行环境",
    "node": "Node.js 运行环境",
    "font": "字体文件与字体许可",
    "model": "模型文件与使用许可",
    "license": "第三方素材或软件许可",
}


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


HISTORY = re.compile(r"(^|/)(records|history|backups?|archive|旧版[^/]*|历史[^/]*|修订前[^/]*|备份[^/]*)(/|$)", re.I)
VERSION = re.compile(
    r"(?<![a-z0-9])(?:v\d+(?:\.\d+)*|\d{8}-r\d{2,})(?![a-z0-9])",
    re.I,
)
VIDEO = {".mp4", ".m4v", ".mov", ".mkv", ".webm"}


def is_link(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def skip_reason(path: Path, relative: str, exclusions: list[str]) -> str:
    if matches_exclusion(relative, exclusions):
        return "作者排除"
    name = path.name.casefold()
    if re.search(r"(^|/)records/\d{4}-\d\d-\d\d/项目归档$", relative, re.I):
        return "历史归档输出"
    if name in {".git", "__pycache__", ".venv", "venv", "node_modules", "runtime", "runtimes",
                "python-env", "ms-playwright", "weights", "模型权重", "运行时", "_validator_deps"} or \
            path.suffix.lower() in {".pyc", ".gguf", ".onnx", ".safetensors", ".ckpt", ".pth", ".pt", ".caffemodel"}:
        return "运行时、缓存或模型权重（另行补齐）"
    if name.startswith(".env") or re.search(
            r"cookies?|login data|user data|browser[-_ ]?profile|storage[-_ ]?state|auth\.json|"
            r"credentials?|secrets?|tokens?\.json|session\.json|登录态|凭证|\.(pem|key|pfx)$", name):
        return "登录状态或私密配置"
    if is_link(path):
        return "链接或重解析点未跟随"
    return ""


def classify(relative_path: str) -> str:
    path = relative_path.lower().replace("\\", "/")
    name = Path(path).name
    if name in {"project_context.md", "readme.md"}:
        return "项目状态与说明"
    suffix = Path(path).suffix
    if any(word in path for word in ("验收", "报告", "交接", "verify", "validation")):
        return "历史记录与验收"
    if re.search(r"授权|许可|license|third.party|版权", name):
        return "来源与许可"
    if re.search(r"策划|导演稿|分镜|storyboard|narration|旁白\.json", path):
        return "策划与导演稿"
    if suffix in {".py", ".js", ".cjs", ".mjs", ".ps1", ".cmd", ".bat", ".sh", ".html"}:
        return "脚本与剪辑工程"
    if suffix in {".srt", ".ass", ".vtt"}:
        return "字幕"
    if suffix in VIDEO and re.search(r"实录|录屏|素材|footage|raw|source", path):
        return "原始素材"
    if suffix in VIDEO and re.search(r"成片|export|final|完整版|主片|deliver", path):
        return "成片与导出"
    if any(word in path for word in ("封面", "cover", "poster")) or Path(path).suffix in {".png", ".jpg", ".jpeg"}:
        return "封面与图片"
    if any(word in path for word in ("字幕", "subtitle")) or Path(path).suffix in {".srt", ".ass", ".vtt"}:
        return "字幕"
    if any(word in path for word in ("旁白", "配音", "voice", "audio", "音频", "音乐", "混音")) or Path(path).suffix in {".wav", ".mp3", ".flac", ".aac", ".m4a"}:
        return "旁白与音频"
    if any(word in path for word in ("实录", "录制", "footage", "source", "素材")) or suffix in VIDEO | {".mjpg", ".mjpeg", ".s16le"}:
        return "原始素材"
    if any(word in path for word in ("投稿", "submission", "bilibili")):
        return "投稿资料"
    if HISTORY.search(path):
        return "历史记录与验收"
    if Path(path).suffix in {".json", ".yaml", ".yml", ".toml", ".xml", ".prproj", ".drp", ".fcpxml", ".aep"}:
        return "配置与工程文件"
    return "其他项目文件"


def matches_exclusion(relative_path: str, patterns: list[str]) -> bool:
    normalized = relative_path.replace("\\", "/").casefold()
    for pattern in patterns:
        candidate = pattern.replace("\\", "/").strip("/").removeprefix("./").casefold()
        if fnmatch.fnmatchcase(normalized, candidate):
            return True
        if normalized == candidate or normalized.startswith(candidate + "/"):
            return True
    return False


def inventory(root: Path, exclusions: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    entries: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    def failed(exc: OSError):
        skipped.append({"path": Path(exc.filename).relative_to(root).as_posix() if exc.filename else ".",
                        "status": "scan_error", "reason": str(exc)})

    for current, dirs, files in os.walk(root, followlinks=False, onerror=failed):
        current_path = Path(current)
        kept_dirs = []
        for directory in dirs:
            full = current_path / directory
            rel = full.relative_to(root).as_posix()
            try:
                reason = skip_reason(full, rel, exclusions)
            except OSError as exc:
                failed(exc)
                continue
            if reason:
                skipped.append({"path": rel, "status": "excluded", "reason": reason})
            else:
                kept_dirs.append(directory)
        dirs[:] = kept_dirs

        for filename in files:
            path = current_path / filename
            relative = path.relative_to(root).as_posix()
            try:
                reason = skip_reason(path, relative, exclusions)
                if reason or not path.is_file():
                    skipped.append({"path": relative, "status": "excluded", "reason": reason or "非常规文件"})
                    continue
                before = path.stat()
                digest = sha256_file(path)
                if before.st_mtime_ns != path.stat().st_mtime_ns:
                    raise OSError("盘点期间文件被修改")
                entries.append({
                    "path": relative,
                    "size_bytes": before.st_size,
                    "category": classify(relative),
                    "sha256": digest,
                    "status": "hashed",
                    "error": "",
                })
            except OSError as exc:
                try:
                    size = path.stat().st_size
                except OSError:
                    size = None
                entries.append({
                    "path": relative,
                    "size_bytes": size,
                    "category": classify(relative),
                    "sha256": "",
                    "status": "hash_error",
                    "error": str(exc),
                })
    entries.sort(key=lambda item: item["path"].casefold())
    return entries, skipped


def scan_external_references(root: Path, entries: list[dict[str, Any]]) -> tuple[list[dict[str, str]], list[str]]:
    references: dict[str, set[str]] = defaultdict(set)
    dependency_hints: set[str] = set()
    for entry in entries:
        path = root / Path(entry["path"])
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in ABSOLUTE_PATH_RE.findall(text):
            ref = match.strip().rstrip(".,);]")
            if ref:
                references[ref].add(entry["path"])
        lowered = text.lower()
        for token, label in DEPENDENCY_HINTS.items():
            if token in lowered:
                dependency_hints.add(label)
    refs = [
        {"reference": ref, "found_in": ", ".join(sorted(files))}
        for ref, files in sorted(references.items(), key=lambda item: item[0].casefold())
    ]
    return refs, sorted(dependency_hints)


def markdown_list(items: list[str], empty_text: str = "未发现自动识别项。") -> str:
    if not items:
        return f"- {empty_text}"
    return "\n".join(f"- {item}" for item in items)


def select_entries(root, entries, version, explicit):
    paths = {row['path']: row['category'] for row in entries if row['status'] == 'hashed'}
    def matches(path):
        labels = VERSION.findall(path) or VERSION.findall(root.name)
        if not version:
            return True
        if not VERSION.fullmatch(version):
            return version.casefold() in (root.name + '/' + path).casefold()
        return bool(labels and labels[-1].casefold() == version.casefold())

    outputs = [path for path, category in paths.items() if category == '成片与导出']
    active = [path for path in paths if not HISTORY.search(path) and matches(path)]
    current = [path for path in active if path in outputs]
    if explicit:
        current = [path for path in explicit if path in paths]
    missing = [path for path in explicit if path not in paths]
    if not current:
        missing.append('未定位当前成片，核对验收记录并用 --final 指定相对路径')
    groups = {
        '剪辑和重建入口': [p for p in active if re.search(r'一键|render|timeline|cuts[.]|剪辑工程|[.](prproj|drp|fcpxml|aep)$', p, re.I)],
        '导演稿': [p for p in active if paths[p] == '策划与导演稿'],
        '封面': [p for p in active if paths[p] == '封面与图片' and re.search('封面|cover|poster', p, re.I)],
        '旁白与混音': [p for p in active if paths[p] == '旁白与音频' and '分句' not in p],
        '字幕': [p for p in active if paths[p] == '字幕'],
        '验收记录候选（核对版本和日期）': [p for p in paths if re.search('验收|交付|核验|verify', p, re.I)],
        '来源与许可': [p for p in paths if paths[p] == '来源与许可'],
    }
    for label, files in groups.items():
        if not files:
            missing.append(f'{label} 未自动识别，请核对是否适用')
    return current, outputs, groups, missing


def build_zip(root, output, entries):
    # Preserve the project tree, including the relative location of the handoff.
    docs = [p for p in output.rglob('*') if p.is_file()]
    expected = {item['path']: (item['size_bytes'], item['sha256']) for item in entries}
    for path in docs:
        expected[path.relative_to(root).as_posix()] = (path.stat().st_size, sha256_file(path))
    package_path = output / '视频工程归档.zip'
    temp = package_path.with_suffix('.zip.partial')
    with zipfile.ZipFile(temp, 'x', allowZip64=True, strict_timestamps=False) as archive:
        for name in expected:
            path = root / name
            if is_link(path) or not path.resolve().is_relative_to(root):
                raise OSError(f'来源路径已改变 {name}')
            archive.write(path, arcname=name)
    with zipfile.ZipFile(temp) as archive:
        if len(archive.infolist()) != len(expected) or set(archive.namelist()) != set(expected):
            raise OSError('ZIP 条目不符')
        for info in archive.infolist():
            size, digest = expected[info.filename]
            with archive.open(info) as stream:
                if info.file_size != size or hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                    raise OSError(f'ZIP 校验失败 {info.filename}')
    temp.rename(package_path)
    return {'path': str(package_path), 'entries': len(expected), 'sha256_verified': len(expected),
            'uncompressed_bytes': sum(size for size, _ in expected.values()), 'crc_check': 'passed', 'size_check': 'passed'}


def write_archive(
    root: Path,
    output: Path,
    entries: list[dict[str, Any]],
    skipped: list[dict[str, str]],
    current_version: str,
    exclusions: list[str],
    package: bool,
    finals: list[str],
    notes: list[str],
    no_pack: list[str],
) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    refs, dependency_hints = scan_external_references(root, entries)
    skill_root = Path(__file__).resolve().parents[1]
    skill_snapshot_root = output / "TY_Skill快照"
    skill_files = [
        skill_root / "SKILL.md",
        skill_root / "references" / "视频版本命名.md",
        skill_root / "references" / "项目复盘与Skill协作.md",
        skill_root / "scripts" / "archive_video_project.py",
    ]
    skill_snapshot: list[dict[str, str]] = []
    for source in skill_files:
        if source.is_file():
            destination = skill_snapshot_root / source.relative_to(skill_root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            skill_snapshot.append({
                "path": destination.relative_to(output).as_posix(),
                "source": str(source),
                "sha256": sha256_file(destination),
            })

    category_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "bytes": 0})
    top_dirs: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "bytes": 0})
    for entry in entries:
        stats = category_stats[entry["category"]]
        stats["files"] += 1
        stats["bytes"] += entry["size_bytes"] or 0
        first = entry["path"].split("/", 1)[0] if "/" in entry["path"] else "(项目根目录)"
        top_dirs[first]["files"] += 1
        top_dirs[first]["bytes"] += entry["size_bytes"] or 0

    current_mp4, final_candidates, groups, missing = select_entries(root, entries, current_version, finals)
    key_files = [row['path'] for row in entries if row['category'] == '项目状态与说明' and not HISTORY.search(row['path'])]
    historical = [p for p in final_candidates if p not in current_mp4]
    selection = ['## 编辑与复用入口（路径相对项目根目录）', '']
    for label, files in groups.items():
        selection.extend([f'### {label}', markdown_list([f'`{p}`' for p in files[:12]]), ''])
        if len(files) > 12:
            selection.append('其余条目见项目文件清单。')
    withheld = [row['path'] for row in entries if matches_exclusion(row['path'], no_pack)]
    gaps = ['## 缺口和未打包项', markdown_list(missing + [f'`{p}` 仅索引，未纳入 ZIP' for p in withheld])]
    for row in entries:
        if row['status'] == 'hashed' and (row['path'] in current_mp4 or row['category'] in
                {'成片与导出', '策划与导演稿', '历史记录与验收', '封面与图片'}):
            try:
                if sha256_file(root / row['path']) != row['sha256']:
                    raise OSError('归档复核时指纹已变化')
            except OSError as exc:
                row.update(status='hash_error', error=str(exc))

    largest = sorted(entries, key=lambda item: item["size_bytes"] or 0, reverse=True)[:10]

    with (output / "项目文件清单.json").open("w", encoding="utf-8") as stream:
        json.dump(entries, stream, ensure_ascii=False, indent=2)
    with (output / "项目文件清单.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["path", "size_bytes", "category", "sha256", "status", "error"])
        writer.writeheader()
        writer.writerows(entries)

    index_lines = [
        "# 视频项目归档索引", "",
        f"- 项目根目录：`{root}`",
        f"- 当前版本：`{current_version or '待确认'}`",
        f"- 归档时间：`{datetime.now().astimezone().isoformat(timespec='seconds')}`",
        f"- 文件数：{len(entries)}，哈希失败：{sum(item['status'] != 'hashed' for item in entries)}",
        "", "## 目录概况", "",
        "| 类别 | 文件数 | 体积 |", "| --- | ---: | ---: |",
    ]
    for category, stats in sorted(category_stats.items()):
        index_lines.append(f"| {category} | {stats['files']} | {stats['bytes'] / (1024 ** 3):.3f} GiB |")
    index_lines += ["", "## 重要入口", "",
                    "### 项目说明", markdown_list([f"`{item}`" for item in key_files]),
                    "", "### 当前版本成片候选", markdown_list([f"`{item}`" for item in current_mp4]),
                    "", "### 全部成片候选（含历史）", markdown_list([f"`{item}`" for item in final_candidates]),
                    "", "### 顶层目录", "", "| 路径 | 文件数 | 体积 |", "| --- | ---: | ---: |"]
    for directory, stats in sorted(top_dirs.items()):
        index_lines.append(f"| `{directory}` | {stats['files']} | {stats['bytes'] / (1024 ** 3):.3f} GiB |")
    index_lines += ["", "### 最大文件", "", "| 文件 | 体积 | 类别 |", "| --- | ---: | --- |"]
    for entry in largest:
        index_lines.append(f"| `{entry['path']}` | {(entry['size_bytes'] or 0) / (1024 ** 2):.1f} MiB | {entry['category']} |")
    index_lines += ["", "文件的完整路径、SHA-256 和读取状态见同目录 `项目文件清单.csv` 与 `.json`。"]
    index_lines += ["", *selection, *gaps]
    (output / "目录索引.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    external_lines = [
        "# 外部依赖与待确认", "",
        "自动扫描只能发现线索，不代表依赖已安装、路径有效或授权已确认。请在新设备接手前逐项核实。", "",
        "## 文档和脚本中发现的绝对路径", "",
    ]
    if refs:
        external_lines += ["| 路径线索 | 出现文件 |", "| --- | --- |"]
        external_lines += [f"| `{item['reference']}` | {item['found_in']} |" for item in refs]
    else:
        external_lines.append("- 未发现绝对路径线索。")
    external_lines += ["", "## 工具或资源关键词", "", markdown_list(dependency_hints),
                       "", "## Skill 快照", "",
                       markdown_list([f"`{item['path']}` — SHA-256 `{item['sha256']}`" for item in skill_snapshot]),
                       "", "## 人工核对项", "",
                       "- 确认重建所需的 Python、Node.js、FFmpeg、浏览器及剪辑软件版本。",
                       "- 确认本机 Skill、插件、模型权重、字体和运行库的实际位置与版本。",
                       "- 核对音乐、图片、字体、模型、角色立绘和语音的来源及使用许可。",
                       "- 确认清单中的路径在本机存在，或记录新的安装与补齐方式。",
                       "- 不把账号登录态、凭证、模型权重或未获授权素材放入分享包。"]
    external_lines.extend(gaps)
    (output / "外部依赖与待确认.md").write_text("\n".join(external_lines) + "\n", encoding="utf-8")

    errors = [item for item in entries if item["status"] != "hashed"]
    handoff_lines = [
        "# 新窗口交接", "",
        f"- 项目根目录：`{root}`",
        f"- 当前成片版本：`{current_version or '待作者确认'}`",
        "- 同目录打开 [目录索引](目录索引.md) 和 [项目文件清单](项目文件清单.csv)。",
        "- 搬迁后以交接页上方四级目录为项目根目录。",
        "", "## 重建方法与当前断点", markdown_list(notes, "从下列项目说明核实重建步骤和人工待办。"),
        markdown_list([f"`{p}`" for p in key_files]),
        "", "## 接手顺序", "",
        "1. 阅读项目根目录的 `PROJECT_CONTEXT.md` 和本归档目录的 `目录索引.md`。",
        "2. 阅读项目 `README.md`、当前版本导演稿、时间轴/剪辑配置和最近验收记录。",
        "3. 按 `项目文件清单.csv` 核对关键视频、音频、字幕、封面和素材的 SHA-256。",
        "4. 阅读 `外部依赖与待确认.md`，核实工具版本、外部路径、素材来源和许可。",
        "5. 确认作者排除项及当前待办后，再开始重剪或重建。",
        "", "## 当前版本成片候选", "",
        markdown_list([f"`{item}`" for item in current_mp4], "尚未按版本号匹配到 MP4，请人工指定当前成片。"),
        "", "## 历史或其他成片", "", markdown_list([f"`{item}`" for item in historical]),
        *selection, *gaps,
        "", "## 排除与异常", "",
        markdown_list([f"`{item['path']}` — {item['reason']}" for item in skipped], "无显式排除或跳过项。"),
        markdown_list([f"`{item['path']}` — {item['error']}" for item in errors], "文件哈希均成功。"),
        "", "## 作者与授权确认", "",
        "- 作者明确排除的版本或素材：以排除记录为准。",
        "- 第三方素材及模型使用许可：见 `外部依赖与待确认.md`，状态待人工核对。",
        "- 归档时使用的 TY Skill 指引与脚本已保存在 `TY_Skill快照/`。",
        "", "## 后续任务", "",
        "- 依据当前请求确定是复用现有成片、局部修改还是重建。",
        "- 改片前保留已验收版本，按 Skill 版本规则新建输出版本。",
        "- 完成后更新项目 `PROJECT_CONTEXT.md` 和本次验收记录。",
    ]
    (output / "新窗口交接.md").write_text("\n".join(handoff_lines) + "\n", encoding="utf-8")

    report: dict[str, Any] = {
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "project_root": str(root),
        "current_version": current_version or None,
        "output_directory": str(output),
        "files_scanned": len(entries),
        "files_hashed": sum(item["status"] == "hashed" for item in entries),
        "hash_errors": len(errors),
        "skipped_or_excluded": skipped,
        "exclusion_patterns": exclusions,
        "external_path_references": len(refs),
        "dependency_hints": dependency_hints,
        "skill_snapshot": skill_snapshot,
        "package": None,
        "requires_manual_review": True,
    }
    report.update(current_finals=current_mp4, review_items=missing, package_exclusions=withheld,
                  scan_errors=sum(item['status'] == 'scan_error' for item in skipped))
    if package:
        try:
            if errors or report['scan_errors'] or any(p not in current_mp4 for p in finals):
                raise OSError('扫描失败或指定成片缺失，未生成 ZIP')
            report['package'] = build_zip(root, output, [e for e in entries if e['path'] not in withheld])
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            report['package_error'] = str(exc)
    (output / "归档报告.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="为视频工程生成文件清单、SHA-256、依赖线索和新窗口交接说明，不改动源素材。"
    )
    parser.add_argument("project_root", help="视频工程根目录")
    parser.add_argument("--current-version", default="", help="当前成片版本号，例如 V2 或 20261227-R04")
    parser.add_argument("--exclude", action="append", default=[], help="排除相对路径或 glob，可重复指定")
    parser.add_argument("--date", default="", help="归档日期 YYYY-MM-DD，默认使用本机日期")
    parser.add_argument("--package", action="store_true", help="显式创建包含清单文件的工程 ZIP")
    parser.add_argument('--final', action='append', default=[], help='经核实的成片相对路径，可重复')
    parser.add_argument('--note', action='append', default=[], help='重建步骤或待办，可重复')
    parser.add_argument('--no-pack', action='append', default=[], help='只索引不打包的路径或 glob，可重复')
    args = parser.parse_args()

    root = Path(args.project_root).expanduser().resolve()
    if not root.is_dir():
        parser.error(f"项目根目录不存在或不是目录：{root}")
    try:
        archive_date = datetime.strptime(args.date, "%Y-%m-%d").date().isoformat() if args.date else datetime.now().astimezone().date().isoformat()
    except ValueError:
        parser.error("--date 格式必须是 YYYY-MM-DD")

    entries, skipped = inventory(root, args.exclude)
    record_root = root / "records" / archive_date / "项目归档"
    for folder in (root / 'records', record_root.parent, record_root):
        folder.mkdir(exist_ok=True)
        if is_link(folder) or not folder.resolve().is_relative_to(root):
            parser.error('归档目录不可指向其他位置')
    stamp = datetime.now().astimezone().strftime("%H%M%S")
    output = record_root / stamp
    suffix = 1
    while output.exists():
        output = record_root / f"{stamp}_{suffix:02d}"
        suffix += 1
    try:
        report = write_archive(root, output, entries, skipped, args.current_version, args.exclude, args.package,
                               [Path(p).as_posix() for p in args.final], args.note, args.no_pack)
    except OSError as exc:
        print(f"归档失败：{exc}", file=sys.stderr)
        return 1
    print(f"归档材料已生成：{output}")
    print(f"盘点 {report['files_scanned']} 个文件，成功哈希 {report['files_hashed']} 个，哈希失败 {report['hash_errors']} 个。")
    print("请人工核对外部依赖、授权、作者排除项和当前成片入口。")
    if 'package_error' in report:
        print(report['package_error'], file=sys.stderr)
        return 2
    return 2 if report['hash_errors'] or report['scan_errors'] else 0


if __name__ == "__main__":
    raise SystemExit(main())
