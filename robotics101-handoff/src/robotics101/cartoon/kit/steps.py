"""Kit ``steps``: a numbered sequence of 2–6 panels that light up in order, each getting a check mark."""

from __future__ import annotations

import math

from manim import Circle, RoundedRectangle, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.common import PALETTE, arrow, check_mark, content_box, label, register, staged, title, u
from robotics101.cartoon.kit.icons import icon
from robotics101.cartoon.sets import ink


def steps(t: float, ctx: dict, box) -> VGroup:
    from robotics101.cartoon.visuals import board
    st = ctx["params"]["steps"]
    n = len(st)
    g = VGroup(board(box, "#FFFFFF"), title(box, ctx.get("title"), t))
    x0, y0, x1, y1 = content_box(box, bool(ctx.get("title")))
    gap = 0.45
    pw = min(3.2, (x1 - x0 - gap * (n - 1)) / n)
    ph = min(y1 - y0 - 0.2, pw * 1.25)
    tot = n * pw + (n - 1) * gap
    cy = (y0 + y1) / 2
    on = staged(ctx, "advanceOn", n)
    active = max([i for i in range(n) if t >= on[i]], default=-1)
    for i, s in enumerate(st):
        cx = (x0 + x1) / 2 - tot / 2 + pw / 2 + i * (pw + gap)
        lit = t >= on[i]
        k = u(t, on[i])
        col = PALETTE[i % len(PALETTE)] if lit else "#E8E8E8"
        sc = 1.0 + (0.06 * math.sin(6 * t) if i == active else 0.0)
        panel = RoundedRectangle(width=pw, height=ph, corner_radius=0.2, fill_color=col, fill_opacity=1,
                                 stroke_color=ink(), stroke_width=5).move_to([cx, cy, 0])
        num = VGroup(Circle(0.3, fill_color="#FFFFFF", fill_opacity=1, stroke_color=ink(), stroke_width=4),
                     PR.txt(str(i + 1), 30)).move_to([cx - pw / 2 + 0.38, cy + ph / 2 - 0.38, 0])
        grp = VGroup(panel, num)
        if s.get("icon"):
            grp.add(icon(s["icon"], t if lit else 0.0, min(1.1, pw * 0.42)).move_to([cx, cy + 0.2, 0]))
        lab = label(s["label"], 34)
        lab.scale(min(1.0, (pw - 0.3) / max(lab.width, 0.01)))
        grp.add(lab.move_to([cx, cy - ph / 2 + 0.45 if s.get("icon") else cy, 0]))
        if lit and i < active:
            grp.add(check_mark([cx + pw / 2 - 0.4, cy + ph / 2 - 0.4, 0], 0.25 * min(1, k * 2)))
        grp.scale(sc)
        if lit and k < 1:
            grp.scale(PR.pop(k) / max(PR.pop(1.0), 0.001))
        g.add(grp)
        if i < n - 1:
            ax = cx + pw / 2
            g.add(arrow([ax + 0.05, cy, 0], [ax + gap - 0.05, cy, 0], ink() if t >= on[i + 1] else "#BBBBBB", 5,
                        0.16))
    return g


register("steps", steps, ("advanceOn",))

__all__ = ["steps"]
