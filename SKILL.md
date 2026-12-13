---
name: whiteboard-video
description: Turn any idea or explanation into a hand-drawn whiteboard video, for free. Claude writes the script, draws one marker sketch per line as SVG, and the kit animates every stroke drawing itself on while a hand with a marker follows the tip, then renders an MP4 with HyperFrames on your own machine. Optional free narration (Edge voice) or your own recording, with word-synced captions. Use when someone says "whiteboard video", "whiteboard animation", "draw this out", "explain this with drawings", "doodle video", "hand-drawn explainer", "sketch video" or "make a faceless explainer".
---

# Whiteboard video

You explain anything; Claude draws it, stroke by stroke, like a hand sketching it live. No drawing skills,
no tablet, no camera, no paid tools.

The tools actually run: `scripts/wb.py` (standard-library Python) builds a HyperFrames page from a plan,
`scripts/board.js` draws each stroke on with the marker hand, and HyperFrames (free, open source) renders it.

```
python scripts/wb.py doctor                      # READY = Python, Node 22+, ffmpeg found
python scripts/wb.py new my-video                # my-video/plan.json from the example
python scripts/wb.py check my-video/plan.json    # validates paths, text, timing
python scripts/wb.py voice my-video/plan.json    # optional free narration + word timings (pip install edge-tts)
python scripts/wb.py align my-video/plan.json me.m4a   # or time your own recording (pip install faster-whisper)
python scripts/wb.py render my-video/plan.json   # my-video/whiteboard.mp4
python scripts/wb.py sheet my-video/whiteboard.mp4     # contact sheet to review
python scripts/wb.py selftest                    # 2 second board, proves ink and hand appear
```

## Steps

1. **Get the idea.** Ask what to explain, who it is for, the length (20 to 60 s is the sweet spot) and the
   shape: vertical 1080x1920 (Reels, Shorts, TikTok, the default) or wide 1920x1080 (`new --wide`).
2. **Write the script as short lines.** One idea per line, 6 to 14 words, spoken words only. The first line
   is the hook: a question or a surprising claim about the subject. Show the lines to the user and wait for a yes.
3. **Draw one picture per line.** Write `plan.json` (format in `references/plan-format.md`): each scene has
   its `say` line and `items` to draw. Draw with SVG path data on the board grid (1000 wide; 1778 tall on
   vertical, 563 on wide) following `references/drawing-guide.md`: one big subject per scene, outline first,
   then details, then a short hand-lettered label. Anchor key strokes to the spoken word with `"at": "word"`.
4. **Check.** `wb.py check plan.json`. Fix every ERROR; read the WARN lines.
5. **Voice (optional).** `wb.py voice` (free Microsoft Edge voice, needs internet) or `wb.py align` with the
   user's own recording. Either writes `words.json`, so each drawing starts on its line and captions follow
   the words. Without a voice, scenes are timed at a calm reading pace and the video is silent.
6. **Render and look.** `wb.py render`, then `wb.py sheet`. Look at the sheet: every scene finished before it
   cuts, labels readable at phone size, nothing drawn under the captions (bottom 22 %). Fix the plan, render again.
7. **Hand back** the MP4 path, the sheet, and the plan so the user can edit any line or drawing.

## Hard rules

- One clear drawing per spoken line. Big, centred, thick strokes (width 8 to 14). No tiny detail.
- Only draw what is true and on topic. No real people's likeness, no brand logos drawn from memory.
- Board text: hand-lettered caps, at most about 3 words a label, no long dashes.
- Nothing is uploaded anywhere. The render runs locally; the Edge voice is the only network call and only
  when the user asks for it.
- Never post or publish for the user.

## What to hand back

The video path, the contact sheet, the scene list with timings, and one question:
**"Want me to change any line or redraw any scene?"**
