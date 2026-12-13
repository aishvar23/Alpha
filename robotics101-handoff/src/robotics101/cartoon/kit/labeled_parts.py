"""Kit ``labeled_parts``: a body with callouts that pop in on cue words; the highlighted part pulses."""

from __future__ import annotations

import math

import numpy as np
from manim import Circle, DashedLine, Line, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.bodies import body, fit
from robotics101.cartoon.kit.common import PALETTE, chip, content_box, idle_wave, register, staged, title, u
from robotics101.cartoon.sets import ink


def labeled_parts(t: float, ctx: dict, box) -> VGroup:
    p = ctx["params"]
    parts = p.get("parts") or []
    g = VGroup(PR_board(box))
    g.add(title(box, ctx.get("title"), t))
    cb = content_box(box, bool(ctx.get("title")))
    x0, y0, x1, y1 = cb
    w = x1 - x0
    bx = (x0 + w * 0.27, y0, x1 - w * 0.27, y1)                    # body in the middle ~46 %
    b = fit(body(p["body"], t), bx)
    g.add(b)
    reveal = staged(ctx, "revealOn", len(parts))
    hl = (ctx.get("cues", {}).get("highlightOn") or [None])[0]
    bcx = b.get_center()[0]
    # callouts go on the side of their anchor, ordered top to bottom so leader lines never cross
    pts = {pt["id"]: b.anchors[pt["anchor"]].get_center() for pt in parts}
    sides = {"L": [], "R": []}
    for i, pt in enumerate(parts):
        sides["L" if pts[pt["id"]][0] <= bcx else "R"].append(i)
    if parts and (not sides["L"] or not sides["R"]) and len(parts) > 2:     # balance a one-sided body
        allp = sorted(range(len(parts)), key=lambda i: pts[parts[i]["id"]][0])
        sides = {"L": allp[:len(allp) // 2], "R": allp[len(allp) // 2:]}
    for side, idx in sides.items():
        idx.sort(key=lambda i: -pts[parts[i]["id"]][1])
        for row, i in enumerate(idx):
            part = parts[i]
            k = u(t, reveal[i])
            if k <= 0:
                continue
            anchor = pts[part["id"]]
            left = side == "L"
            ly = y1 - (row + 0.5) * (y1 - y0) / max(len(idx), 1)
            cw = min(2.8, w * 0.24)
            lx = x0 + cw / 2 + 0.1 if left else x1 - cw / 2 - 0.1
            col = PALETTE[i % len(PALETTE)]
            c = chip(part["label"], cw, 0.7, col, 34, PR.pop(k))
            c.move_to([lx, ly, 0])
            edge = np.array([lx + (1 if left else -1) * cw / 2, ly, 0])
            end = edge + (anchor - edge) * min(1.0, k * 1.4)
            g.add(Line(edge, end, stroke_color=ink(), stroke_width=4))
            dot_r = 0.1 * (1 + 0.25 * math.sin(5 * t + i))
            g.add(Circle(dot_r, fill_color=col, fill_opacity=1, stroke_color=ink(), stroke_width=3).move_to(end))
            if part["id"] == p.get("highlight") and (hl is None or t >= hl):
                r = 0.35 + 0.12 * (0.5 + 0.5 * math.sin(6 * t))
                g.add(Circle(r, stroke_color="#EF476F", stroke_width=7).move_to(anchor))
            g.add(c)
    g.add(idle_wave(b.get_center(), t, "#FFD166", r0=0.3, r1=max(0.9, min(b.width, b.height) * 0.6)))   # A9: never a still hold
    return g


def PR_board(box):
    from robotics101.cartoon.visuals import board
    return board(box, "#FFFFFF")


register("labeled_parts", labeled_parts, ("revealOn", "highlightOn"))

__all__ = ["labeled_parts"]
