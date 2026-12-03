"""Kit-local factory-arm vignette for ``compare`` panels: same motion as ``vignettes.arm`` (2-link IK pick and place),
but the gripper is a real part — a wrist joint on the arm tip, a palm bar and two fingers hanging from it — and a
carried box sits between the fingers, so the whole thing reads as one arm. (``vignettes.arm`` itself is untouched:
episode 1 draws it and its scene locks depend on those exact frames.)"""

from __future__ import annotations

from manim import Circle, Line, Rectangle, Star, VGroup

from robotics101.cartoon import vignettes as V
from robotics101.cartoon.motion import clamp01
from robotics101.cartoon.sets import ink

P = V.P
ARM_ORANGE = "#FF9F1C"
FINGER_LEN = 0.1


def _o(m, w=2):
    return m.set_stroke(ink(), w)


def gripper(tip, opening: float):
    """Wrist joint at ``tip``, palm bar under it, two fingers (half-gap ``opening``) hanging from the bar ends."""
    y = -0.045
    palm = Line(tip + P(-opening - 0.012, y), tip + P(opening + 0.012, y), stroke_width=10, color=ink())
    stem = Line(tip, tip + P(0, y), stroke_width=10, color=ink())
    fingers = [Line(tip + P(s * opening, y), tip + P(s * opening, y - FINGER_LEN), stroke_width=9, color=ink())
               for s in (-1, 1)]
    wrist = _o(Circle(0.04, fill_color="#FFE66D", fill_opacity=1), 2).move_to(tip)
    return VGroup(stem, palm, *fingers, wrist)


def arm(t: float) -> VGroup:
    g = VGroup(V._bg("#EDF2F4"))
    for cx in (-0.55, 0.55):
        g.add(_o(Rectangle(width=0.5, height=0.08, fill_color="#45505E", fill_opacity=1), 2).move_to(P(cx, -0.41)))
        for k in range(3):
            sx = cx - 0.2 + ((0.15 * k + 0.25 * t) % 0.45)
            g.add(Line(P(sx, -0.45), P(sx, -0.37), stroke_width=2, color="#FFD166"))
    g.add(_o(Rectangle(width=0.3, height=0.12, fill_color="#45505E", fill_opacity=1), 3).move_to(V.BASE + P(0, -0.06)))
    target, phase = V.arm_target(t)
    elbow, tip = V._ik(target)
    u = (t % V.ARM_PERIOD) / V.ARM_PERIOD
    box = _o(Rectangle(width=0.16, height=0.14, fill_color="#FF9F1C", fill_opacity=1), 2)
    holding = phase in ("grip", "carry")
    if phase == "reach":
        g.add(box.copy().move_to(V.PICK + P(0, -0.04)))                      # next box waiting
    elif not holding:                                                         # placed box rides away
        bx = 0.55 + 0.35 * clamp01((u - 0.62) / 0.38)
        if bx < 0.78:
            g.add(box.copy().move_to(P(bx, -0.34)))
    g.add(Line(V.BASE, elbow, stroke_width=12, color=ARM_ORANGE), Line(elbow, tip, stroke_width=9, color=ARM_ORANGE))
    for j in (V.BASE, elbow):
        g.add(_o(Circle(0.05, fill_color="#FFE66D", fill_opacity=1), 2).move_to(j))
    if holding:
        g.add(box.copy().move_to(tip + P(0, -0.045 - 0.07)))                  # box hangs between the fingers
    g.add(gripper(tip, 0.088 if holding else 0.125))
    if phase == "grip":
        g.add(Star(4, outer_radius=0.06, inner_radius=0.02, fill_color="#FFFFFF", fill_opacity=1, stroke_width=0)
              .move_to(tip + P(0.14, 0.05)).rotate(t * 8))
    return g


__all__ = ["arm", "gripper"]
