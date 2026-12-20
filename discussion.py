"""Discussion threads and local media for the Obsidian exporter."""
import hashlib
import re
import shutil
from pathlib import Path

MEDIA = {".mp3", ".wav", ".m4a", ".ogg", ".mp4", ".webm", ".mov", ".jpg", ".jpeg", ".png", ".webp"}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:24]


def merge_comments(previous, additions):
    threads = {c["id"]: dict(c) for c in previous}
    if not isinstance(additions, list):
        raise ValueError("comments must be an array")

    def visit(c, parent=""):
        if isinstance(c, str):
            c = {"text": c}
        text = str(c.get("text") or "").strip()
        if not text:
            raise ValueError("Comment text is required")
        parent = str(c.get("parent_id") or parent)
        ident = str(c.get("id") or digest(repr((parent, c.get("author", ""), text))))
        item = threads.setdefault(ident, {"id": ident})
        item.update({k: c[k] for k in ("author", "likes", "is_author", "highlight", "date") if k in c})
        item["text"] = text
        if parent:
            item["parent_id"] = parent
        for reply in c.get("replies", []):
            visit(reply, ident)

    for entry in additions:
        visit(entry)
    return list(threads.values())


def enrich(old, row, base, assets):
    rec = dict(old)
    for field, label in (("text", "正文"), ("transcript", "文字稿"), ("transcript_type", "稿件类型"),
                         ("insights", "评论精华"), ("coverage", "采集范围"), ("actions", "行动清单"),
                         ("ocr", "画面文字"), ("value", "价值评估")):
        val = row.get(field) or row.get(label)
        if val:
            rec[field] = str(val)
    rec["comments"] = merge_comments(old.get("comments", []), row.get("comments", []))
    files = list(old.get("assets", []))
    for file in row.get("media", []):
        path = (base / file).resolve()
        if not path.is_relative_to(base) or path.suffix.lower() not in MEDIA or not path.is_file():
            raise ValueError("Media must be a local file inside the input directory")
        h = hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        name = h.hexdigest() + path.suffix.lower()
        assets.mkdir(parents=True, exist_ok=True)
        target = assets / name
        if not target.exists():
            tmp = target.with_suffix(".part")
            shutil.copyfile(path, tmp)
            tmp.replace(target)
        if name not in files:
            files.append(name)
    rec["assets"] = files
    return rec


def render(rec, md, dest):
    def quote(value):
        return " ".join(md(str(value)).split())

    def section(title, field):
        if rec.get(field):
            lines.extend(["## " + title, "\n".join("> " + md(x) for x in rec[field].splitlines())])

    lines = []
    section("评论精华与争议", "insights")
    section("价值与依据", "value")
    if rec.get("actions"):
        lines.append("## 行动清单")
        lines.extend("- [ ] " + quote(x) for x in rec["actions"].splitlines() if x.strip())
    section("笔记正文", "text")
    for name in rec.get("assets", []):
        if not re.fullmatch(r"[a-f0-9]{64}\.[a-z0-9]+", name) or Path(name).suffix not in MEDIA:
            raise ValueError("Invalid asset key")
        target = dest / "attachments" / name
        if not target.exists():
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(dest.parent / "_assets" / name, target)
        lines.append("![[attachments/" + name + "]]")
    section("画面文字", "ocr")
    section("文字稿 · " + quote(rec.get("transcript_type", "来源未标注")), "transcript")
    comments = rec.get("comments", [])
    if comments or rec.get("coverage"):
        lines.append(f"## 已归档讨论（{len(comments)} 条，含回复）")
        lines.append(quote(rec.get("coverage", "仅含已获取内容，未确认完整性")))
    children = {}
    for c in comments:
        children.setdefault(c.get("parent_id"), []).append(c)
    done = set()
    for root in children.get(None, []) + comments:
        if root["id"] in done:
            continue
        stack = [(root, 0)]
        thread = []
        while stack:
            c, depth = stack.pop()
            if c["id"] in done:
                continue
            done.add(c["id"])
            author = quote(c.get("author") or "匿名")
            flags = ("★ " if c.get("highlight") else "") + ("作者 · " if c.get("is_author") else "")
            likes = " · 赞 " + quote(c["likes"]) if "likes" in c else ""
            orphan = "（上文缺失）" if not depth and c.get("parent_id") else ""
            thread.append("    " * depth + f"- **{flags}{author}**{likes}{orphan}　" + quote(c["text"]))
            stack.extend((x, depth+1) for x in reversed(children.get(c["id"], [])))
        lines.append("\n".join(thread))
    return lines
