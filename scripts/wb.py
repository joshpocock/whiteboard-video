#!/usr/bin/env python3
"""whiteboard-video: turn a plan (your idea, one drawing per line) into a hand-drawn whiteboard video.

Every stroke draws itself on while a hand with a marker follows the tip, like someone sketching it live.
Rendering is HyperFrames (free, open source, runs on your machine). Standard library only.

Commands:
  python wb.py doctor                         check Python, Node, ffmpeg and HyperFrames
  python wb.py new  <folder> [--wide]         start a project with an example plan.json
  python wb.py check <plan.json>              validate the plan (paths, coordinates, text, timing)
  python wb.py voice <plan.json> [--voice en-US-AriaNeural]
                                              free narration with the Edge voice (pip install edge-tts), writes voice.mp3 + words.json
  python wb.py align <plan.json> <your-voice.mp3>
                                              use your own recording; times it with faster-whisper (pip install faster-whisper)
  python wb.py build <plan.json> [--out DIR]  write the HyperFrames project (index.html + assets)
  python wb.py render <plan.json> [--out video.mp4] [--quality draft|looks|delivery] [--format mp4|mov|webm]
                                              build, then render the MP4 with HyperFrames
  python wb.py sheet <video.mp4> [--every 1.0]
                                              contact sheet of frames for review (ffmpeg)
  python wb.py selftest                       build and render a 2 second test board, prove ink and hand are on screen
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / "assets"
HAND = {"file": "hand.png", "natW": 584, "natH": 535, "tipX": 2, "tipY": 283}
COLORS = {"ink": "#151515", "grey": "#A3A3A3", "red": "#E0322B", "blue": "#2F6FDE", "gold": "#D9A521",
          "green": "#2FA35B", "tan": "#DCD1BE", "white": "#FFFFFF", "yellow": "#F5D90A"}
PATH_RE = re.compile(r"^[MmLlHhVvCcSsQqTtAaZz0-9eE\s,.\-+]+$")
WORD_RE = re.compile(r"[a-z0-9']+")


def die(msg: str) -> None:
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(2)


def norm(s: str) -> list[str]:
    return WORD_RE.findall(s.lower().replace("’", "'"))


def color(c, default="ink"):
    c = c or default
    return COLORS.get(c, c)


# ---------------------------------------------------------------- plan loading and checking

def load(plan_path: Path) -> dict:
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        die(f"cannot read {plan_path}: {e}")
    plan.setdefault("title", plan_path.parent.name)
    plan.setdefault("size", [1080, 1920])
    plan.setdefault("fps", 30)
    plan.setdefault("background", "#FFFFFF")
    w, h = plan["size"]
    plan.setdefault("board", [0, 0, w, h])
    bw, bh = plan["board"][2], plan["board"][3]
    plan["view"] = [1000, round(1000 * bh / bw)]
    plan.setdefault("hand", True)
    plan.setdefault("handWidth", round(bw * 0.42))
    plan.setdefault("speed", 1100)
    plan.setdefault("captions", True)
    plan.setdefault("wobble", 1.6)
    plan.setdefault("scenes", [])
    return plan


def check(plan: dict) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    vw, vh = plan["view"]
    if not plan["scenes"]:
        errs.append("plan has no scenes")
    for si, sc in enumerate(plan["scenes"]):
        tag = f"scene {si + 1}"
        if not sc.get("say") and not sc.get("dur"):
            errs.append(f"{tag}: needs 'say' (the narration line) or 'dur' (seconds)")
        items = sc.get("items") or []
        if not items:
            errs.append(f"{tag}: no items to draw")
        for ii, it in enumerate(items):
            t = it.get("type", "path")
            where = f"{tag} item {ii + 1}"
            if t == "path":
                d = it.get("d", "")
                if not d or not PATH_RE.match(d):
                    errs.append(f"{where}: 'd' must be SVG path data (M, L, C, Q, A, Z and numbers)")
                    continue
                nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", d)]
                if nums and (min(nums) < -0.1 * vh or max(nums) > 1.1 * max(vw, vh)):
                    warns.append(f"{where}: coordinates run outside the {vw}x{vh} board")
                if len(d) > 4000:
                    warns.append(f"{where}: very long path, split it into a few strokes")
            elif t == "text":
                txt = it.get("text", "")
                if not txt:
                    errs.append(f"{where}: text item without 'text'")
                if len(txt) > 28:
                    warns.append(f"{where}: '{txt[:20]}...' is long for one hand-lettered line (keep to about 3 words)")
                if "—" in txt or "–" in txt:
                    errs.append(f"{where}: no long dashes in board text")
                for k in ("x", "y"):
                    if k not in it:
                        errs.append(f"{where}: text needs '{k}'")
            elif t == "image":
                for k in ("src", "x", "y", "w", "h"):
                    if k not in it:
                        errs.append(f"{where}: image needs '{k}'")
            else:
                errs.append(f"{where}: unknown type '{t}' (path, text or image)")
            at = it.get("at")
            if isinstance(at, str) and sc.get("say") and not set(norm(at)) <= set(norm(sc["say"])):
                warns.append(f"{where}: at '{at}' is not a word in this scene's line, so it starts in order")
    return errs, warns


# ---------------------------------------------------------------- timing

def load_words(plan: dict, base: Path):
    wf = plan.get("words")
    if not wf:
        return None
    p = (base / wf)
    if not p.exists():
        die(f"words file {p} not found (run voice or align first, or remove 'words')")
    return json.loads(p.read_text(encoding="utf-8"))


def schedule(plan: dict, words) -> float:
    """Sets start/end/drawUntil on every scene and resolves string 'at' anchors. Returns the total length."""
    t = 0.0
    wi = 0
    flat = [dict(w=norm(w["word"])[0] if norm(w["word"]) else "", s=w["start"], e=w["end"]) for w in (words or [])]
    for si, sc in enumerate(plan["scenes"]):
        toks = norm(sc.get("say", ""))
        sc["_words"] = []
        if flat and toks:
            # find this line's first word from the current position
            j = wi
            while j < len(flat) and flat[j]["w"] != toks[0]:
                j += 1
            if j >= len(flat):
                j = wi
            span = flat[j:j + len(toks)]
            sc["_words"] = span
            wi = j + len(toks)
            sc["start"] = t if si == 0 else max(t, round(span[0]["s"] - 0.12, 3))
            sc["_spoken_end"] = span[-1]["e"] if span else sc["start"] + 2
        else:
            sc["start"] = t
            dur = sc.get("dur") or max(2.2, len(toks) / 2.5 + 0.6)
            sc["_spoken_end"] = sc["start"] + dur
        if si > 0:
            plan["scenes"][si - 1]["end"] = sc["start"]
        t = sc["start"] + 0.01 if sc["_words"] else sc["_spoken_end"]
    last = plan["scenes"][-1]
    total = max(last["_spoken_end"] + 1.4, last["start"] + (last.get("dur") or 1.5))
    if plan.get("_voice_len"):
        total = max(total, plan["_voice_len"] + 0.3)
    last["end"] = total
    for sc in plan["scenes"]:
        sc["drawUntil"] = min(sc["end"] - 0.2, max(sc["_spoken_end"], sc["start"] + 1.0))
        for it in sc.get("items", []):
            at = it.get("at")
            if isinstance(at, str):
                toks = norm(at)
                hit = None
                if sc["_words"]:
                    for k in range(len(sc["_words"])):
                        if [w["w"] for w in sc["_words"][k:k + len(toks)]] == toks:
                            hit = sc["_words"][k]["s"] - sc["start"] - 0.1
                            break
                else:
                    say = norm(sc.get("say", ""))
                    for k in range(len(say)):
                        if say[k:k + len(toks)] == toks:
                            hit = (k / max(1, len(say))) * (sc["end"] - sc["start"]) * 0.9
                            break
                it["_at"] = max(0.0, hit) if hit is not None else None
            elif isinstance(at, (int, float)):
                it["_at"] = float(at)
            else:
                it["_at"] = None
    return round(total, 3)


def caption_units(plan: dict) -> list[dict]:
    units = []
    for sc in plan["scenes"]:
        ws = sc.get("_words") or []
        i = 0
        while i < len(ws):
            grp = ws[i:i + 3]
            # break early after punctuation-free short words is fine; keep units 1-3 words
            units.append(dict(words=[dict(s=round(w["s"], 3)) for w in grp], s=grp[0]["s"], end=grp[-1]["e"], i=i, sc=sc))
            i += 3
    for k, u in enumerate(units):
        nxt = units[k + 1]["s"] if k + 1 < len(units) else u["end"] + 0.4
        u["end"] = round(max(u["end"], min(nxt, u["end"] + 0.5)), 3)
    return units


# ---------------------------------------------------------------- build

def svg_item(it: dict, si: int, ii: int, base: Path, out: Path) -> str:
    t = it.get("type", "path")
    iid = f"it-{si}-{ii}"
    if t == "path":
        fill = color(it["fill"], None) if it.get("fill") else "none"
        fo = ' fill-opacity="0"' if it.get("fill") else ""
        return (f'<path id="{iid}" d="{html.escape(it["d"])}" fill="{fill}"{fo} stroke="{color(it.get("stroke"))}" '
                f'stroke-width="{it.get("width", 8)}" stroke-linecap="round" stroke-linejoin="round" filter="url(#wob)"/>')
    clip = f'<clipPath id="cp-{si}-{ii}"><rect id="clip-{si}-{ii}" x="{{x}}" y="{{y}}" width="0" height="{{h}}"/></clipPath>'
    if t == "text":
        size = it.get("size", 90)
        anchor = {"left": "start", "right": "end"}.get(it.get("align", "center"), "middle")
        x, y = it["x"], it["y"]
        approx_w = size * 0.62 * len(it["text"])
        x0 = x - approx_w / 2 if anchor == "middle" else (x - approx_w if anchor == "end" else x)
        c = clip.format(x=round(x0 - 30), y=round(y - size * 1.1), h=round(size * 1.6))
        return (f'{c}<text id="{iid}" x="{x}" y="{y}" text-anchor="{anchor}" font-family="WBMarker" font-size="{size}" '
                f'fill="{color(it.get("color"))}" clip-path="url(#cp-{si}-{ii})">{html.escape(it["text"])}</text>')
    # image: copy next to the page, wipe it on
    src = (base / it["src"]).resolve()
    if not src.exists():
        die(f"image {src} not found")
    dst = out / "assets" / f"img-{si}-{ii}{src.suffix.lower()}"
    shutil.copyfile(src, dst)
    c = clip.format(x=it["x"] - 20, y=it["y"] - 20, h=it["h"] + 40)
    return (f'{c}<g id="{iid}" clip-path="url(#cp-{si}-{ii})"><image href="assets/{dst.name}" x="{it["x"]}" y="{it["y"]}" '
            f'width="{it["w"]}" height="{it["h"]}" preserveAspectRatio="xMidYMid slice"/></g>')


def build(plan_path: Path, out: Path | None = None) -> Path:
    plan = load(plan_path)
    errs, warns = check(plan)
    for w in warns:
        print("WARN: " + w)
    if errs:
        for e in errs:
            print("ERROR: " + e)
        die("fix the plan first")
    base = plan_path.parent
    out = out or base / "build"
    (out / "assets").mkdir(parents=True, exist_ok=True)
    words = load_words(plan, base)
    voice = plan.get("voice")
    if voice:
        vp = base / voice
        if not vp.exists():
            die(f"voice file {vp} not found")
        shutil.copyfile(vp, out / "assets" / ("voice" + vp.suffix.lower()))
        plan["_voice_len"] = probe_len(vp)
    total = schedule(plan, words)
    shutil.copyfile(ASSETS / HAND["file"], out / "assets" / HAND["file"])
    shutil.copyfile(ASSETS / "fonts" / "PermanentMarker-Regular.ttf", out / "assets" / "PermanentMarker-Regular.ttf")
    shutil.copyfile(HERE / "board.js", out / "assets" / "board.js")
    W, H = plan["size"]
    bx, by, bw, bh = plan["board"]
    vw, vh = plan["view"]
    bg = plan["background"]
    scenes_html = []
    for si, sc in enumerate(plan["scenes"]):
        items = "".join(svg_item(it, si, ii, base, out) for ii, it in enumerate(sc.get("items", [])))
        page = color(sc.get("page"), None) if sc.get("page") else None
        page_div = f'<div class="page" style="background:{page}"></div>' if page else ""
        hand = (f'<img id="hand-{si}" class="hand" src="assets/{HAND["file"]}" style="width:{plan["handWidth"]}px" alt="">'
                if plan["hand"] else f'<div id="hand-{si}" class="hand"></div>')
        scenes_html.append(
            f'<div id="scene-{si}" class="clip scene" data-start="{sc["start"]:.3f}" data-duration="{sc["end"] - sc["start"]:.3f}" '
            f'data-track-index="{1 + si % 2}">{page_div}<div id="cam-{si}" class="cam">'
            f'<svg id="svg-{si}" viewBox="0 0 {vw} {vh}" width="{bw}" height="{bh}">{items}</svg>{hand}</div></div>')
    caps = []
    units = caption_units(plan) if plan["captions"] and words else []
    for ui, u in enumerate(units):
        toks = words or []
        spans = " ".join(
            f'<span id="cw-{ui}-{wi}">{html.escape(_raw_word(toks, w["s"]))}</span>' for wi, w in enumerate(u["words"]))
        caps.append(f'<div id="cap-{ui}" class="clip cap" data-start="{u["s"]:.3f}" data-duration="{u["end"] - u["s"]:.3f}" '
                    f'data-track-index="9">{spans}</div>')
    audio = ""
    if voice:
        audio = (f'<audio id="voice" src="assets/voice{Path(voice).suffix.lower()}" data-start="0" '
                 f'data-duration="{total:.3f}" data-track-index="20" data-volume="1"></audio>')
    wb = dict(id="main", fps=plan["fps"], duration=total, travel=0.12, speed=plan["speed"],
              board=dict(w=bw, h=bh), view=dict(w=vw, h=vh),
              hand=dict(width=plan["handWidth"], natW=HAND["natW"], tipX=HAND["tipX"], tipY=HAND["tipY"]),
              captionInk="#FFFFFF", captionActive=plan.get("captionActive", "#F5D90A"),
              scenes=[dict(start=sc["start"], end=sc["end"], drawUntil=sc["drawUntil"], camera=sc.get("camera", "still"),
                           items=[dict(type=it.get("type", "path"), draw=it.get("draw"), at=it.get("_at"), fill=bool(it.get("fill")),
                                       text=it.get("text")) for it in sc.get("items", [])])
                      for sc in plan["scenes"]],
              captions=[dict(words=u["words"], end=u["end"]) for u in units])
    cap_y = plan.get("captionY", round(H * 0.80))
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width={W}, height={H}">
<title>{html.escape(plan["title"])}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "WBMarker"; src: url("assets/PermanentMarker-Regular.ttf") format("truetype"); }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: {bg}; }}
#main {{ position: relative; width: 100%; height: 100%; overflow: hidden; background: {bg}; }}
.scene {{ position: absolute; inset: 0; }}
.page {{ position: absolute; left: {bx}px; top: {by}px; width: {bw}px; height: {bh}px; }}
.cam {{ position: absolute; left: {bx}px; top: {by}px; width: {bw}px; height: {bh}px; transform-origin: 50% 50%; }}
.cam svg {{ position: absolute; left: 0; top: 0; overflow: visible; }}
.hand {{ position: absolute; left: 0; top: 0; }}
.cap {{ position: absolute; left: 40px; right: 40px; top: {cap_y}px; text-align: center; font: 400 {plan.get("captionSize", 72)}px/1.1 "WBMarker";
       color: #FFFFFF; paint-order: stroke fill; -webkit-text-stroke: 14px #111111; }}
</style></head>
<body>
<div id="main" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="{W}" data-height="{H}" data-fps="{plan["fps"]}">
<svg width="0" height="0" style="position:absolute"><defs><filter id="wob" x="-5%" y="-5%" width="110%" height="110%">
<feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" result="n"/>
<feDisplacementMap in="SourceGraphic" in2="n" scale="{plan["wobble"]}" xChannelSelector="R" yChannelSelector="G"/></filter></defs></svg>
{"".join(scenes_html)}
{"".join(caps)}
{audio}
</div>
<script>window.WB = {json.dumps(wb)};</script>
<script src="assets/board.js"></script>
</body></html>
"""
    (out / "index.html").write_text(doc, encoding="utf-8")
    (out / "schedule.json").write_text(json.dumps(wb, indent=1), encoding="utf-8")
    print(f"built {out / 'index.html'}  ({len(plan['scenes'])} scenes, {total:.2f} s)")
    return out


def _raw_word(words, s):
    for w in words:
        if abs(w["start"] - s) < 1e-3:
            return w["word"]
    return ""


# ---------------------------------------------------------------- voice and timing helpers

def probe_len(p: Path) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True, check=True)
        return float(r.stdout.strip())
    except Exception:  # noqa: BLE001
        return 0.0


def cmd_voice(plan_path: Path, voice: str) -> None:
    try:
        import asyncio
        import edge_tts  # type: ignore
    except ImportError:
        die("the free voice needs edge-tts: pip install edge-tts (or record your own and run align)")
    plan = load(plan_path)
    text = " ".join(sc.get("say", "") for sc in plan["scenes"]).strip()
    base = plan_path.parent

    async def run():
        c = edge_tts.Communicate(text, voice, boundary="WordBoundary")
        words = []
        with open(base / "voice.mp3", "wb") as fh:
            async for ch in c.stream():
                if ch["type"] == "audio":
                    fh.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    s = ch["offset"] / 1e7
                    words.append(dict(word=ch["text"], start=round(s, 3), end=round(s + ch["duration"] / 1e7, 3)))
        return words

    last = None
    for _ in range(3):
        try:
            words = asyncio.run(run())
            break
        except Exception as e:  # noqa: BLE001
            last = e
    else:
        die(f"the Edge voice did not answer ({last}); try --voice en-US-AriaNeural or record your own and run align")
    (base / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    _point_plan(plan_path, "voice.mp3")
    print(f"voice.mp3 + words.json written ({len(words)} words, {words[-1]['end'] if words else 0:.1f} s)")


def cmd_align(plan_path: Path, audio: Path) -> None:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        die("timing your own recording needs faster-whisper: pip install faster-whisper")
    base = plan_path.parent
    model = WhisperModel("small.en", device="auto", compute_type="int8")
    segs, _ = model.transcribe(str(audio), word_timestamps=True)
    words = [dict(word=w.word.strip(), start=round(w.start, 3), end=round(w.end, 3)) for s in segs for w in (s.words or [])]
    dst = base / ("voice" + audio.suffix.lower())
    if audio.resolve() != dst.resolve():
        shutil.copyfile(audio, dst)
    (base / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    _point_plan(plan_path, dst.name)
    print(f"{dst.name} + words.json written ({len(words)} words)")


def _point_plan(plan_path: Path, voice_name: str) -> None:
    raw = json.loads(plan_path.read_text(encoding="utf-8"))
    raw["voice"], raw["words"] = voice_name, "words.json"
    plan_path.write_text(json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- render and review

def hyperframes_cmd() -> list[str]:
    local = shutil.which("hyperframes")
    if local:
        return [local]
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        die("Node.js is missing (npx not found). Install Node 22 or newer from nodejs.org")
    return [npx, "--yes", "hyperframes@latest"]


def cmd_render(plan_path: Path, out_mp4: Path | None, quality: str, fmt: str = "mp4") -> Path:
    proj = build(plan_path)
    out_mp4 = (out_mp4 or plan_path.parent / f"whiteboard.{fmt}").resolve()
    cmd = hyperframes_cmd() + ["render", "--quality", quality, "--format", fmt, "--output", str(out_mp4)]
    print("rendering with HyperFrames (first run downloads a headless browser, a few minutes)...")
    r = subprocess.run(cmd, cwd=proj)
    if r.returncode != 0 or not out_mp4.exists():
        die("render failed; run `python wb.py doctor` and read the HyperFrames output above")
    print(f"RENDERED {out_mp4}")
    return out_mp4


def cmd_sheet(video: Path, every: float) -> Path:
    out = video.with_suffix(".sheet.jpg")
    vf = f"fps=1/{every},scale=270:-2,tile=6x4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", vf, "-frames:v", "1", str(out)], check=True)
    print(f"SHEET {out}")
    return out


def cmd_doctor() -> bool:
    ok = True
    print(f"python   {sys.version.split()[0]}  {'ok' if sys.version_info >= (3, 9) else 'needs 3.9+'}")
    ok &= sys.version_info >= (3, 9)
    node = shutil.which("node")
    if node:
        v = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
        major = int(v.lstrip("v").split(".")[0] or 0)
        print(f"node     {v}  {'ok' if major >= 22 else 'needs 22 or newer (nodejs.org)'}")
        ok &= major >= 22
    else:
        print("node     MISSING  install Node 22+ from nodejs.org")
        ok = False
    for tool in ("ffmpeg", "ffprobe"):
        p = shutil.which(tool)
        print(f"{tool:8} {'ok' if p else 'MISSING  install ffmpeg (winget install ffmpeg / brew install ffmpeg)'}")
        ok &= bool(p)
    for mod, why in (("edge_tts", "optional: free narration (pip install edge-tts)"),
                     ("faster_whisper", "optional: time your own recording (pip install faster-whisper)")):
        try:
            __import__(mod)
            print(f"{mod:14} ok")
        except ImportError:
            print(f"{mod:14} not installed, {why}")
    print("READY" if ok else "NOT READY: fix the MISSING lines above")
    return ok


SELFTEST_PLAN = {
    "title": "selftest", "size": [540, 960], "captions": False,
    "scenes": [{"say": "selftest", "dur": 2.0, "items": [
        {"type": "path", "d": "M 300 500 L 700 500 L 700 900 L 300 900 Z", "width": 14},
        {"type": "path", "d": "M 300 500 L 500 330 L 700 500", "width": 14},
        {"type": "text", "text": "HELLO", "x": 500, "y": 1150, "size": 150}]}]}


def gray_frame(video: Path, t: float, w=270, h=480) -> bytes:
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf", f"scale={w}:{h}",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True)
    return r.stdout


def cmd_selftest() -> bool:
    tmp = Path(tempfile.mkdtemp(prefix="wb-selftest-"))
    plan = tmp / "plan.json"
    plan.write_text(json.dumps(SELFTEST_PLAN), encoding="utf-8")
    mp4 = cmd_render(plan, tmp / "selftest.mp4", "draft")
    early, mid, end = (gray_frame(mp4, t) for t in (0.0, 0.6, 1.9))
    ink = lambda b: sum(1 for v in b if v < 80) / len(b)  # noqa: E731
    skin = lambda b: sum(1 for v in b if 80 <= v < 230) / len(b)  # noqa: E731
    print(f"dark pixels  t=0.0 {ink(early):.4f}  t=0.6 {ink(mid):.4f}  t=1.9 {ink(end):.4f}")
    print(f"hand pixels  t=0.6 {skin(mid):.4f}")
    passed = ink(end) > ink(early) and ink(end) > 0.01 and skin(mid) > 0.01
    shutil.copyfile(mp4, Path.cwd() / "wb-selftest.mp4")
    print(("SELFTEST PASS" if passed else "SELFTEST FAIL") + f"  video: {Path.cwd() / 'wb-selftest.mp4'}")
    return passed


EXAMPLE = ROOT / "examples" / "sky-blue" / "plan.json"


def cmd_new(folder: Path, wide: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    plan = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    for k in ("voice", "words"):
        plan.pop(k, None)
    if wide:
        plan["size"] = [1920, 1080]
        plan["note"] = "wide board: art coordinates are 1000 x 563, redraw the example art to fit"
    (folder / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    print(f"started {folder / 'plan.json'} (edit the scenes, then: python wb.py check {folder / 'plan.json'})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="wb.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check the tools")
    p = sub.add_parser("new", help="start a project")
    p.add_argument("folder")
    p.add_argument("--wide", action="store_true", help="16:9 instead of 9:16")
    p = sub.add_parser("check", help="validate a plan")
    p.add_argument("plan")
    p = sub.add_parser("voice", help="free Edge narration + word timings")
    p.add_argument("plan")
    p.add_argument("--voice", default="en-US-AriaNeural")
    p = sub.add_parser("align", help="time your own recording")
    p.add_argument("plan")
    p.add_argument("audio")
    p = sub.add_parser("build", help="write the HyperFrames project")
    p.add_argument("plan")
    p.add_argument("--out")
    p = sub.add_parser("render", help="build and render the MP4")
    p.add_argument("plan")
    p.add_argument("--out")
    p.add_argument("--quality", default="looks", choices=["draft", "looks", "delivery"])
    p.add_argument("--format", default="mp4", choices=["mp4", "mov", "webm"],
                   help="mov/webm keep transparency when background is transparent (to lay the board over other footage)")
    p = sub.add_parser("sheet", help="contact sheet of a video")
    p.add_argument("video")
    p.add_argument("--every", type=float, default=1.0)
    sub.add_parser("selftest", help="render a 2 s test board and check it")
    a = ap.parse_args(argv)
    if a.cmd == "doctor":
        return 0 if cmd_doctor() else 1
    if a.cmd == "new":
        cmd_new(Path(a.folder), a.wide)
    elif a.cmd == "check":
        plan = load(Path(a.plan))
        errs, warns = check(plan)
        for w in warns:
            print("WARN: " + w)
        for e in errs:
            print("ERROR: " + e)
        if errs:
            return 1
        words = load_words(plan, Path(a.plan).parent)
        total = schedule(plan, words)
        for i, sc in enumerate(plan["scenes"]):
            print(f"scene {i + 1:2}  {sc['start']:6.2f} to {sc['end']:6.2f}  {len(sc.get('items', []))} items  {sc.get('say', '')[:60]}")
        print(f"PLAN OK  {len(plan['scenes'])} scenes, {total:.1f} s")
    elif a.cmd == "voice":
        cmd_voice(Path(a.plan), a.voice)
    elif a.cmd == "align":
        cmd_align(Path(a.plan), Path(a.audio))
    elif a.cmd == "build":
        build(Path(a.plan), Path(a.out) if a.out else None)
    elif a.cmd == "render":
        cmd_render(Path(a.plan), Path(a.out) if a.out else None, a.quality, a.format)
    elif a.cmd == "sheet":
        cmd_sheet(Path(a.video), a.every)
    elif a.cmd == "selftest":
        return 0 if cmd_selftest() else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
