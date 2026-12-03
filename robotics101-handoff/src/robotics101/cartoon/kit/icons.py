"""Small, always-moving node icons for kit ``flow`` / ``steps`` (names in ``kitmeta.ICONS``)."""

from __future__ import annotations

import math

import numpy as np
from manim import Arc, Circle, Ellipse, Line, Polygon, Rectangle, RegularPolygon, RoundedRectangle, Star, VGroup

from robotics101.cartoon.sets import ink

K = "#2B2D42"


def _o(m, w=4):
    return m.set_stroke(ink(), w)


def _arrow(a, b, col=K, w=7):
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    d = (b - a) / (np.linalg.norm(b - a) or 1)
    p = np.array([-d[1], d[0], 0])
    return VGroup(Line(a, b - d * 0.14, stroke_color=col, stroke_width=w),
                  Polygon(b, b - d * 0.24 + p * 0.15, b - d * 0.24 - p * 0.15, fill_color=col, fill_opacity=1,
                          stroke_width=0))


def icon(name: str, t: float, size: float = 0.8) -> VGroup:
    s = 0.5 * (1 + 0.04 * math.sin(3.0 * t))          # gentle breathing so a static board still moves
    n = name
    if n in ("sense", "sensor"):
        eye = _o(Ellipse(width=1.3, height=0.8, fill_color="#FFFFFF", fill_opacity=1))
        pupil = Circle(0.2, fill_color=K, fill_opacity=1, stroke_width=0).shift([0.15 * math.sin(1.7 * t), 0, 0])
        g = VGroup(eye, pupil)
        if n == "sensor":
            g = VGroup(_o(RoundedRectangle(width=1.4, height=0.8, corner_radius=0.12, fill_color="#2EC4B6",
                                           fill_opacity=1)),
                       *[_o(Circle(0.22, fill_color="#DDE7EE", fill_opacity=1)).shift([x, 0, 0]) for x in (-0.36, 0.36)])
    elif n == "think":
        g = VGroup(_o(Ellipse(width=1.4, height=1.0, fill_color="#FFB5C2", fill_opacity=1)),
                   *[Arc(0.18, 0.2, 2.6, stroke_color="#C9184A", stroke_width=4).shift([x, y, 0])
                     for x, y in ((-0.3, 0.1), (0.1, 0.18), (0.3, -0.12), (-0.05, -0.2))])
        g.add(Circle(0.07, fill_color="#FFD166", fill_opacity=1, stroke_width=0)
              .shift([0.5 * math.cos(2 * t), 0.5 * math.sin(2 * t) + 0.55, 0]))
    elif n in ("act", "motor"):
        teeth = 8
        pts = []
        for i in range(teeth * 2):
            r = 0.62 if i % 2 == 0 else 0.46
            a = i * math.pi / teeth + 0.8 * t
            pts.append([r * math.cos(a), r * math.sin(a), 0])
        g = VGroup(_o(Polygon(*pts, fill_color="#06D6A0", fill_opacity=1)),
                   _o(Circle(0.18, fill_color="#FFFFFF", fill_opacity=1)))
    elif n == "light":
        g = VGroup(_o(Circle(0.36, fill_color="#FFD166", fill_opacity=1)),
                   *[Line([0.48 * math.cos(a), 0.48 * math.sin(a), 0], [0.7 * math.cos(a), 0.7 * math.sin(a), 0],
                          stroke_color="#F4A261", stroke_width=6) for a in np.arange(8) * math.pi / 4 + 0.3 * t])
    elif n == "sound":
        g = VGroup(_o(Polygon([-0.6, -0.2, 0], [-0.3, -0.2, 0], [0.0, -0.45, 0], [0.0, 0.45, 0], [-0.3, 0.2, 0],
                              [-0.6, 0.2, 0], fill_color="#9B5DE5", fill_opacity=1)))
        for i in range(3):
            r = 0.2 + 0.2 * ((i + 1.5 * t) % 3)
            g.add(Arc(r, -0.7, 1.4, stroke_color="#9B5DE5", stroke_width=5).shift([0.05, 0, 0]))
    elif n == "wall":
        g = VGroup(*[_o(Rectangle(width=0.55, height=0.28, fill_color="#E76F51", fill_opacity=1), 3)
                     .shift([(-0.3 if r % 2 else 0.0) + 0.6 * c - 0.3, 0.3 * r - 0.45, 0])
                     for r in range(4) for c in range(2)])
    elif n == "stop":
        g = VGroup(_o(RegularPolygon(8, fill_color="#EF476F", fill_opacity=1).scale(0.65).rotate(math.pi / 8)),
                   Rectangle(width=0.7, height=0.16, fill_color="#FFFFFF", fill_opacity=1, stroke_width=0))
    elif n == "go":
        g = VGroup(_o(Circle(0.62, fill_color="#06D6A0", fill_opacity=1)),
                   _arrow((-0.3 + 0.05 * math.sin(4 * t), 0), (0.35 + 0.05 * math.sin(4 * t), 0), "#FFFFFF"))
    elif n in ("turn_left", "turn_right"):
        sgn = -1 if n == "turn_left" else 1
        arc = Arc(0.45, math.pi / 2 if sgn > 0 else math.pi / 2, -sgn * 1.6, stroke_color=K, stroke_width=8)
        tip = arc.get_end()
        g = VGroup(arc, _arrow(tip[:2] - np.array([0.0, 0.02 * sgn]), tip[:2] + np.array([0.08 * sgn, -0.16])))
        g.rotate(0.15 * math.sin(3 * t))
    elif n in ("grab", "release"):
        o = 0.18 if n == "grab" else 0.42 + 0.05 * math.sin(3 * t)
        g = VGroup(_o(Rectangle(width=0.9, height=0.22, fill_color="#8D99AE", fill_opacity=1)).shift([0, 0.45, 0]),
                   _o(Rectangle(width=0.16, height=0.6, fill_color="#8D99AE", fill_opacity=1)).shift([-o, 0.05, 0]),
                   _o(Rectangle(width=0.16, height=0.6, fill_color="#8D99AE", fill_opacity=1)).shift([o, 0.05, 0]),
                   _o(Circle(0.16, fill_color="#FF9F1C", fill_opacity=1)).shift([0, -0.05, 0]))
    elif n in ("lift", "move"):
        d = (0, 1) if n == "lift" else (1, 0)
        k = 0.12 * math.sin(3 * t)
        g = VGroup(_o(RoundedRectangle(width=0.55, height=0.55, corner_radius=0.08, fill_color="#FF9F1C",
                                       fill_opacity=1)).shift([-0.25 * d[0] + k * d[0], -0.25 * d[1] + k * d[1], 0]),
                   _arrow((0.1 * d[0] - 0.05 * d[1], 0.1 * d[1]), (0.6 * d[0], 0.6 * d[1]) if n == "move" else (0, 0.65)))
    elif n == "battery":
        fill = 0.3 + 0.6 * (0.5 + 0.5 * math.sin(1.5 * t))
        g = VGroup(_o(RoundedRectangle(width=1.2, height=0.6, corner_radius=0.08, fill_color="#FFFFFF",
                                       fill_opacity=1)),
                   Rectangle(width=1.05 * fill, height=0.45, fill_color="#06D6A0", fill_opacity=1, stroke_width=0)
                   .shift([-0.525 + 0.525 * fill, 0, 0]),
                   _o(Rectangle(width=0.1, height=0.25, fill_color=K, fill_opacity=1)).shift([0.66, 0, 0]))
    elif n == "check":
        g = VGroup(_o(Circle(0.6, fill_color="#06D6A0", fill_opacity=1)),
                   Line([-0.3, 0, 0], [-0.08, -0.25, 0], stroke_color="#FFFFFF", stroke_width=10),
                   Line([-0.08, -0.25, 0], [0.32, 0.25, 0], stroke_color="#FFFFFF", stroke_width=10))
    elif n == "question":
        g = VGroup(_o(Circle(0.6, fill_color="#FFD166", fill_opacity=1)),
                   Star(5, outer_radius=0.12, fill_color="#FFFFFF", fill_opacity=1, stroke_width=0)
                   .shift([0.42 * math.cos(2 * t), 0.42 * math.sin(2 * t), 0]))
        from robotics101.cartoon import props as PR
        g.add(PR.txt("?", 40))
    else:
        raise ValueError(f"unknown kit icon {name!r}")
    g.scale(size * s / max(g.width, g.height, 0.01) * 2)
    return g


__all__ = ["icon"]
