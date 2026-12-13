# Whiteboard Video

A free Claude skill that turns your idea into a hand-drawn whiteboard video. You explain anything; Claude writes the
lines, draws one marker sketch per line, and every stroke draws itself on while a hand with a marker follows the tip,
like someone sketching it live. No drawing, no tablet, no camera.

Free and MIT licensed. No signup, no API key, no paid credits: the video renders on your own computer with
[HyperFrames](https://github.com/heygen-com/hyperframes) (open source). You need Claude Code, which runs on a Claude plan.

![Frames from the example video](examples/sky-blue/contact-sheet.jpg)

Example: [`examples/sky-blue/whiteboard.mp4`](examples/sky-blue/whiteboard.mp4), "Why is the sky blue?", 23 seconds,
vertical, with the free narration and word-synced captions. Its whole recipe is [`examples/sky-blue/plan.json`](examples/sky-blue/plan.json).

## Install (one paste)

Paste this into Claude Code:

```
https://github.com/joshpocock/whiteboard-video
Install this skill, run its doctor and its selftest, then make me a 30 second whiteboard video that explains how a rainbow forms.
```

Or by hand:

```
git clone https://github.com/joshpocock/whiteboard-video ~/.claude/skills/whiteboard-video
python ~/.claude/skills/whiteboard-video/scripts/wb.py doctor
```

Or as a plugin: `/plugin marketplace add joshpocock/whiteboard-video`, then `/plugin install whiteboard-video@whiteboard-video`.

Needs Python 3.9+, Node 22+ and ffmpeg. The doctor tells you what is missing. Optional: `pip install edge-tts` for the
free narration voice, `pip install faster-whisper` to time your own recording.

## How it works

1. Tell Claude what to explain (`/whiteboard-video how compound interest works`).
2. Claude writes short lines and shows them to you. Say yes or change them.
3. Claude draws one picture per line as SVG marker strokes in `plan.json` and checks it (`wb.py check`).
4. Optional voice: the free Edge voice (`wb.py voice`) or your own recording (`wb.py align`). Drawings start on the
   word they belong to and captions follow your voice.
5. `wb.py render` writes `whiteboard.mp4`. `wb.py sheet` gives you a contact sheet to review.

| Command | What it does |
|---|---|
| `wb.py doctor` | checks Python, Node, ffmpeg, HyperFrames, optional voice tools |
| `wb.py new <folder>` | starts a project from the example (`--wide` for 16:9) |
| `wb.py check <plan>` | validates paths, coordinates, labels and timing |
| `wb.py voice <plan>` | free narration + word timings (Edge voice, needs internet) |
| `wb.py align <plan> <audio>` | times your own recording, locally |
| `wb.py render <plan>` | builds the page and renders the MP4 |
| `wb.py sheet <video>` | contact sheet of frames |
| `wb.py selftest` | renders a 2 second board and proves ink and hand appear |

## Honest limits

- The drawings are simple marker sketches that Claude writes as vector paths: bold icons, diagrams, stick figures,
  arrows and labels. It will not draw a detailed portrait or a real person's face.
- The first render downloads a headless browser for HyperFrames (a few minutes, once). A 30 second video then
  renders in seconds to a few minutes depending on your computer (the 23 second example took 17 seconds on an 8-core machine).
- The Edge voice is a free online service from Microsoft; it can change or stop. Your own recording always works.

## Credits

Marker font: Permanent Marker by Font Diner (Apache 2.0). Hand image made for this project. Animation: GSAP. Rendering:
HyperFrames. Everything else MIT, (c) 2026 Josh Pocock. Free guide: https://strideaiacademy.com/r/whiteboard-video
