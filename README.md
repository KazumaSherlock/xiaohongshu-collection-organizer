# 小红书收藏整理 2.0

把一篇笔记、作者答疑、楼中楼和音视频文字稿放进同一页 Obsidian 笔记。优先提炼有实践依据的评论，保留分歧、采集范围和原文入口。

## 在 Codex 中使用

将仓库下载到本机的 ~/.codex/skills/xiaohongshu-collection-organizer 目录，确保 SKILL.md 在该目录第一层。开启新会话后试试这条指令。

> 用 $xiaohongshu-collection-organizer 整理这组收藏。优先找作者答疑和失败案例，合并我提供的 AI 稿，导出到 Obsidian。

网页采集依赖可用的浏览器工具和已登录页面，只处理能正常看到的内容。Codex 负责理解评论、识别关键帧文字并写摘要。单独运行 Python 不会登录账号或调用大模型总结。

## 离线试用

使用 Python 3.9 或更高版本。在仓库外新建 UTF-8 文件 notes.json，以下为虚构示例。

~~~json
[{
  "url": "https://www.xiaohongshu.com/explore/example",
  "title": "阅读笔记如何备份",
  "folder": "阅读",
  "text": "每周备份笔记。",
  "comments": [
    {"id": "a", "author": "读者甲", "text": "只复制 Markdown 会丢图片吗？",
     "replies": [{"id": "b", "is_author": true, "author": "博主", "text": "要一起复制附件目录。", "highlight": true}]}
  ],
  "coverage": "仅提供一组问答",
  "insights": "博主提醒备份时保留附件目录。",
  "actions": "恢复一篇带图片的笔记并检查链接",
  "transcript": "演示了笔记导出流程。",
  "transcript_type": "小红书 AI 总结"
}]
~~~

在技能目录运行以下命令，路径换成自己的私有资料目录。

~~~sh
python organize.py ../notes.json --out ../archive
python -m unittest test_export
~~~

同一输出目录支持增量合并。保留 library.json 和 _assets，将最新时间戳目录整个复制到 Obsidian，从索引.md 开始阅读。每次快照都会复制附件，归档长视频前留意磁盘空间。旧批注留在原快照里，不自动同步到新快照。短链接与长链接需先解析为同一个笔记地址才能合并。

## 视频和音频

已有稿件可直接填入 transcript。导入本地文字稿无需安装额外依赖。以下命令各自生成一个新目录，随后将其中的 note.json 传给 organize.py。

~~~sh
python media.py --url https://www.xiaohongshu.com/explore/example --title 示例 --draft ../draft.txt --out ../draft-import
python -m pip install -r requirements-media.txt
python media.py --url https://www.xiaohongshu.com/explore/example --title 示例 --media ../demo.mp4 --model small --frames 8 --embed --out ../video-import
~~~

建议在 Python 3.12 独立环境安装媒体依赖。模型名会触发首次下载，也可提供本地 Faster Whisper 模型目录。省略 --embed 只保存生成的资料。仅处理有权保存的文件，勿将个人归档推送到公开仓库。
