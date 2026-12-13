# plan.json format

```json
{
  "title": "Why is the sky blue?",
  "size": [1080, 1920],
  "background": "#FFFFFF",
  "board": [0, 0, 1080, 1920],
  "captions": true,
  "voice": "voice.mp3",
  "words": "words.json",
  "scenes": [
    {
      "say": "Why is the sky blue?",
      "camera": "push",
      "items": [
        {"type": "path", "d": "M 870 380 A 110 110 0 1 1 650 380 A 110 110 0 1 1 870 380", "fill": "gold", "width": 10},
        {"type": "text", "text": "BLUE?", "x": 500, "y": 1320, "size": 130, "color": "blue", "at": "blue"}
      ]
    }
  ]
}
```

## Top level

| Key | Default | Meaning |
|---|---|---|
| `size` | `[1080, 1920]` | video size in pixels |
| `board` | whole frame | `[x, y, w, h]` area the drawings live in (use a smaller box to leave room for something else) |
| `background` | `#FFFFFF` | page colour; `transparent` for a board you lay over other footage |
| `captions` | `true` | word-synced captions (only when `words` exists) |
| `captionY`, `captionSize`, `captionActive` | 80 % of height, 72, `#F5D90A` | caption position, size, spoken-word colour |
| `handWidth` | 42 % of board width | size of the marker hand; `"hand": false` hides it |
| `speed` | `1100` | drawing speed in board pixels per second |
| `wobble` | `1.6` | hand-drawn line wobble (0 = perfectly clean) |
| `voice`, `words` | none | written by `wb.py voice` or `wb.py align` |

## Scenes

| Key | Meaning |
|---|---|
| `say` | the narration line for this drawing (also used to time it) |
| `dur` | seconds, only used when there is no voice (default: reading pace) |
| `camera` | `still` (default), `push` (slow 4 % zoom in) or `pull` |
| `page` | optional page colour for this scene |
| `items` | the things to draw, in drawing order |

## Items

| type | keys | drawn as |
|---|---|---|
| `path` | `d` (SVG path data), `stroke` (colour), `width`, `fill` (optional), `at`, `draw` | the stroke draws on from its first point; a fill lands when the outline closes |
| `text` | `text`, `x`, `y` (baseline), `size`, `color`, `align` (`center`, `left`, `right`), `at` | hand-lettered marker caps written left to right |
| `image` | `src` (file next to plan.json), `x`, `y`, `w`, `h`, `at` | the picture is coloured in left to right |

`at` is a word from the scene's `say` line (the item starts as that word is spoken) or seconds from the
scene start. Items without `at` follow each other. `draw` forces a draw time in seconds.

Colours: `ink`, `grey`, `red`, `blue`, `gold`, `green`, `tan`, `yellow`, `white`, or any `#RRGGBB`.
