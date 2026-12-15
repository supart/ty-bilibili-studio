"""Compare a manually observed official editor snapshot with the requested draft."""
import argparse, json
from pathlib import Path
from prepare_submission import load, validate


def compare(m, observed):
    errors = []
    def check(ok, message):
        if not ok:
            errors.append(message)
    def lines(s):
        return s.replace("\r\n", "\n").strip() if isinstance(s, str) else None
    check(observed.get("video") == Path(m["video"]["path"]).name, "视频文件名")
    check(observed.get("upload_complete") is True, "上传完成状态")
    check(observed.get("title") == m["title"], "标题及后缀")
    check(lines(observed.get("description")) == lines(m["description"]), "简介及章节")
    check(observed.get("type") == m["type"], "类型")
    check(observed.get("category") in m["categories"], "分区")
    check(observed.get("scheduled") is False, "定时状态")
    check(observed.get("submitted") is False, "未提交状态")
    topic = (m.get("event") or {}).get("topic")
    mode = m.get("submission_mode", "specified_event" if m.get("event") else "normal")
    if mode == "discover_event":
        check(m.get("event_confirmed") is True, "活动候选尚未由作者选择")
        check(bool(m.get("event")), "已选活动缺少核实后的规则")
    if m.get("event"):
        check(bool(topic) and observed.get("linked_topic") == topic, "官方活动话题未核实")
        suffix = (m.get("event") or {}).get("suffix")
        if suffix:
            check(m["title"].endswith(suffix) and m["title"].count(suffix) == 1,
                  "标题与活动后缀不一致，等待作者决定")
    elif mode == "normal":
        check(observed.get("linked_topic") in ("", None), "普通投稿仍关联了活动话题")
        previous_suffix = (m.get("previous_event") or {}).get("suffix")
        if m.get("title_source") == "author" and previous_suffix:
            check(not m["title"].endswith(previous_suffix),
                  "普通投稿标题仍带有上次活动后缀，等待作者确认")
    tags = observed.get("tags") or []
    check(len(set(tags)) == len(tags) and set(tags) == set(m["tags"]), "普通标签")
    if m.get("ai_required", bool(m.get("ai_note", "").strip())):
        check(observed.get("ai_checked") is True, "AI 声明")
    supported = observed.get("supported_covers") or []
    check("16:9" in supported and all(
        r in m["covers"] and (observed.get("covers") or {}).get(r) == m["covers"][r]["sha256"]
        for r in supported), "核对选图及预览")
    check(observed.get("cover_preview_ok") is True, "封面裁切")
    if m.get("save_draft_if_available"):
        check(observed.get("draft_status") in ["saved", "auto_saved", "unavailable"], "草稿保存结果")
    page_retained = observed.get("editor_open") is True or (
        observed.get("draft_list_open") is True
        and observed.get("draft_status") in ["saved", "auto_saved"]
    )
    check(page_retained, "投稿编辑页或已保存草稿列表未保留")
    return {"review_ready":not errors, "differences":errors, "manual":m["manual"],
            "draft_status":observed.get("draft_status"), "stop":"human_review"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("observed", type=Path)
    args = ap.parse_args()
    m = load(args.manifest)
    validate(m, args.manifest.parent)
    result = compare(m, load(args.observed))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["review_ready"] else 2)
