"""Prepare one local recording or existing AI transcript for organize.py."""
import argparse
import json
import shutil
from pathlib import Path


def frames(path, output, limit):
    import av
    import numpy as np

    names = []
    previous = None
    sample = 0
    with av.open(str(path)) as container:
        if not container.streams.video:
            raise ValueError("No video stream")
        for frame in container.decode(video=0):
            if frame.time is None or frame.time < sample:
                continue
            sample = frame.time + 2
            thumb = frame.reformat(width=96, height=54, format="gray").to_ndarray().astype(float)
            if previous is not None and np.abs(thumb - previous).mean() < 12:
                continue
            name = f"frame-{len(names):03d}-{int(frame.time)}s.png"
            frame.to_image().save(output / name)
            names.append(name)
            previous = thumb
            if len(names) >= limit:
                break
    return names


def transcribe(path, model):
    from faster_whisper import WhisperModel
    engine = WhisperModel(model, device="cpu", compute_type="int8")
    segments, _ = engine.transcribe(str(path), vad_filter=True)
    lines = []
    for segment in segments:
        m, s = divmod(int(segment.start), 60)
        lines.append(f"[{m:02d}:{s:02d}] {segment.text.strip()}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--media", type=Path)
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--embed", action="store_true")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--draft", type=Path)
    source.add_argument("--model", help="Local model path or Faster Whisper model name")
    args = parser.parse_args()
    if (args.embed or args.frames or args.model) and not (args.media and args.media.is_file()):
        parser.error("Provide a local --media file")
    if args.frames < 0 or not (args.draft or args.model or args.frames or args.embed):
        parser.error("Choose --draft, --model, --embed or positive --frames")
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    row = dict(url=args.url, title=args.title, media=[])
    if args.draft:
        row.update(transcript=args.draft.read_text(encoding="utf-8-sig"), transcript_type="导入稿（未核对原音）")
    if args.model:
        row.update(transcript=transcribe(args.media, args.model), transcript_type="本地语音识别（待校对）")
    if args.embed:
        name = "recording" + args.media.suffix.lower()
        shutil.copyfile(args.media, out / name)
        row["media"].append(name)
    if args.frames:
        row["media"].extend(frames(args.media, out, args.frames))
    result = out / "note.json"
    result.write_text(json.dumps([row], ensure_ascii=False, indent=2), encoding="utf8")
    print(result)


if __name__ == "__main__":
    main()
