# How to draw for a whiteboard video

The board is a grid 1000 units wide (1778 tall on a vertical video, 563 on a wide one). x grows right, y grows
down. Keep important art between x 60 and 940. On vertical videos keep drawings between y 250 and 1350: the top
is covered by app buttons and the bottom 22 % holds the captions.

## The look

- Thick black marker: `width` 8 to 12 for outlines, 12 to 28 for one hero stroke (a question mark, an arrow).
- One big subject per scene, filling 60 to 80 % of the width. A viewer on a phone must read it in one second.
- Flat fills only, and few colours: the subject in one colour (`gold`, `blue`, `green`, `grey`), `red` for marks
  that point at something (a circle, an X, an arrow). Everything else stays black ink on white.
- A label of 1 to 3 words, hand-lettered caps, size 70 to 130. It names what the line says.

## Drawing order (this is what makes it feel live)

1. The main outline, as one continuous path where you can (the hand travels along it).
2. Inner details, small strokes.
3. Marks and arrows in red or blue.
4. The label, timed with `"at"` to the word it names.

Split a drawing into several `path` items when parts should appear on different words. Put several strokes in one
`d` with extra `M` moves when they belong together (the rays of a sun, the limbs of a stick figure).

## Shapes you can copy

```
circle at (cx, cy) radius r:     M cx+r cy A r r 0 1 1 cx-r cy A r r 0 1 1 cx+r cy
rectangle x,y w,h:               M x y L x+w y L x+w y+h L x y+h Z
arrow from (x1,y1) to (x2,y2):   M x1 y1 L x2 y2 M x2 y2 L (head) M x2 y2 L (head)
smooth wave:                     M 80 560 C 230 420 330 420 480 560 S 730 700 880 560
stick figure (head at 500,900):  head circle r 70, then M 500 970 L 500 1170 M 500 1030 L 415 1110 M 500 1030 L 585 1110 M 500 1170 L 435 1300 M 500 1170 L 565 1300
cloud:                           M 220 560 C 200 500 280 470 310 510 C 330 460 420 470 420 530 C 470 530 470 600 420 600 L 240 600 C 190 600 190 560 220 560 Z
light bulb (centre 500,600):     M 430 700 C 330 620 360 440 500 440 C 640 440 670 620 570 700 L 570 760 L 430 760 Z  then  M 440 800 L 560 800 M 450 840 L 550 840
house:                           M 300 900 L 300 650 L 500 480 L 700 650 L 700 900 Z  then door  M 460 900 L 460 780 L 540 780 L 540 900
bar chart (3 bars):              M 250 1000 L 250 820 L 350 820 L 350 1000 Z  M 450 1000 L 450 700 L 550 700 L 550 1000 Z  M 650 1000 L 650 560 L 750 560 L 750 1000 Z
```

Build anything else from lines (`L`), smooth curves (`C`, `S`, `Q`) and arcs (`A`). Simple, bold and readable beats
detailed. When a scene needs a real picture (a screenshot, a photo the user owns), use an `image` item and draw a
marker frame around it with a rectangle path.

## Check before rendering

- Every scene has something drawn on the word that matters.
- No label longer than about 3 words; nothing in the caption band.
- The last scene holds long enough to read (add `"dur"` or a short last line).
