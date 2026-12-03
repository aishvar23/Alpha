"""Kit ``compare``: two panels side by side with a "vs" divider; each panel hosts another primitive (not compare), a
vignette or a library visual; an optional winner badge lands on ``verdictOn``."""

from __future__ import annotations

import math

from manim import Circle, Line, RoundedRectangle, Star, VGroup

from robotics101.cartoon import props as PR
from robotics101.cartoon.kit.common import PRIMITIVES, content_box, label, register, title, u
from robotics101.cartoon.sets import ink


def _fit_into(art, box):
    x0, y0, x1, y1 = box
    art.scale(min((x1 - x0) / max(art.width, 0.01), (y1 - y0) / max(art.height, 0.01)))
    return art.move_to([(x0 + x1) / 2, (y0 + y1) / 2, 0])


def _panel_visual(panel: dict, t: float, ctx: dict, box):
    """Panel art is drawn at full illustration size and scaled into the half panel, so hosted visuals keep their
    own proportions (headings, labels) instead of being squeezed."""
    from robotics101.cartoon.visuals import ILLUSTRATION_BOX, SOLO_BOX, board
    if panel.get("kit"):
        sub = {"params": panel["kit"]["params"], "cues": {}, "title": None, "t0": ctx.get("t0", 0.0),
               "t1": ctx.get("t1", 4.0)}
        art = PRIMITIVES[panel["kit"]["primitive"]]["fn"](t, sub, SOLO_BOX)
        return _fit_into(art, box)
    if panel.get("vignette"):
        from robotics101.cartoon.vignettes import vignette
        x0, y0, x1, y1 = box
        if panel["vignette"] == "arm":                          # kit arm: gripper attached to the arm tip
            from robotics101.cartoon.kit.arm_rig import arm as kit_arm
            v = kit_arm(t)
        else:
            v = vignette(panel["vignette"], t)
        v.scale(min((x1 - x0 - 0.4) / max(v.width, 0.01), (y1 - y0 - 0.4) / max(v.height, 0.01)))
        return VGroup(board(box, "#FFFFFF"), v.move_to([(x0 + x1) / 2, (y0 + y1) / 2, 0]))
    from robotics101.cartoon.visuals import visual
    return _fit_into(visual(panel["visual"])(t, dict(ctx.get("panelCtx") or {}), SOLO_BOX), box)


def compare(t: float, ctx: dict, box) -> VGroup:
    from robotics101.cartoon.visuals import board
    p = ctx["params"]
    cues = ctx.get("cues", {})
    g = VGroup(board(box, "#F2F2F2"), title(box, ctx.get("title"), t))
    x0, y0, x1, y1 = content_box(box, bool(ctx.get("title")))
    mid = (x0 + x1) / 2
    t0 = float(ctx.get("t0", 0.0))
    for side, (a, b) in (("left", (x0, mid - 0.45)), ("right", (mid + 0.45, x1))):
        on = (cues.get(f"{side}On") or [t0 + (0.0 if side == "left" else 0.6)])[0]
        k = u(t, on)
        if k <= 0:
            continue
        panel = p[side]
        head = label(panel["title"], 32)
        head.scale(min(1.0, (b - a - 0.3) / max(head.width, 0.01)))
        vb = (a, y0, b, y1 - 0.6)
        art = _panel_visual(panel, t, ctx, vb)
        grp = VGroup(art, head.move_to([(a + b) / 2, y1 - 0.3, 0]))
        if k < 1:
            grp.scale(PR.pop(k) / max(PR.pop(1.0), 0.001))
        g.add(grp)
    g.add(Line([mid, y0, 0], [mid, y1, 0], stroke_color=ink(), stroke_width=4))
    vs = VGroup(Circle(0.42, fill_color="#FFD166", fill_opacity=1, stroke_color=ink(), stroke_width=5),
                PR.txt("VS", 30, font="Luckiest Guy", weight="NORMAL"))
    g.add(vs.scale(1 + 0.06 * math.sin(4 * t)).move_to([mid, (y0 + y1) / 2, 0]))
    verdict = p.get("verdict")
    von = (cues.get("verdictOn") or [None])[0]
    if verdict in ("left", "right", "tie") and (von is None or t >= von):
        k = u(t, von if von is not None else float(ctx.get("t1", 4.0)) - 1.0)
        if k > 0:
            text = p.get("verdictLabel") or ("WINNER!" if verdict != "tie" else "BOTH WORK!")
            sides = ["left", "right"] if verdict == "tie" else [verdict]
            for s in sides:
                cx = (x0 + mid) / 2 if s == "left" else (mid + x1) / 2
                badge = VGroup(Star(8, outer_radius=0.55, inner_radius=0.38, fill_color="#06D6A0", fill_opacity=1,
                                    stroke_color=ink(), stroke_width=4).rotate(0.4 * t),
                               RoundedRectangle(width=2.4, height=0.5, corner_radius=0.2, fill_color="#FFFFFF",
                                                fill_opacity=1, stroke_color=ink(), stroke_width=3).shift([0, -0.55, 0]),
                               PR.txt(text[:18], 24).shift([0, -0.55, 0]))
                g.add(badge.scale(0.8 * PR.pop(k)).move_to([cx + (mid - x0) / 2 - 1.3, y0 + 0.75, 0]))
    return g


register("compare", compare, ("leftOn", "rightOn", "verdictOn"))

__all__ = ["compare"]
