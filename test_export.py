import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from discussion import merge_comments, enrich


class ExportTests(unittest.TestCase):
    def test_increment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "vault"
            (root / "draft.txt").write_text("第一行\n第二行", encoding="utf8")
            (root / "demo.mp3").write_bytes(b"fixture")
            def run(name, *args):
                subprocess.run([sys.executable, str(Path(__file__).with_name(name)), *args], cwd=root, check=True)
            run("media.py", "--out", "src", "--title", "示例", "--url", "https://www.xiaohongshu.com/explore/abc",
                "--media", "demo.mp3", "--embed", "--draft", "draft.txt")
            src = root / "src/note.json"
            row = json.loads(src.read_text(encoding="utf8"))[0]
            row.update(comments=[dict(id="1", text="问题", replies=[dict(text="答复", is_author=True)])],
                       insights="先验证", actions="测试", value="可复用", text="原文")
            src.write_text(json.dumps([row]), encoding="utf8")
            run("organize.py", src, "--out", out)
            first = next(out.glob("*/notes/*.md"))
            first.write_text("手记", encoding="utf8")
            row.pop("media")
            row.pop("transcript")
            row["comments"].append(dict(text="新回复", parent_id="1"))
            src.write_text(json.dumps([row]), encoding="utf8")
            run("organize.py", src, "--out", out)
            self.assertEqual(first.read_text(encoding="utf8"), "手记")
            latest = sorted(out.glob("*/notes/*.md"))[-1]
            note = latest.read_text(encoding="utf8")
            for text in ("3 条", "作者", "答复", "新回复", "第二行", "原文", "先验证", "![[attachments/"):
                self.assertIn(text, note)
            self.assertEqual(len(list(latest.parent.parent.glob("attachments/*"))), 1)
            self.assertEqual(note.count("答复"), 1)

    def test_outside(self):
        with self.assertRaises(ValueError):
            enrich({}, {"media": ["../outside.mp4"]}, Path.cwd(), Path.cwd())

    def test_edit(self):
        old = merge_comments([], [{"id": 1, "text": "A"}])
        self.assertEqual(merge_comments(old, [{"id": 1, "text": "B"}])[0]["text"], "B")


if __name__ == "__main__":
    unittest.main()
