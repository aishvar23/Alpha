"""Manim-free metadata for the parametric visual kit (PLAN-authoring §5.3–5.4).

Shared by spec validation (``validation._check_cartoon``), the authoring binder/gates and the drawing code in
``cartoon/kit`` so the three never disagree. Per-primitive parameter schemas live in
``contracts/kit/<primitive>.schema.json``.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KIT_CONTRACTS = ROOT / "contracts" / "kit"
PRIMITIVE_NAMES = ("labeled_parts", "flow", "beam", "meter", "steps", "compare", "track_map")
LABEL_MAX = 18

# cue keys each primitive understands (shot.kit.cues: {key: "word:<w>" | "sfx:<id>" | [..]})
CUE_KEYS = {
    "labeled_parts": ("revealOn", "highlightOn"),
    "flow": ("activeOn",),
    "steps": ("advanceOn",),
    "compare": ("leftOn", "rightOn", "verdictOn"),
    "beam": ("pulseOn", "hitOn"),
    "meter": ("valueOn", "thresholdOn"),
    "track_map": ("startOn", "eventOn"),
}

# bodies for labeled_parts (and compare panels): anchor name -> (x, y) in the body's unit box (0..1, y up)
BODIES = {
    "robot": {"head": (0.5, 0.86), "eyes": (0.5, 0.82), "antenna": (0.5, 0.99), "body": (0.38, 0.3),
              "sensor": (0.5, 0.625), "arm": (0.12, 0.5), "wheels": (0.3, 0.11), "battery": (0.5, 0.36),
              "controller": (0.5, 0.49)},
    "bolt": {"antenna": (0.5, 0.95), "screen": (0.52, 0.55), "eyes": (0.52, 0.57), "body": (0.5, 0.45),
             "arm": (0.1, 0.25), "tread": (0.5, 0.08), "belly": (0.5, 0.27)},
    "sensor_module": {"emitter": (0.3, 0.55), "receiver": (0.7, 0.55), "board": (0.5, 0.2), "pins": (0.5, 0.02)},
    "ir_sensor": {"emitter": (0.3, 0.6), "receiver": (0.7, 0.6), "lens": (0.3, 0.75), "board": (0.5, 0.25),
                  "pins": (0.5, 0.02)},
    "arm": {"base": (0.25, 0.06), "joint_1": (0.25, 0.3), "link_1": (0.35, 0.5), "joint_2": (0.47, 0.7),
            "link_2": (0.62, 0.66), "wrist": (0.76, 0.6), "gripper": (0.88, 0.52)},
    "claw_gripper": {"wrist": (0.5, 0.92), "palm": (0.5, 0.7), "finger": (0.3, 0.3), "tip": (0.32, 0.08)},
    "suction_gripper": {"wrist": (0.5, 0.92), "hose": (0.7, 0.75), "cup": (0.5, 0.18)},
    "soft_gripper": {"wrist": (0.5, 0.92), "palm": (0.5, 0.7), "finger": (0.28, 0.32)},
}

# small node icons for flow / steps
ICONS = ("sense", "think", "act", "light", "sound", "wall", "stop", "go", "turn_left", "turn_right", "grab", "release",
         "lift", "move", "battery", "sensor", "motor", "check", "question")

PARAM_REF = re.compile(r"^\$([A-Za-z][A-Za-z0-9_]*)$")
CUE_RE = re.compile(r"^(word|sfx):([A-Za-z0-9_'\-]+)$")


@lru_cache(maxsize=None)
def schema(primitive: str) -> dict:
    return json.loads((KIT_CONTRACTS / f"{primitive}.schema.json").read_text(encoding="utf-8"))


def param_refs(value) -> list[str]:
    if isinstance(value, str):
        m = PARAM_REF.match(value)
        return [m.group(1)] if m else []
    if isinstance(value, list):
        return [r for v in value for r in param_refs(v)]
    if isinstance(value, dict):
        return [r for v in value.values() for r in param_refs(v)]
    return []


def resolve(value, scene_params: dict):
    if isinstance(value, str):
        m = PARAM_REF.match(value)
        if m:
            return scene_params[m.group(1)]
        return value
    if isinstance(value, list):
        return [resolve(v, scene_params) for v in value]
    if isinstance(value, dict):
        return {k: resolve(v, scene_params) for k, v in value.items()}
    return value


def _labels(params) -> list[str]:
    out = []
    if isinstance(params, dict):
        for k, v in params.items():
            if k in ("label", "title") and isinstance(v, str):
                out.append(v)
            else:
                out += _labels(v)
    elif isinstance(params, list):
        for v in params:
            out += _labels(v)
    return out


def semantic_problems(primitive: str, params: dict, depth: int = 0) -> list[str]:
    """Checks JSON Schema cannot express (ids, anchors, nesting)."""
    out = []
    if primitive == "labeled_parts":
        anchors = BODIES.get(params.get("body"), {})
        ids = [p["id"] for p in params.get("parts", [])]
        if len(set(ids)) != len(ids):
            out.append("duplicate part ids")
        for p in params.get("parts", []):
            if p["anchor"] not in anchors:
                out.append(f"part {p['id']!r}: anchor {p['anchor']!r} not on body {params.get('body')!r} "
                           f"(choose from {', '.join(anchors)})")
        if params.get("highlight") and params["highlight"] not in ids:
            out.append(f"highlight {params['highlight']!r} is not a part id")
    elif primitive == "flow":
        ids = [n["id"] for n in params.get("nodes", [])]
        if len(set(ids)) != len(ids):
            out.append("duplicate node ids")
        for e in params.get("edges", []):
            a, b = (e[0], e[1]) if isinstance(e, list) else (e["from"], e["to"])
            for x in (a, b):
                if x not in ids:
                    out.append(f"edge {a}->{b}: unknown node {x!r}")
    elif primitive == "compare":
        for side in ("left", "right"):
            panel = params.get(side) or {}
            child = panel.get("kit")
            if child:
                if child.get("primitive") == "compare" or depth > 0:
                    out.append(f"{side}: a compare panel cannot host another compare")
                    continue
                out += [f"{side}: {m}" for m in kit_param_problems(child.get("primitive"), child.get("params") or {},
                                                                   depth + 1)]
            if panel.get("visual"):
                from robotics101.cartoon.visuals import all_visuals          # lazy (manim)
                if panel["visual"] not in all_visuals():
                    out.append(f"{side}: unknown library visual {panel['visual']!r}")
    elif primitive == "beam":
        if params.get("range") and params["distance"] > params["range"]:
            out.append("distance is larger than range")
        if params["kind"] == "sound" and params["target"]["surface"] in ("black", "shiny") and params.get("reflect") is False:
            out.append("reflect=false hides the echo; leave reflect out for sound")
    elif primitive == "meter":
        lo, hi = params.get("min", 0), params.get("max", 100)
        if lo >= hi:
            out.append("min must be below max")
        for v in params["values"]:
            if not lo <= v <= hi:
                out.append(f"value {v} outside min..max ({lo}..{hi})")
        if "threshold" in params and not lo <= params["threshold"] <= hi:
            out.append("threshold outside min..max")
        if params["style"] == "graph" and len(params["values"]) < 2:
            out.append("a graph needs at least 2 values")
    elif primitive == "track_map":
        path, mp = params["path"], params["map"]
        track = params.get("track", "straight")
        if path == "stop_before" and not params.get("obstacles"):
            out.append("stop_before needs at least one obstacle")
        if path != "stop_before" and mp != "line":
            out.append(f"path {path!r} needs map 'line'")
        if path == "overshoot_turn" and not (track == "corner" or (isinstance(track, list) and len(track) >= 3)):
            out.append("overshoot_turn needs track 'corner' or a polyline with a corner (3+ points)")
    for lab in _labels(params):
        if len(lab) > LABEL_MAX and primitive != "compare":
            out.append(f"label {lab!r} longer than {LABEL_MAX} chars")
    return out


def kit_param_problems(primitive: str | None, params: dict, depth: int = 0) -> list[str]:
    """JSON-schema + semantic problems of one primitive's params (``$param`` refs not resolved here)."""
    import jsonschema
    if primitive not in PRIMITIVE_NAMES:
        return [f"unknown kit primitive {primitive!r} (choose from {', '.join(PRIMITIVE_NAMES)})"]
    if not (KIT_CONTRACTS / f"{primitive}.schema.json").is_file():
        return [f"kit primitive {primitive!r} is not implemented yet"]
    v = jsonschema.Draft202012Validator(schema(primitive))
    errs = [f"params{''.join(f'/{p}' for p in e.absolute_path)}: {e.message}"
            for e in sorted(v.iter_errors(params), key=lambda e: list(map(str, e.absolute_path)))]
    return errs or semantic_problems(primitive, params, depth)


def cue_problems(primitive: str, cues: dict, beats: list[dict]) -> list[str]:
    """Cue keys must belong to the primitive; ``word:<w>`` must be spoken in the covered lines, ``sfx:<id>`` must
    play in the covered beats."""
    out = []
    words = {w.strip(".,!?;:\"'()").lower() for b in beats if b.get("type") == "line" for w in b["text"].split()}
    text = " ".join(b["text"].lower() for b in beats if b.get("type") == "line")
    sfx = {b.get("id") for b in beats if b.get("type") == "sfx"}
    for key, val in (cues or {}).items():
        if key not in CUE_KEYS.get(primitive, ()):
            out.append(f"cue {key!r} is not a {primitive} cue (choose from {', '.join(CUE_KEYS.get(primitive, ()))})")
        for c in ([val] if isinstance(val, str) else list(val or [])):
            m = CUE_RE.match(c if isinstance(c, str) else "")
            if not m:
                out.append(f"cue {key}={c!r}: use 'word:<word>' or 'sfx:<id>'")
            elif m.group(1) == "word" and m.group(2).lower() not in words and \
                    not re.search(rf"\b{re.escape(m.group(2).lower())}", text):
                out.append(f"cue {key}={c!r}: word not spoken in the shot's lines")
            elif m.group(1) == "sfx" and m.group(2) not in sfx:
                out.append(f"cue {key}={c!r}: sfx not played in the shot's beats")
    return out


def param_namespace(scene_params: dict) -> dict:
    """What ``$name`` kit params resolve against: the scene parameters, plus the entries of a ``values`` map
    (``cartoon_concept``'s data-only numbers). Its future staging must resolve through this same helper."""
    vals = scene_params.get("values") if isinstance(scene_params, dict) else None
    return {**vals, **scene_params} if isinstance(vals, dict) else dict(scene_params or {})


def kit_problems(kit: dict, scene_params: dict, beats: list[dict]) -> list[str]:
    """Everything ``_check_cartoon`` checks for a shot's ``kit`` object."""
    prim, params = kit.get("primitive"), kit.get("params") or {}
    scene_params = param_namespace(scene_params)
    missing = [r for r in param_refs(params) if r not in scene_params]
    out = [f"${ref} does not resolve to a scene parameter" for ref in missing]
    if not missing:                                   # numbers/lists given as "$name" are checked after resolving
        out += kit_param_problems(prim, resolve(params, scene_params))
    if not out:
        out += cue_problems(prim, kit.get("cues") or {}, beats)
    return out


__all__ = ["BODIES", "CUE_KEYS", "ICONS", "KIT_CONTRACTS", "LABEL_MAX", "PRIMITIVE_NAMES", "cue_problems",
           "kit_param_problems", "kit_problems", "param_namespace", "param_refs", "resolve", "schema", "semantic_problems"]
