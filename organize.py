"""Offline Xiaohongshu collection exporter. Python 3.9+, standard library."""
from discussion import enrich, render
import argparse
import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

FIELDS = "title author category tags summary folder status url".split()
LABELS = "标题 作者 分类 标签 摘要 收藏夹 状态 链接".split()
RULES = {
    "学术科研": "论文|科研|文献|zotero",
    "AI 与编程": "codex|python|编程|大模型|chatgpt",
    "阅读与数码": "kindle|月读|koreader|电子书",
    "效率工具": "obsidian|笔记软件|效率",
    "旅行": "旅行|旅游|住宿",
}
URL = re.compile(r"https?://(?:(?:www\.|m\.)?xiaohongshu\.com/(?:explore|discovery/item|user/profile/[\w-]+)/([a-zA-Z0-9_-]+)|xhslink\.com/([a-zA-Z0-9_/-]+))(?=$|[?#\s/，。！,])", re.I)

def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        if path.suffix.lower() == ".csv":
            return list(csv.DictReader(f))
        if path.suffix.lower() == ".txt":
            return [dict(url=line, title=URL.split(line)[0].strip()) for line in f if line.strip()]
        data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("Expected a JSON array")
        return data

def clean(value):
    if isinstance(value, list):
        return "、".join(map(clean, value))
    return " ".join(str(value or "").split())

def safe(value):
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value

def md(value):
    return re.sub(r"([\\*_<>{}\[\]|#!~$^])", r"\\\1", value)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    root = args.out
    state = root / "library.json"
    if args.source.resolve() == state.resolve():
        parser.error("Keep source separate from library.json")
    db = json.loads(state.read_text(encoding="utf8")) if state.exists() else {}
    before = len(db)
    bad, seen = [], set()
    rows = read_rows(args.source)
    for i, row in enumerate(rows, 1):
        row = row if isinstance(row, dict) else {}
        item = {k: clean(row.get(k) or row.get(l)) for k, l in zip(FIELDS, LABELS)}
        match = URL.search(item["url"])
        if not match:
            bad.append(i)
            continue
        url = ("https://www.xiaohongshu.com/explore/" + match[1] if match[1]
               else "https://xhslink.com/" + match[2].rstrip("/"))
        key = hashlib.sha256(url.encode()).hexdigest()[:20]
        seen.add(key)
        old = db.get(key, {})
        item["url"] = url
        for k in ("folder", "tags"):
            values = (old.get(k, "") + "、" + item[k]).split("、")
            item[k] = "、".join(dict.fromkeys(v for v in values if v))
        db[key] = enrich(old, row, args.source.resolve().parent, root / '_assets')
        db[key].update({k: v or old.get(k, "") for k, v in item.items()})
        if not db[key]["category"]:
            text = db[key]["title"] + clean(row.get("text") or row.get("正文"))
            db[key]["category"] = next((c for c, pat in RULES.items() if re.search(pat, text, re.I)), "")
    if not seen:
        parser.error("No valid note links. Check input and url column.")
    dest = root / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    (dest / "notes").mkdir(parents=True)
    index = ["# 小红书收藏", ""]
    last = None
    with (dest / "收藏.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(LABELS + ["已存评论数", "评论精华", "稿件类型", "附件数"])
        for key, record in sorted(db.items(), key=lambda x: (x[1]["category"], x[1]["title"])):
            r = record.copy()
            r["category"] = r["category"] or "待整理"
            r["title"] = r["title"] or "未命名 " + key[:6]
            r["status"] = r["status"] or ("已整理" if r["summary"] else "待补充")
            writer.writerow([safe(r[k]) for k in FIELDS] + [len(r.get("comments", [])), safe(clean(r.get("insights"))), safe(clean(r.get("transcript_type"))), len(r.get("assets", []))])
            if last != r["category"]:
                last = r["category"]
                index.extend(["", "## " + md(last), ""])
            name = "notes/" + key + ".md"
            index.append("- [{}]({}) · {}".format(md(r["title"]), name, md(r["status"])))
            lines = ["# " + md(r["title"]), "[查看原笔记](" + r["url"] + ")"]
            lines.extend("**" + label + "**　" + md(r[k]) for k, label in zip(FIELDS[1:-1], LABELS[1:-1]) if r[k])
            lines.extend(render(r, md, dest))
            (dest / name).write_text("\n\n".join(lines) + "\n", encoding="utf8")
    (dest / "索引.md").write_text("\n".join(index) + "\n", encoding="utf8")
    for field, title in (("actions", "待实践"), ("value", "价值评估"), ("insights", "评论精华")):
        entries = ["# " + title]
        for key, record in db.items():
            if record.get(field):
                entries.append("## [[notes/" + key + "|" + md(record.get("title") or key) + "]]")
                entries.extend(("- [ ] " if field == "actions" else "> ") + md(x) for x in record[field].splitlines())
        (dest / (title + ".md")).write_text("\n".join(entries), encoding="utf8")
    tmp = dest / "library.tmp"
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(state)
    print(dest, "新增", len(db)-before, "批内重复", len(rows)-len(bad)-len(seen),
          "总数", len(db), "缺摘要", sum(not r["summary"] for r in db.values()), "无效记录序号", bad)

if __name__ == "__main__":
    main()
