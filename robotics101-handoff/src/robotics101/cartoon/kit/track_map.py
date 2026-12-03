"""Kit ``track_map``: a top-down map; a robot drives a scripted path (``follow_line``, ``zigzag``, ``stop_before``,
``overshoot_turn``), sensor footprints update and a trail draws. Starts on ``startOn`` and loops after a short hold."""

from __future__ import annotations

import math

import numpy as np
from manim import Circle, DashedLine, Line, Polygon, Rectangle, RoundedRectangle, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.common import PALETTE, content_box, outline, register, title, u
from robotics101.cartoon.sets import ink

TRACKS = {
    "straight": [(0.06, 0.5), (0.94, 0.5)],
    "corner": [(0.06, 0.28), (0.62, 0.28), (0.62, 0.86)],
    "curve": [(0.06 + 0.88 * i / 24, 0.5 + 0.28 * math.sin(math.pi * i / 24 - math.pi / 2) * -1) for i in range(25)],
    "s_curve": [(0.06 + 0.88 * i / 32, 0.5 + 0.26 * math.sin(2 * math.pi * i / 32)) for i in range(33)],
    "loop": [(0.5 + 0.42 * math.cos(2 * math.pi * i / 40 + math.pi), 0.5 + 0.3 * math.sin(2 * math.pi * i / 40 + math.pi))
             for i in range(41)],
}
HOLD = 1.6


def _arc(poly):
    pts = np.array(poly, dtype=float)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    return pts, np.concatenate([[0], np.cumsum(seg)])


def _at(poly, s):
    pts, cum = _arc(poly)
    s = min(max(s, 0.0), cum[-1])
    i = min(int(np.searchsorted(cum, s, side="right")) - 1, len(pts) - 2)
    f = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-9)
    pos = pts[i] + (pts[i + 1] - pts[i]) * f
    d = pts[i + 1] - pts[i]
    return pos, d / (np.linalg.norm(d) or 1.0)


def _dist_to(poly, q):
    pts = np.array(poly, dtype=float)
    best = 9.0
    for a, b in zip(pts, pts[1:]):
        ab = b - a
        f = min(1.0, max(0.0, float(np.dot(q - a, ab) / max(np.dot(ab, ab), 1e-9))))
        best = min(best, float(np.linalg.norm(q - (a + ab * f))))
    return best


def _track(p):
    tr = p.get("track") or ("corner" if p["path"] == "overshoot_turn" else "straight")
    return [tuple(q) for q in (TRACKS[tr] if isinstance(tr, str) else tr)]


def _route(p, track):
    """Polyline the robot's centre follows, in unit coordinates."""
    path = p["path"]
    if path == "stop_before":
        ob = p["obstacles"][0]
        return [(0.08, ob["y"]), (max(0.12, ob["x"] - 0.16), ob["y"])]
    if path == "overshoot_turn" and len(track) >= 3:
        c = np.array(track[1])
        d0 = (c - np.array(track[0]))
        d0 /= np.linalg.norm(d0) or 1
        d1 = np.array(track[2]) - c
        d1 /= np.linalg.norm(d1) or 1
        over = c + d0 * 0.13
        back = c + d1 * 0.04 + d0 * 0.05
        return [track[0], tuple(c - d0 * 0.0), tuple(over), tuple(over + d1 * 0.1), tuple(back + d1 * 0.1)] + \
               [tuple(c + d1 * 0.14)] + [tuple(q) for q in track[2:]]
    if path == "zigzag":
        base = []
        pts, cum = _arc(track)
        n = 90
        for i in range(n + 1):
            pos, d = _at(track, cum[-1] * i / n)
            nrm = np.array([-d[1], d[0]])
            base.append(tuple(pos + nrm * 0.045 * math.sin(2 * math.pi * 7 * i / n)))
        return base
    return track


def track_map(t: float, ctx: dict, box) -> VGroup:
    from robotics101.cartoon.visuals import board
    p = ctx["params"]
    g = VGroup(board(box, "#FFFFFF"), title(box, ctx.get("title"), t))
    x0, y0, x1, y1 = content_box(box, bool(ctx.get("title")))
    w, h = x1 - x0, y1 - y0
    mp = p["map"]
    floor = "#F3F0E6" if mp == "line" else "#E7EEF3"
    g.add(outline(RoundedRectangle(width=w, height=h, corner_radius=0.2, fill_color=floor, fill_opacity=1), 5)
          .move_to([(x0 + x1) / 2, (y0 + y1) / 2, 0]))

    def M(q):
        return np.array([x0 + 0.25 + (w - 0.5) * q[0], y0 + 0.25 + (h - 0.5) * q[1], 0.0])

    if mp == "grid":
        for i in range(1, 8):
            g.add(Line(M((i / 8, 0)), M((i / 8, 1)), stroke_color="#C9D3DB", stroke_width=2))
        for j in range(1, 5):
            g.add(Line(M((0, j / 5)), M((1, j / 5)), stroke_color="#C9D3DB", stroke_width=2))
    track = _track(p)
    if mp == "line":
        for a, b in zip(track, track[1:]):
            g.add(Line(M(a), M(b), stroke_color="#222222", stroke_width=26, stroke_opacity=1))
    for ob in p.get("obstacles") or []:
        c = M((ob["x"], ob["y"]))
        g.add(outline(Rectangle(width=0.9, height=1.5, fill_color="#F78C6B", fill_opacity=1), 5).move_to(c))
    route = _route(p, track)
    pts, cum = _arc(route)
    total = float(cum[-1])
    speed = float(p.get("speed", 1.0))
    dur = max(2.5, 6.0 / speed * min(1.0, total / 1.2 + 0.3))
    start = (ctx.get("cues", {}).get("startOn") or [float(ctx.get("t0", 0.0))])[0]
    ev = (ctx.get("cues", {}).get("eventOn") or [None])[0]
    cyc = dur + HOLD
    tt = (t - start) % cyc if t >= start else 0.0
    k = min(1.0, tt / dur)
    k = k * k * (3 - 2 * k) if p["path"] == "stop_before" else k
    s = total * k
    pos, d = _at(route, s)
    # trail
    n = max(2, int(40 * k))
    trail = [M(_at(route, total * k * i / n)[0]) for i in range(n + 1)]
    for a, b in zip(trail, trail[1:]):
        g.add(Line(a, b, stroke_color="#EF476F", stroke_width=6, stroke_opacity=0.55))
    # robot (top-down), heading d (unit coords; y up like the map)
    ang = math.atan2(d[1], d[0])
    c = M(pos)
    robot = p.get("robot") or {}
    sensors = robot.get("sensors") or (["down"] if mp == "line" else ["front"])
    bodyc = "#4CC9F0" if robot.get("body", "bolt") == "bolt" else "#B0B8C4"
    rb = outline(RoundedRectangle(width=1.0, height=0.7, corner_radius=0.14, fill_color=bodyc, fill_opacity=1), 4)
    eye = Circle(0.09, fill_color="#FFFFFF", fill_opacity=1, stroke_color=ink(), stroke_width=2).shift([0.3, 0.12, 0])
    eye2 = eye.copy().shift([0, -0.24, 0])
    wheels = [outline(Rectangle(width=0.32, height=0.12, fill_color="#444444", fill_opacity=1), 2).shift([-0.2, sy, 0])
              for sy in (0.4, -0.4)]
    grp = VGroup(*wheels, rb, eye, eye2).rotate(ang).move_to(c)
    fwd = np.array([math.cos(ang), math.sin(ang), 0.0])
    sidev = np.array([-math.sin(ang), math.cos(ang), 0.0])
    unit = (w - 0.5)
    for sname in sensors:
        if sname == "front":
            near = False
            for ob in p.get("obstacles") or []:
                dx = np.array([ob["x"], ob["y"]]) - pos
                if np.linalg.norm(dx) < 0.26 and float(np.dot(dx, d)) > 0:
                    near = True
            col = "#EF476F" if near else "#06D6A0"
            tip = c + fwd * 1.7
            g.add(Polygon(c + fwd * 0.5, tip + sidev * 0.55, tip - sidev * 0.55, fill_color=col, fill_opacity=0.35,
                          stroke_width=0))
        else:
            off = {"down": 0.0, "down_left": 0.28, "down_right": -0.28}[sname]
            sp = c + fwd * 0.55 + sidev * off
            q = np.array([pos[0] + (0.55 * math.cos(ang) + off * -math.sin(ang)) / unit,
                          pos[1] + (0.55 * math.sin(ang) + off * math.cos(ang)) / (h - 0.5)])
            on = mp == "line" and _dist_to(track, q) < 0.035
            g.add(outline(Circle(0.16, fill_color="#222222" if on else "#FFFFFF", fill_opacity=1), 3).move_to(sp))
            g.add(Circle(0.27, stroke_color="#F4B400", stroke_width=5, fill_opacity=0).move_to(sp))
    g.add(grp)
    # event cue: "STOP!" / "oops" flag
    flag = None
    if p["path"] == "stop_before" and k >= 0.999:
        flag = "STOP!"
    elif p["path"] == "overshoot_turn" and 0.45 < k < 0.7:
        flag = "oops!"
    if ev is not None and 0 <= t - ev < 1.4 and flag is None:
        flag = "!"
    if flag:
        bump = 1 + 0.08 * math.sin(10 * t)
        lab = PR.txt(flag, 52, color="#EF476F", font="Luckiest Guy", weight="NORMAL").scale(bump)
        g.add(lab.move_to(c + np.array([0, 0.95, 0])))
    return g


register("track_map", track_map, ("startOn", "eventOn"))

__all__ = ["track_map"]
