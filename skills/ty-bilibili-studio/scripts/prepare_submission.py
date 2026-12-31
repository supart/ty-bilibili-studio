"""Read the local manifest; recheck fingerprint and create a reviewable text preview."""
import argparse, json, re
from datetime import date
from pathlib import Path
from inspect_video import inspect_video, inspect_cover


TITLE_MAX_CHARS = json.loads(
    (Path(__file__).resolve().parents[1] / "defaults.json").read_text(encoding="utf-8")
)["title_max_chars"]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def ops_brief_info(manifest, folder):
    spec = manifest.get("ops_brief")
    if not isinstance(spec, dict) or not spec.get("path"):
        return None
    path = (folder / spec["path"]).resolve()
    if not path.is_file():
        return {"path": str(path), "available": False}
    try:
        brief = load(path)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {"path": str(path), "available": False}
    if not isinstance(brief, dict):
        return {"path": str(path), "available": False}
    return {
        "path": str(path),
        "available": True,
        "mode": brief.get("mode"),
        "goal": brief.get("goal"),
        "needs_user_choice": brief.get("mode_detection", {}).get("needs_user_choice"),
        "warnings": brief.get("warnings", []),
    }


def validate(m, folder):
    if (m.get("stop") != "human_review" or m.get("submitted") is not False
            or m.get("scheduled") is not False):
        raise ValueError("仅允许人工投稿模式")
    mode = m.get("submission_mode", "specified_event" if m.get("event") else "normal")
    if mode not in {"normal", "specified_event", "discover_event"}:
        raise ValueError("submission_mode 必须为 normal、specified_event 或 discover_event")
    if mode == "normal" and m.get("event"):
        raise ValueError("普通投稿不应携带活动规则")
    if mode == "specified_event" and not m.get("event"):
        raise ValueError("指定活动模式需要官方活动规则")
    if mode == "discover_event":
        if not m.get("event_candidates"):
            raise ValueError("搜索活动模式需要 event_candidates 记录")
        candidates = (folder / m["event_candidates"]).resolve()
        if not candidates.is_file():
            raise ValueError("活动搜索模式缺少 event_candidates 文件")
        if m.get("event_confirmed") is True and not m.get("event"):
            raise ValueError("已选择活动但缺少对应活动规则")
        if m.get("event_confirmed") is not True and m.get("event"):
            raise ValueError("活动候选尚未由作者选择")
    if m.get("title_source") not in (None, "author", "generated"):
        raise ValueError("title_source 必须为 author 或 generated")
    for field in ("title", "description", "tags", "categories", "type", "ai_note", "video", "covers",
                  "state", "manual", "save_draft_if_available"):
        if field not in m:
            raise ValueError(f"submission.json 缺少字段：{field}")
    if not isinstance(m["title"], str) or not m["title"].strip():
        raise ValueError("缺少标题或标题格式有误")
    if not m["categories"] or not m["tags"] or not m["type"].strip():
        raise ValueError("请补充分区、标签和稿件类型")
    if not {"16:9"} <= set(m["covers"]) <= {"16:9", "4:3"}:
        raise ValueError("需提供 16:9 封面，可另配 4:3 封面")
    files = {}
    for role, spec in {"video": m["video"], **m["covers"]}.items():
        p = (folder / spec["path"]).resolve(strict=True)
        details = inspect_video(p) if role == "video" else inspect_cover(p, role)
        if details["sha256"] != spec["sha256"]:
            raise ValueError(f"文件与确认版本不符：{p.name}")
        files[role] = dict(details, path=str(p))
    v = files["video"]
    rule = m.get("event") or {}
    if rule and not all(rule.get(k) for k in ("name", "url", "rules", "checked")):
        raise ValueError("活动清单需要官方名称、页面、细则和核查日期")
    if rule:
        try:
            date.fromisoformat(rule["checked"])
        except ValueError as exc:
            raise ValueError("活动 checked 必须使用 YYYY-MM-DD 日期") from exc
    if v["seconds"] < rule.get("min_seconds", 0) or (rule.get("landscape") and v["width"] <= v["height"]):
        raise ValueError("不符合活动时长或画幅要求")
    suffix = rule.get("suffix")
    if suffix and m.get("title_source") != "author" and (
        not m["title"].endswith(suffix) or m["title"].count(suffix) != 1
    ):
        raise ValueError("活动后缀应只出现一次且位于标题末尾")
    tags = m["tags"]
    if len(set(tags)) != len(tags) or not all(x.strip() for x in tags) or rule.get("topic") in tags:
        raise ValueError("检查空标签、重复标签或与活动重复的普通标签")
    if not m["description"].strip() or not m["title"].strip():
        raise ValueError("缺少标题或简介")
    times = [int(a)*60+int(b) for a,b in re.findall(r"^(\d+):([0-5]\d)\s", m["description"], re.M)]
    if times and (times != sorted(set(times)) or times[-1] >= v["seconds"]):
        raise ValueError("章节时间范围或排序有误")
    return files


def title_warnings(m):
    warnings = []
    title = m.get("title", "")
    if len(title) > TITLE_MAX_CHARS:
        warnings.append(
            f"标题共 {len(title)} 字，超过 {TITLE_MAX_CHARS} 字上限；保留原文并提供精简候选，由作者决定"
        )
    title_source = m.get("title_source")
    mode = m.get("submission_mode", "specified_event" if m.get("event") else "normal")
    rule = m.get("event") or {}
    suffix = rule.get("suffix")
    if suffix and (not title.endswith(suffix) or title.count(suffix) != 1):
        warnings.append("作者标题与指定活动后缀不一致，保留原标题并等待作者决定")
    previous_suffix = (m.get("previous_event") or {}).get("suffix")
    if (
        title_source == "author"
        and mode == "normal"
        and previous_suffix
        and title.endswith(previous_suffix)
    ):
        warnings.append("普通投稿标题仍带有上次活动后缀，保留原标题并请作者确认投稿模式")
    return warnings


def preview(m, files):
    rule = m.get("event") or {}
    v = files["video"]
    brief = ops_brief_info(m, folder=m.get("_manifest_folder", Path(".")))
    text = [f"# {m['title']}", "", "本地预填清单，不代表网站已上传或存稿。", "",
            f"标题共 {len(m['title'])} 字，上限 {TITLE_MAX_CHARS} 字。", "",
            f"视频：{v['name']} · {v['seconds']:.3f} 秒 · {v['width']}×{v['height']} · {v['fps']:g} fps",
            *[f"- {k}：{i['name']}" for k, i in files.items()], "",
            f"投稿模式：{m.get('submission_mode', 'specified_event' if rule else 'normal')}",
            *([f"运营简报：{brief['mode']} · {brief.get('goal') or '未记录'}",
               *[f"运营简报警告：{warning}" for warning in brief.get("warnings", [])]]
              if brief and brief.get("available") else
              ([f"运营简报：未找到 {brief['path']}"] if brief else [])),
            *([f"活动选择：{'已由作者确认' if m.get('event_confirmed') else '等待作者选择'}",
               f"候选清单：{m['event_candidates']}"] if m.get("submission_mode") == "discover_event" else []),
            *([f"待作者确认：{warning}" for warning in title_warnings(m)]),
            f"类型：{m['type']}　分区优先顺序：{' / '.join(m['categories'])}",
            "活动话题（从官方选择器选取）：" + (rule.get("topic") or "无"),
            "普通标签（按顺序）：" + "、".join(m["tags"]), f"声明：{m['ai_note']}", "",
            "## 简介", "", m["description"], "", "## 人工审核", "",
            *[f"- [ ] {x}" for x in m["manual"]], "", "最终提交仅由作者本人操作。"]
    return "\n".join(text) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--preview", type=Path)
    args = ap.parse_args()
    m = load(args.manifest)
    m["_manifest_folder"] = args.manifest.parent
    files = validate(m, args.manifest.parent)
    if args.preview:
        if args.preview.suffix.lower() != ".md":
            ap.error("预览目标需为单独的 .md 文件")
        with args.preview.open("x", encoding="utf-8") as f:
            f.write(preview(m,files))
    warnings = title_warnings(m)
    print(json.dumps({"local_ok": not warnings, "warnings": warnings,
                      "submission_mode": m.get("submission_mode", "specified_event" if m.get("event") else "normal"),
                      "video": files["video"]["name"],
                      "seconds": files["video"]["seconds"], "title_chars": len(m["title"]),
                      "title_max_chars": TITLE_MAX_CHARS,
                      "description_chars":len(m["description"]), "state":m["state"]}, ensure_ascii=False))
