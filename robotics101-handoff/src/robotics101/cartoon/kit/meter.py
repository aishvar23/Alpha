"""Kit ``meter``: a gauge, bar, number readout or tiny line graph. The value glides to the next of ``values[]`` on each
``valueOn`` cue (then cycles); the threshold line blinks when the value is past it (or on ``thresholdOn``)."""

from __future__ import annotations

import math

import numpy as np
from manim import Arc, Circle, DashedLine, Line, Polygon, Rectangle, RoundedRectangle, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.common import PALETTE, content_box, label, outline, register, staged, title, u
from robotics101.cartoon.sets import ink

GLIDE = 0.9


def _pt(x, y):
    return np.array([x, y, 0.0])


def _value(t, times, vals):
    """Value at ``t``: before the first cue the first value; glides between values; after the last, a gentle idle
    wobble so a held reading still breathes."""
    if t <= times[0]:
        return vals[0]
    for i in range(1, len(vals)):
        if t < times[i]:
            return vals[i - 1]
        if t < times[i] + GLIDE:
            k = (t - times[i]) / GLIDE
            k = k * k * (3 - 2 * k)
            return vals[i - 1] + (vals[i] - vals[i - 1]) * k
    return vals[-1]


def meter(t: float, ctx: dict, box) -> VGroup:
    from robotics101.cartoon.visuals import board
    p = ctx["params"]
    vals = [float(v) for v in p["values"]]
    lo, hi = float(p.get("min", 0)), float(p.get("max", 100))
    unit = p.get("unit", "")
    thr = p.get("threshold")
    style = p["style"]
    g = VGroup(board(box, "#FFFFFF"), title(box, ctx.get("title"), t))
    x0, y0, x1, y1 = content_box(box, bool(ctx.get("title")))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    times = staged(ctx, "valueOn", len(vals))
    v = _value(t, times, vals) + (hi - lo) * 0.02 * math.sin(4.0 * t)
    v = min(hi, max(lo, v))
    f = (v - lo) / (hi - lo)
    over = thr is not None and ((v >= thr - 1e-9) if p.get("alertWhen") == "above" else (v <= thr + 1e-9))
    tcue = (ctx.get("cues", {}).get("thresholdOn") or [None])[0]
    blink = thr is not None and ((over and int(t * 3) % 2 == 0) or (tcue is not None and 0 <= t - tcue < 1.2 and int(t * 5) % 2 == 0))
    alert = "#EF476F" if over else "#06D6A0"
    txt = f"{v:.1f} {unit}".strip() if max(abs(lo), abs(hi)) <= 20 or any(x != int(x) for x in vals) else f"{v:.0f} {unit}".strip()
    cap = p.get("label")
    if style == "gauge":
        r = min((x1 - x0) / 2 - 0.4, (y1 - y0) - 0.9)
        c = _pt(cx, y0 + 0.9)
        g.add(Arc(r, 0, math.pi, arc_center=c, stroke_color="#DDDDDD", stroke_width=34))
        g.add(Arc(r, math.pi * (1 - f), math.pi * f, arc_center=c, stroke_color=alert, stroke_width=34))
        if thr is not None:
            a = math.pi * (1 - (thr - lo) / (hi - lo))
            col = "#EF476F" if blink else ink()
            g.add(Line(c + r * 0.78 * _pt(math.cos(a), math.sin(a)), c + r * 1.12 * _pt(math.cos(a), math.sin(a)),
                       stroke_color=col, stroke_width=9))
        a = math.pi * (1 - f)
        g.add(Line(c, c + r * 0.85 * _pt(math.cos(a), math.sin(a)), stroke_color=ink(), stroke_width=10))
        g.add(outline(Circle(0.2, fill_color="#FFD166", fill_opacity=1), 4).move_to(c))
        g.add(PR.txt(txt, 52).move_to(c + _pt(0, -0.55)))
    elif style == "bar":
        w, h = (x1 - x0) - 2.4, 1.1
        bx0 = cx - w / 2
        by = cy + (0.2 if cap else 0)
        g.add(outline(RoundedRectangle(width=w, height=h, corner_radius=0.25, fill_color="#EEEEEE", fill_opacity=1), 5)
              .move_to(_pt(cx, by)))
        fw = max(0.05, w * f)
        g.add(RoundedRectangle(width=fw, height=h - 0.14, corner_radius=0.2, fill_color=alert, fill_opacity=1,
                               stroke_width=0).move_to(_pt(bx0 + fw / 2, by)))
        if thr is not None:
            tx = bx0 + w * (thr - lo) / (hi - lo)
            g.add(Line(_pt(tx, by - h / 2 - 0.25), _pt(tx, by + h / 2 + 0.25),
                       stroke_color="#EF476F" if blink else ink(), stroke_width=9))
        g.add(PR.txt(txt, 56).move_to(_pt(cx, by - h / 2 - 0.85)))
    elif style == "readout":
        panel = outline(RoundedRectangle(width=min(8.0, x1 - x0 - 1), height=2.4, corner_radius=0.3,
                                         fill_color="#1F2937", fill_opacity=1), 6).move_to(_pt(cx, cy + 0.1))
        num = PR.txt(txt, 120, color=("#FF6B81" if over else "#6EF3B2"), font="Luckiest Guy", weight="NORMAL")
        num.scale(min(1.0, (panel.width - 0.8) / max(num.width, 0.01))).move_to(panel.get_center())
        g.add(panel, num)
        if thr is not None:
            g.add(PR.txt(f"stop at {thr:g} {unit}".strip(), 34, color="#EF476F" if blink else "#555555")
                  .move_to(_pt(cx, cy - 1.7)))
    else:                                                          # graph: line over time
        gx0, gx1, gy0, gy1 = x0 + 1.0, x1 - 0.6, y0 + 0.6, y1 - 0.2
        g.add(Line(_pt(gx0, gy0), _pt(gx0, gy1), stroke_color=ink(), stroke_width=5))
        g.add(Line(_pt(gx0, gy0), _pt(gx1, gy0), stroke_color=ink(), stroke_width=5))
        n = len(vals)
        xs = [gx0 + 0.3 + (gx1 - gx0 - 0.6) * i / max(1, n - 1) for i in range(n)]
        ys = [gy0 + 0.2 + (gy1 - gy0 - 0.4) * (val - lo) / (hi - lo) for val in vals]
        if thr is not None:
            ty = gy0 + 0.2 + (gy1 - gy0 - 0.4) * (thr - lo) / (hi - lo)
            g.add(DashedLine(_pt(gx0, ty), _pt(gx1, ty), stroke_color="#EF476F" if blink else "#999999",
                             stroke_width=6 if blink else 4))
        reach = _value(t, times, list(range(n)))                   # fractional index drawn so far
        pts = [_pt(xs[i], ys[i]) for i in range(n) if i <= reach]
        if reach < n - 1 and int(reach) + 1 < n:
            fr = reach - int(reach)
            a, b = _pt(xs[int(reach)], ys[int(reach)]), _pt(xs[int(reach) + 1], ys[int(reach) + 1])
            pts.append(a + (b - a) * fr)
        for a, b in zip(pts, pts[1:]):
            g.add(Line(a, b, stroke_color=PALETTE[3], stroke_width=9))
        for q in pts:
            g.add(outline(Circle(0.11, fill_color="#FFD166", fill_opacity=1), 3).move_to(q))
        g.add(PR.txt(txt, 44).move_to(_pt((gx0 + gx1) / 2, gy1 - 0.1)))
        if cap:
            g.add(PR.txt(cap, 30, color="#555555").move_to(_pt(gx0 + 0.9, gy0 - 0.3)))
        return g
    if cap:
        g.add(PR.txt(cap[:18], 34, color="#555555").move_to(_pt(cx, y1 - 0.15 if style != "bar" else cy + 1.2)))
    return g


register("meter", meter, ("valueOn", "thresholdOn"))

__all__ = ["meter"]
