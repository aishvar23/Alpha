"""Bodies for kit ``labeled_parts`` / ``compare`` (``kitmeta.BODIES`` names and anchors).

Each body is drawn in a canonical 4 x 4 box (origin at the bottom-left) with invisible anchor dots, so callouts can
find their targets after the body is scaled and moved: ``g.anchors[name]`` is a Mobject whose centre is the anchor.
Always gently animated (``t``)."""

from __future__ import annotations

import math

import numpy as np
from manim import (Arc, Circle, Dot, Ellipse, Line, Polygon, Rectangle, RoundedRectangle, VGroup)

from robotics101.kitmeta import BODIES
from robotics101.cartoon.sets import ink

W = H = 4.0
STEEL, TEAL, ORANGE, BLUE = "#8D99AE", "#2EC4B6", "#FF9F1C", "#4CC9F0"


def _o(m, w=5):
    return m.set_stroke(ink(), w)


def _r(w, h, col, x, y, r=0.12):
    return _o(RoundedRectangle(width=w, height=h, corner_radius=r, fill_color=col, fill_opacity=1)).move_to([x, y, 0])


def _robot(t):
    bob = 0.04 * math.sin(2.5 * t)
    g = VGroup(_r(2.4, 1.9, BLUE, 2.0, 1.75 + bob, 0.25),                      # body
               _r(1.7, 1.0, "#DDE7EE", 2.0, 3.19 + bob, 0.2),                   # head
               _r(0.9, 0.36, TEAL, 2.0, 2.5 + bob, 0.1))                         # sensor
    for x in (1.65, 2.35):
        g.add(_o(Circle(0.17, fill_color="#FFFFFF", fill_opacity=1)).move_to([x, 3.22 + bob, 0]))
        g.add(Circle(0.07, fill_color=ink(), fill_opacity=1, stroke_width=0).move_to([x, 3.2 + bob, 0]))
    g.add(Line([2.0, 3.65 + bob, 0], [2.0, 3.98 + bob, 0], stroke_color=ink(), stroke_width=5),
          _o(Circle(0.09, fill_color="#EF476F", fill_opacity=0.6 + 0.4 * math.sin(4 * t) ** 2)).move_to([2.0, 3.98 + bob, 0]))
    g.add(_r(0.7, 0.42, "#06D6A0", 2.0, 1.45 + bob, 0.06), _r(0.8, 0.5, "#FFD166", 2.0, 1.95 + bob, 0.08))  # battery/ctrl
    a = 0.25 * math.sin(2 * t)
    arm = _r(0.3, 1.2, STEEL, 0.55, 1.95 + bob, 0.12).rotate(0.5 + a, about_point=np.array([0.75, 2.4 + bob, 0]))
    g.add(arm)
    for x in (1.25, 2.75):
        wh = _o(Circle(0.36, fill_color="#3D405B", fill_opacity=1)).move_to([x, 0.44 + bob, 0])       # wheels ride with the body
        g.add(wh, Line([x, 0.44 + bob, 0], [x + 0.28 * math.cos(-3 * t), 0.44 + bob + 0.28 * math.sin(-3 * t), 0],
                       stroke_color="#FFFFFF", stroke_width=4))
    return g


def _bolt(t):
    from robotics101.cartoon.rigs import Pose, build
    g = build("bolt", Pose(expression="happy", arm_l=20 + 10 * math.sin(2 * t), blink=0.0))
    g.scale(3.8 / g.height).move_to([2.0, 2.0, 0])
    return VGroup(g)


def _module(t, ir: bool):
    g = VGroup(_r(3.4, 1.6, "#1B998B" if not ir else "#3A86FF", 2.0, 1.0, 0.1))
    for i, x in enumerate((1.2, 2.8)):
        if ir:
            col = "#2B2D42" if i else "#C77DFF"
            g.add(_o(Circle(0.4, fill_color=col, fill_opacity=1)).move_to([x, 2.4, 0]),
                  _o(Rectangle(width=0.8, height=0.5, fill_color=col, fill_opacity=1)).move_to([x, 1.95, 0]))
        else:
            g.add(_o(Circle(0.6, fill_color="#DDE7EE", fill_opacity=1)).move_to([x, 2.2, 0]),
                  *[Circle(r, stroke_color="#8D99AE", stroke_width=3).move_to([x, 2.2, 0]) for r in (0.2, 0.4)])
    if ir:
        k = 0.5 + 0.5 * math.sin(5 * t)
        g.add(Ellipse(width=0.5, height=0.25, fill_color="#FFFFFF", fill_opacity=0.5 + 0.4 * k,
                      stroke_color=ink(), stroke_width=3).move_to([1.2, 2.82, 0]))
    else:
        g.add(*[Arc(0.25 + 0.2 * ((j + 1.2 * t) % 3), 1.2, 0.7, stroke_color=TEAL, stroke_width=4)
                .move_arc_center_to([1.2, 2.2, 0]) for j in range(2)])
    for x in np.linspace(1.4, 2.6, 4):
        g.add(_o(Rectangle(width=0.12, height=0.5, fill_color="#FFD166", fill_opacity=1), 3).move_to([x, 0.05, 0]))
    return g


def _arm(t):
    a = 0.06 * math.sin(1.6 * t)
    base = _r(1.4, 0.45, STEEL, 1.0, 0.22, 0.08)
    j1 = np.array([1.0, 1.2, 0])
    j2 = j1 + np.array([0.9, 1.6, 0]) @ np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0],
                                                  [0, 0, 1]])
    wr = j2 + np.array([1.2, -0.4 + 0.15 * math.sin(1.6 * t + 1), 0])
    g = VGroup(base, _o(Polygon([0.6, 0.45, 0], [1.4, 0.45, 0], [1.15, 1.2, 0], [0.85, 1.2, 0], fill_color=STEEL,
                                fill_opacity=1)))

    def link(p, q, wdt=0.42):
        d = q - p
        n = np.array([-d[1], d[0], 0]) / (np.linalg.norm(d) or 1) * wdt / 2
        return _o(Polygon(p + n, q + n, q - n, p - n, fill_color=ORANGE, fill_opacity=1))
    g.add(link(j1, j2), link(j2, wr, 0.34))
    for p in (j1, j2, wr):
        g.add(_o(Circle(0.24, fill_color="#FFD166", fill_opacity=1)).move_to(p))
    o = 0.18 + 0.08 * math.sin(2.2 * t)
    g.add(_o(Rectangle(width=0.5, height=0.14, fill_color=STEEL, fill_opacity=1)).move_to(wr + np.array([0.27, 0, 0])).rotate(math.pi / 2),
          _o(Rectangle(width=0.5, height=0.12, fill_color=STEEL, fill_opacity=1)).move_to(wr + np.array([0.58, o, 0])),
          _o(Rectangle(width=0.5, height=0.12, fill_color=STEEL, fill_opacity=1)).move_to(wr + np.array([0.58, -o, 0])))
    return g


def _gripper(t, kind):
    wy = {"claw_gripper": 3.3, "suction_gripper": 3.6}.get(kind, 3.3)
    g = VGroup(_r(0.6, 0.6, STEEL, 2.0, wy, 0.08))      # wrist block overlaps the palm / shaft: one part
    if kind == "claw_gripper":
        o = 0.35 + 0.12 * math.sin(2 * t)
        g.add(_r(1.8, 0.45, STEEL, 2.0, 2.8, 0.1))
        for s in (-1, 1):
            g.add(_o(Polygon([2.0 + s * (o + 0.2), 2.6, 0], [2.0 + s * (o + 0.6), 2.6, 0],
                             [2.0 + s * (o + 0.45), 0.6, 0], [2.0 + s * (o + 0.05), 0.3, 0],
                             fill_color=ORANGE, fill_opacity=1)))
    elif kind == "suction_gripper":
        g.add(_r(0.35, 2.0, STEEL, 2.0, 2.3, 0.08),
              _o(Arc(1.0, 0.0, math.pi, fill_color="#EF476F", fill_opacity=1)).scale([1.0, 0.55, 1]).rotate(math.pi)
              .move_to([2.0, 1.05 - 0.05 * math.sin(3 * t), 0]),
              Line([2.1, 3.05, 0], [3.95, 3.2, 0], stroke_color="#3D405B", stroke_width=14))   # hose runs off the edge
    else:
        from manim import VMobject
        g.add(_r(1.8, 0.45, STEEL, 2.0, 2.9, 0.1))
        bend = 0.25 + 0.12 * math.sin(2 * t)
        for s in (-1, 1):
            pts = [np.array([2.0 + s * 0.6, 2.7, 0]), np.array([2.0 + s * (1.1 + bend * 0.3), 1.9, 0]),
                   np.array([2.0 + s * (0.95 + bend * 0.2), 1.0, 0]), np.array([2.0 + s * (0.45 - bend), 0.4, 0])]
            g.add(VMobject().set_points_smoothly(pts).set_stroke(ink(), 30),
                  VMobject().set_points_smoothly(pts).set_stroke("#06D6A0", 22))
    return g


DRAW = {"robot": _robot, "bolt": _bolt, "sensor_module": lambda t: _module(t, False),
        "ir_sensor": lambda t: _module(t, True), "arm": _arm,
        "claw_gripper": lambda t: _gripper(t, "claw_gripper"),
        "suction_gripper": lambda t: _gripper(t, "suction_gripper"),
        "soft_gripper": lambda t: _gripper(t, "soft_gripper")}
assert set(DRAW) == set(BODIES)


def body(name: str, t: float) -> VGroup:
    g = DRAW[name](t)
    g.anchors = {}
    holder = VGroup()
    for a, (x, y) in BODIES[name].items():
        d = Dot([x * W, y * H, 0], radius=0.01, fill_opacity=0, stroke_width=0)
        g.anchors[a] = d
        holder.add(d)
    holder.decor = True
    frame = Rectangle(width=W, height=H, stroke_width=0, fill_opacity=0).move_to([W / 2, H / 2, 0])
    g.add(holder, frame)                  # the invisible frame keeps the bounding box = the canonical box
    return g


def fit(g: VGroup, box) -> VGroup:
    """Scale/move a body (with its anchors) to fit ``box`` = (x0, y0, x1, y1), centred."""
    x0, y0, x1, y1 = box
    k = min((x1 - x0) / g.width, (y1 - y0) / g.height)
    g.scale(k).move_to([(x0 + x1) / 2, (y0 + y1) / 2, 0])
    return g


__all__ = ["DRAW", "body", "fit"]
