/* whiteboard-video runtime. Reads window.WB (written by wb.py build) and builds ONE paused GSAP
   timeline in which every stroke draws on (stroke-dashoffset) while the marker hand follows its tip.
   Deterministic: all geometry is measured once at load, nothing reads the clock. */
(function () {
  const WB = window.WB;
  const tl = gsap.timeline({ paused: true });
  const NS = "http://www.w3.org/2000/svg";

  function handPose(hand, s, x, y) {
    return { x: x * s.k - WB.hand.tipX * s.hs, y: y * s.k - WB.hand.tipY * s.hs };
  }

  function buildScene(sc, si) {
    const root = document.getElementById("cam-" + si);
    const svg = document.getElementById("svg-" + si);
    const hand = document.getElementById("hand-" + si);
    const k = WB.board.w / WB.view.w;              // svg unit -> board px
    const hs = WB.hand.width / WB.hand.natW;       // hand image scale
    const s = { k: k, hs: hs };
    const off = { x: WB.view.w * 1.05, y: WB.view.h * 1.02 };
    let pos = { x: off.x, y: off.y };
    let t = sc.start + 0.05;                        // first stroke starts here
    const travel = WB.travel;
    tl.set(hand, handPose(hand, s, off.x, off.y), sc.start);

    // measure every item first so the scene can be compressed to fit its slot
    const items = sc.items.map(function (it, ii) {
      const el = document.getElementById("it-" + si + "-" + ii);
      const m = { it: it, el: el };
      if (it.type === "path") {
        m.len = el.getTotalLength();
        // one dash as long as the path, a gap longer than the path plus the round cap: offset len + cap hides it fully
        m.cap = (parseFloat(el.getAttribute("stroke-width")) || 8) + 4;
        el.setAttribute("stroke-dasharray", m.len + " " + (m.len + 2 * m.cap + 10));
        el.setAttribute("stroke-dashoffset", m.len + m.cap);
        m.dur = it.draw != null ? it.draw : Math.min(2.4, Math.max(0.16, (m.len * k) / WB.speed));
      } else {
        const bb = (it.type === "text" ? el : el.querySelector("image")).getBBox();
        m.bb = bb;
        m.dur = it.draw != null ? it.draw : Math.min(2.0, Math.max(0.35, (bb.width * k) / (WB.speed * 0.8)));
      }
      return m;
    });
    const need = items.reduce(function (a, m) { return a + m.dur + travel; }, 0);
    const room = Math.max(0.4, (sc.drawUntil - sc.start) - 0.1);
    const squeeze = need > room ? room / need : 1;

    items.forEach(function (m, ii) {
      const it = m.it;
      const d = m.dur * squeeze;
      if (it.at != null) t = Math.max(t, sc.start + it.at);
      let start, pts = [];
      if (it.type === "path") {
        const n = Math.max(2, Math.ceil(d * WB.fps));
        for (let i = 0; i <= n; i++) {
          const p = m.el.getPointAtLength((m.len * i) / n);
          pts.push({ x: p.x, y: p.y });
        }
        start = pts[0];
      } else {
        const bb = m.bb, n = Math.max(3, Math.ceil(d * WB.fps));
        const base = it.type === "text" ? bb.y + bb.height * 0.78 : bb.y + bb.height * 0.5;
        for (let i = 0; i <= n; i++) {
          const f = i / n;
          const wig = it.type === "text" ? Math.sin(f * Math.PI * 2 * Math.max(2, (it.text || "").length)) * bb.height * 0.18
                                         : Math.sin(f * Math.PI * 10) * bb.height * 0.35;
          pts.push({ x: bb.x + bb.width * f, y: base + wig });
        }
        start = pts[0];
      }
      // travel to the stroke start
      const tr = ii === 0 ? Math.min(0.3, travel * 1.6) : travel * squeeze;
      tl.to(hand, Object.assign({ duration: Math.max(0.04, tr), ease: "power1.inOut" }, handPose(hand, s, start.x, start.y)), t);
      t += tr;
      // the draw itself
      if (it.type === "path") {
        tl.fromTo(m.el, { strokeDashoffset: m.len + m.cap }, { strokeDashoffset: 0, duration: d, ease: "none", immediateRender: true }, t);
        if (it.fill) tl.set(m.el, { attr: { "fill-opacity": 1 } }, t + d);
      } else {
        const rect = document.getElementById("clip-" + si + "-" + ii);
        tl.fromTo(rect, { attr: { width: 0 } }, { attr: { width: m.bb.width + 40 }, duration: d, ease: "none", immediateRender: true }, t);
      }
      const kf = pts.slice(1).map(function (p) { return Object.assign({ duration: d / (pts.length - 1), ease: "none" }, handPose(hand, s, p.x, p.y)); });
      tl.to(hand, { keyframes: kf }, t);
      t += d;
      pos = pts[pts.length - 1];
    });
    // hand leaves the page once the scene is drawn
    tl.to(hand, Object.assign({ duration: 0.45, ease: "power2.in" }, handPose(hand, s, off.x + 200, off.y + 300)), Math.max(t + 0.08, sc.start + 0.1));
    if (sc.camera === "push") {
      tl.fromTo(root, { scale: 1 }, { scale: 1.04, duration: sc.end - sc.start, ease: "none" }, sc.start);
    } else if (sc.camera === "pull") {
      tl.fromTo(root, { scale: 1.04 }, { scale: 1, duration: sc.end - sc.start, ease: "none" }, sc.start);
    }
  }

  function buildCaptions() {
    (WB.captions || []).forEach(function (u, ui) {
      u.words.forEach(function (w, wi) {
        const sel = "#cw-" + ui + "-" + wi;
        tl.set(sel, { color: WB.captionActive }, w.s);
        tl.set(sel, { color: WB.captionInk }, wi + 1 < u.words.length ? u.words[wi + 1].s : u.end);
      });
    });
  }

  document.fonts.load('80px "WBMarker"').then(function () {
    WB.scenes.forEach(buildScene);
    buildCaptions();
    tl.set({}, {}, WB.duration - 0.001);
    window.__timelines[WB.id] = tl;
  });
})();
