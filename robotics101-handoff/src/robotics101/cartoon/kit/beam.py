"""Kit ``beam``: an emitter sends a sound / light / laser pulse to a target and (by surface) it comes back, is absorbed
(black) or scatters (shiny). The pulse restarts on each ``pulseOn`` cue and keeps cycling so the board never freezes."""

from __future__ import annotations

import math

import numpy as np
from manim import Arc, Circle, Line, Polygon, RoundedRectangle, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.common import PALETTE, content_box, idle_wave, outline, register, title, u
from robotics101.cartoon.sets import ink

COLORS = {"sound": "#9B5DE5", "light": "#F4B400", "laser": "#EF476F"}
SURFACE = {"white": "#FFFFFF", "black": "#2B2D42", "shiny": "#C8E7F5", "soft": "#F4C7A1"}
PERIOD = 3.6


SHIMMER_SPEED = 2.4          # A9: light bands travel emitter -> target (units / s)
SHIMMER_GAP = 1.2            # spacing between bands (a new band leaves the emitter every 0.5 s)
SHIMMER_W = 0.5              # band width


def shimmer(sx, sy, tx, t, col, half_h):
    """A9: bright bands that keep travelling along the beam path the whole time the board is up. The pulse and the
    emitter ping are small next to the whole-board illustration region QA measures (mean |grey| change >= 1.0), so a
    board with only those marks read as still for up to 5 s; the bands sweep a large part of the board every 0.5 s.
    half_h(x) is the beam's half height at x."""
    out = VGroup()
    if tx - sx <= SHIMMER_W:
        return out
    x = sx + (t * SHIMMER_SPEED) % SHIMMER_GAP - SHIMMER_GAP
    while x < tx:
        a, b = max(sx, x), min(tx, x + SHIMMER_W)
        if b > a:
            ha, hb = half_h(a), half_h(b)
            out.add(Polygon(_pt(a, sy + ha), _pt(b, sy + hb), _pt(b, sy - hb), _pt(a, sy - ha),
                            fill_color=col, fill_opacity=0.55, stroke_width=0))
        x += SHIMMER_GAP
    return out


def _pt(x, y):
    return np.array([x, y, 0.0])


def _pulse(kind, pos, d, col, k=1.0):
    """The travelling pulse mark at ``pos`` heading along unit vector ``d``."""
    if kind == "sound":
        n = np.array([-d[1], d[0], 0.0])
        out = VGroup()
        for i, r in enumerate((0.28, 0.5)):
            a = math.atan2(d[1], d[0])
            out.add(Arc(r * k, -0.8, 1.6, arc_center=pos - d * (i * 0.25), stroke_color=col, stroke_width=7 - 2 * i)
                    .rotate(a, about_point=pos - d * (i * 0.25)))
        return out
    if kind == "laser":
        return VGroup(Line(pos - d * 0.7, pos, stroke_color=col, stroke_width=9),
                      Circle(0.09, fill_color="#FFFFFF", fill_opacity=1, stroke_width=0).move_to(pos))
    return VGroup(Circle(0.26 * k, fill_color=col, fill_opacity=0.35, stroke_width=0).move_to(pos),
                  Circle(0.14 * k, fill_color=col, fill_opacity=1, stroke_color=ink(), stroke_width=3).move_to(pos))


def beam(t: float, ctx: dict, box) -> VGroup:
    from robotics101.cartoon.visuals import board
    p = ctx["params"]
    kind, shape = p["kind"], p.get("shape", "ray")
    surf = p["target"]["surface"]
    col = COLORS[kind]
    g = VGroup(board(box, "#FFFFFF"), title(box, ctx.get("title"), t))
    x0, y0, x1, y1 = content_box(box, bool(ctx.get("title")))
    cy = (y0 + y1) / 2 - 0.1
    ex = x0 + 1.0                                                  # emitter
    rng = float(p.get("range") or p["distance"] * 1.25)
    tx = ex + 1.0 + (x1 - ex - 2.2) * min(1.0, p["distance"] / rng)   # target face
    # floor strip + emitter
    g.add(Line(_pt(x0, cy - 1.15), _pt(x1, cy - 1.15), stroke_color="#BBBBBB", stroke_width=4))
    body = outline(RoundedRectangle(width=1.1, height=1.0, corner_radius=0.15, fill_color=PALETTE[0], fill_opacity=1), 4)
    body.move_to(_pt(ex, cy))
    lens = outline(Circle(0.2, fill_color=col, fill_opacity=1), 3).move_to(_pt(ex + 0.2, cy))
    g.add(body, lens)
    # target
    th = 2.4 if p["target"]["kind"] == "wall" else 1.4
    tw = 0.35
    tgt = outline(RoundedRectangle(width=tw, height=th, corner_radius=0.06, fill_color=SURFACE[surf], fill_opacity=1), 5)
    tgt.move_to(_pt(tx + tw / 2, cy - 1.15 + th / 2 if p["target"]["kind"] != "wall" else cy))
    g.add(tgt)
    if surf == "shiny":
        g.add(Line(_pt(tx + 0.06, cy + 0.2), _pt(tx + 0.06, cy + 0.9), stroke_color="#FFFFFF", stroke_width=6))
    # distance arrow + label
    ay = cy - 1.55
    g.add(Line(_pt(ex + 0.55, ay), _pt(tx, ay), stroke_color="#888888", stroke_width=4))
    unit = p.get("unit", "m")
    lab = PR.txt(f"{p['distance']:g} {unit}", 34, color="#555555").move_to(_pt((ex + 0.55 + tx) / 2, ay - 0.35))
    g.add(lab)
    # beam shape (static guide) fades behind the pulse
    sx, sy = ex + 0.6, cy
    if shape == "cone":
        g.add(Polygon(_pt(sx, sy), _pt(tx, sy + 0.8), _pt(tx, sy - 0.8), fill_color=col, fill_opacity=0.14, stroke_width=0))
    elif shape == "fan":
        for a in (-0.28, 0, 0.28):
            g.add(Line(_pt(sx, sy), _pt(tx, sy + math.tan(a) * (tx - sx)), stroke_color=col, stroke_width=3,
                       stroke_opacity=0.45))
    else:
        g.add(Line(_pt(sx, sy), _pt(tx, sy), stroke_color=col, stroke_width=3, stroke_opacity=0.35))
    if shape == "cone":
        g.add(shimmer(sx, sy, tx, t, col, lambda x: max(0.3, 0.8 * (x - sx) / max(1e-6, tx - sx))))
    else:
        g.add(shimmer(sx, sy, tx, t, col, lambda x: 0.45))
    # pulse cycle
    cues = ctx.get("cues", {})
    start = (cues.get("pulseOn") or [float(ctx.get("t0", 0.0))])[0]
    ph = ((t - start) % PERIOD) if t >= start - 0.01 else 0.0
    reflect = p.get("reflect", True)
    go, back = 1.4, 1.4
    d = _pt(1, 0)
    if ph < go:
        f = ph / go
        g.add(_pulse(kind, _pt(sx + (tx - sx) * f, sy), d, col))
    elif ph < go + 0.5:                                           # hit flash
        k = (ph - go) / 0.5
        flash = Circle(0.2 + 0.5 * k, stroke_color=col, stroke_width=8 * (1 - k), fill_opacity=0).move_to(_pt(tx, sy))
        g.add(flash)
        if surf == "black" and kind != "sound":
            g.add(PR.txt("absorbed", 30, color="#555555").move_to(_pt(tx - 0.9, sy + 0.8)))
    elif reflect and ph < go + 0.5 + back:
        f = (ph - go - 0.5) / back
        if surf == "black" and kind != "sound":                    # absorbed: a faint stub fades out
            g.add(_pulse(kind, _pt(tx - 0.3 - 0.4 * f, sy), -d, col, 0.7).set_opacity(max(0.0, 1 - f * 1.6)))
        elif surf == "shiny":                                      # scatters away at an angle
            a = 0.7
            dd = _pt(-math.cos(a), math.sin(a))
            g.add(_pulse(kind, _pt(tx, sy) + dd * 2.2 * f, dd, col))
            dd2 = _pt(-math.cos(a), -math.sin(a))
            g.add(_pulse(kind, _pt(tx, sy) + dd2 * 2.2 * f, dd2, col, 0.7))
        else:
            k = 0.55 if surf == "soft" else 1.0                    # soft: weak echo
            g.add(_pulse(kind, _pt(tx + (sx - tx) * f, sy), -d, col, k))
    # A9: the emitter keeps pinging the whole time the board is up (the travelling pulse alone is too small to count
    # as motion for the illustration region; QA illustrations.animated <= 2 s)
    g.add(idle_wave(_pt(ex + 0.2, cy), t, col))
    hit = (cues.get("hitOn") or [None])[0]                          # an explicit hit cue flashes the target too
    if hit is not None and 0 <= t - hit < 0.5:
        k = (t - hit) / 0.5
        g.add(Circle(0.2 + 0.6 * k, stroke_color="#EF476F", stroke_width=8 * (1 - k), fill_opacity=0)
              .move_to(_pt(tx, sy)))
    # echo received indicator on the emitter
    if reflect and surf in ("white", "soft") or (reflect and surf == "shiny" and kind == "sound"):
        got = go + 0.5 + back
        if ph >= got - 0.1 and ph < got + 0.4:
            g.add(Circle(0.7, stroke_color="#06D6A0", stroke_width=7, fill_opacity=0).move_to(_pt(ex, cy)))
    return g


register("beam", beam, ("pulseOn", "hitOn"))

__all__ = ["beam"]
