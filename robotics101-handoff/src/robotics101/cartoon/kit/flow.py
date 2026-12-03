"""Kit ``flow``: boxes/icons linked by arrows (chain, cycle or branch); a dot travels along the arrows and the active
node pulses (advances on each ``activeOn`` cue, then keeps cycling)."""

from __future__ import annotations

import math

import numpy as np
from manim import Circle, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.common import PALETTE, arrow, chip, content_box, register, staged, title, u
from robotics101.cartoon.kit.icons import icon
from robotics101.cartoon.sets import ink


def _edges(p):
    out = []
    for e in p["edges"]:
        out.append((e[0], e[1], None) if isinstance(e, list) else (e["from"], e["to"], e.get("label")))
    return out


def _layout(p, cb):
    x0, y0, x1, y1 = cb
    nodes = p["nodes"]
    n = len(nodes)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    mode = p.get("direction") or ("cycle" if p.get("loop") else "row")
    pos = {}
    if mode == "cycle":
        rx, ry = (x1 - x0) / 2 - 1.5, (y1 - y0) / 2 - 0.65
        for i, nd in enumerate(nodes):
            a = math.pi / 2 - 2 * math.pi * i / n
            pos[nd["id"]] = np.array([cx + rx * math.cos(a), cy + ry * math.sin(a), 0])
    elif mode == "branch":                        # first node left, the rest fan out to the right
        pos[nodes[0]["id"]] = np.array([x0 + 1.6, cy, 0])
        rest = nodes[1:]
        for i, nd in enumerate(rest):
            y = cy if len(rest) == 1 else y1 - 0.6 - i * (y1 - y0 - 1.2) / (len(rest) - 1)
            pos[nd["id"]] = np.array([x1 - 1.6, y, 0])
    else:
        step = (x1 - x0 - 2.6) / max(1, n - 1)
        for i, nd in enumerate(nodes):
            pos[nd["id"]] = np.array([x0 + 1.3 + i * step, cy, 0])
    return pos, mode


def flow(t: float, ctx: dict, box) -> VGroup:
    from robotics101.cartoon.visuals import board
    p = ctx["params"]
    nodes = p["nodes"]
    g = VGroup(board(box, "#FFFFFF"), title(box, ctx.get("title"), t))
    cb = content_box(box, bool(ctx.get("title")))
    pos, mode = _layout(p, cb)
    n = len(nodes)
    nw = min(2.5, (cb[2] - cb[0]) / (n + 0.6)) if mode == "row" else 2.5
    nh = 1.5 if any(nd.get("icon") for nd in nodes) else 0.8
    on = staged(ctx, "activeOn", n)
    t0 = float(ctx.get("t0", 0.0))
    if t < on[-1]:
        active = max([i for i in range(n) if t >= on[i]], default=-1)
    else:                                        # after the last cue: keep cycling so the board never freezes
        active = (n - 1 + int((t - on[-1]) / 1.2)) % n if mode == "cycle" else n - 1
    shown = {nd["id"]: (t >= on[i] - 0.6 or t >= t0 + 0.2) for i, nd in enumerate(nodes)}
    for a, b, lab in _edges(p):
        if not (shown[a] and shown[b]):
            continue
        pa, pb = pos[a], pos[b]
        d = (pb - pa) / (np.linalg.norm(pb - pa) or 1)
        sa = pa + d * np.array([nw / 2 + 0.08, nh / 2 + 0.08, 0]) * np.abs(d) / max(np.abs(d).max(), 1e-6)
        sb = pb - d * np.array([nw / 2 + 0.12, nh / 2 + 0.12, 0]) * np.abs(d) / max(np.abs(d).max(), 1e-6)
        g.add(arrow(sa, sb, ink(), 5, 0.2))
        if lab:
            g.add(PR.txt(lab[:12], 24, color="#555555").move_to((sa + sb) / 2 + np.array([-d[1], d[0], 0]) * 0.3))
        ia = next(i for i, nd in enumerate(nodes) if nd["id"] == a)
        if ia == active:                         # travelling dot on the active node's outgoing arrows
            f = ((t - t0) * 0.8) % 1.0
            g.add(Circle(0.11, fill_color="#EF476F", fill_opacity=1, stroke_width=0).move_to(sa + (sb - sa) * f))
    for i, nd in enumerate(nodes):
        k = u(t, min(on[i] - 0.6, t0 + 0.2) if shown[nd["id"]] else None)
        if k <= 0:
            continue
        col = PALETTE[i % len(PALETTE)] if (mode == "cycle" or i <= active or active < 0) else "#EEEEEE"
        c = chip(nd["label"], nw, nh, col, 32)
        if nd.get("icon"):
            c[1].shift([0, -nh * 0.3, 0])
            c.add(icon(nd["icon"], t, 0.62).move_to(c[0].get_center() + np.array([0, nh * 0.14, 0])))
        if i == active:
            c.add(c[0].copy().set_fill(opacity=0).set_stroke("#EF476F", 9).scale(1.06))
        sc = PR.pop(k) * (1.0 + (0.07 * math.sin(6 * t) if i == active else 0.0))
        g.add(c.scale(sc).move_to(pos[nd["id"]]))
    return g


register("flow", flow, ("activeOn",))

__all__ = ["flow"]
