"""A6 (PLAN-authoring §5.3, §5.5): kit primitives beam, meter (gauge/bar/readout/graph) and track_map (presets), plus the
coverage report of ep-002..004 `expectedVisuals` vs the catalogue. Offline; frames drawn straight from params."""

import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "kit-demo-a6.json"
BASE = {"t0": 0.35, "t1": 5.0}

# key -> (primitive, ctx, golden time)
CASES = {
    "beam_light": ("beam", {**BASE, "title": "Light bounces back", "cues": {"pulseOn": [0.5]},
                            "params": {"kind": "light", "shape": "ray", "distance": 1.5,
                                       "target": {"kind": "wall", "surface": "white"}, "reflect": True}}, 1.25),
    "beam_black": ("beam", {**BASE, "title": "Black soaks up light", "cues": {"pulseOn": [0.5]},
                            "params": {"kind": "light", "shape": "cone", "distance": 1.5,
                                       "target": {"kind": "box", "surface": "black"}}}, 2.5),
    "beam_sound": ("beam", {**BASE, "title": "Sound echo", "cues": {"pulseOn": [0.5]},
                            "params": {"kind": "sound", "shape": "fan", "distance": 3, "range": 4,
                                       "target": {"kind": "wall", "surface": "shiny"}}}, 3.3),
    "meter_gauge": ("meter", {**BASE, "title": "Distance dropping", "cues": {"valueOn": [0.5, 2.0]},
                              "params": {"style": "gauge", "min": 0, "max": 3, "unit": "m", "values": [2.5, 0.4],
                                         "threshold": 0.5}}, 3.5),
    "meter_readout": ("meter", {**BASE, "title": "Distance readout", "cues": {"valueOn": [0.5, 1.5, 2.5]},
                                "params": {"style": "readout", "min": 0, "max": 3, "unit": "m",
                                           "values": [2.0, 1.0, 0.4], "threshold": 0.5}}, 3.6),
    "meter_graph": ("meter", {**BASE, "title": "Light over time", "cues": {"valueOn": [0.5, 1.2, 1.9, 2.6, 3.3]},
                              "params": {"style": "graph", "min": 0, "max": 100, "unit": "%", "label": "reading",
                                         "values": [90, 85, 10, 12, 88], "threshold": 50}}, 4.2),
    "meter_bar": ("meter", {**BASE, "title": "Grip strength", "cues": {"valueOn": [0.5, 2.0]},
                            "params": {"style": "bar", "min": 0, "max": 10, "values": [3, 9], "threshold": 8,
                                       "alertWhen": "above", "label": "squeeze"}}, 3.5),
    "track_line": ("track_map", {**BASE, "title": "Follow the line", "cues": {"startOn": [0.4]},
                                 "params": {"map": "line", "track": "s_curve", "path": "follow_line",
                                            "robot": {"body": "bolt", "sensors": ["down_left", "down_right"]}}}, 2.6),
    "track_zigzag": ("track_map", {**BASE, "title": "Wiggle along it", "cues": {"startOn": [0.4]},
                                   "params": {"map": "line", "track": "straight", "path": "zigzag",
                                              "robot": {"body": "bolt", "sensors": ["down"]}}}, 2.8),
    "track_overshoot": ("track_map", {**BASE, "title": "Too fast!", "cues": {"startOn": [0.4]},
                                      "params": {"map": "line", "track": "corner", "path": "overshoot_turn"}}, 3.0),
    "track_stop": ("track_map", {**BASE, "title": "Stop before the wall", "cues": {"startOn": [0.4]},
                                 "params": {"map": "room", "path": "stop_before",
                                            "obstacles": [{"x": 0.8, "y": 0.5}],
                                            "robot": {"body": "bolt", "sensors": ["front"]}}}, 5.0),
}


def test_registered_and_schemas_exist():
    from robotics101.cartoon import kit
    from robotics101.kitmeta import PRIMITIVE_NAMES, schema
    assert set(kit.PRIMITIVES) == set(PRIMITIVE_NAMES)                    # all seven primitives now exist
    for p in ("beam", "meter", "track_map"):
        assert schema(p)["type"] == "object"


@pytest.mark.parametrize("key", sorted(CASES))
def test_frame_golden_animated_and_inside_the_illustration_box(key, tmp_path):
    pytest.importorskip("manim")
    from kit_golden import assert_golden, frame, moving
    from robotics101.cartoon import visuals as VZ
    from robotics101.cartoon.layout import band_overlap, norm_box
    prim, ctx, t = CASES[key]
    assert_golden(frame("kit_" + prim, ctx, t), "kit_" + key, tmp_path)
    assert moving("kit_" + prim, ctx, t - 0.4, t + 0.3) > 0.2               # animated, never a still board
    g = VZ.visual("kit_" + prim)(t, ctx, VZ.default_box("illustration"))
    nb = norm_box(g.get_left()[0], g.get_bottom()[1], g.get_right()[0], g.get_top()[1])
    assert band_overlap(nb) == 0 and nb[0] >= -0.001 and nb[2] <= 1.001


def test_demo_spec_validates_and_expands():
    from robotics101.cartoon.episode import expand_episode
    from robotics101.characters import load_registry
    from robotics101.validation import validate_episode
    spec = json.loads(DEMO.read_text())
    assert validate_episode(spec).ok
    exp = expand_episode(spec, load_registry())
    used = {sh["kit"]["primitive"] for s in exp["scenes"] for sh in s.get("shots", []) if sh.get("kit")}
    assert used >= {"beam", "meter", "track_map"}


def _kit_problems(prim, params):
    from robotics101.kitmeta import kit_param_problems
    return kit_param_problems(prim, params)


@pytest.mark.parametrize("prim,mut,why", [
    ("beam", lambda p: p.update(kind="plasma"), "unknown kind"),
    ("beam", lambda p: p["target"].update(surface="gold"), "unknown surface"),
    ("beam", lambda p: p.update(distance=-1), "negative distance"),
    ("beam", lambda p: p.update(range=1.0), "distance beyond range"),
    ("meter", lambda p: p.update(style="dial"), "unknown style"),
    ("meter", lambda p: p["values"].append(999), "value outside range"),
    ("meter", lambda p: p.update(values=[1.0], style="graph"), "graph with one value"),
    ("meter", lambda p: p.update(threshold=-5), "threshold outside range"),
    ("track_map", lambda p: p.update(path="spin"), "unknown path"),
    ("track_map", lambda p: p.update(path="stop_before", obstacles=[]), "stop_before without obstacle"),
    ("track_map", lambda p: p.update(path="overshoot_turn", track="straight"), "overshoot without a corner"),
    ("track_map", lambda p: p.update(map="room"), "line path on a room map"),
    ("track_map", lambda p: p.update(track=[[2, 2], [0, 0]]), "polyline outside the map"),
])
def test_malformed_params_rejected(prim, mut, why):
    base = {"beam": CASES["beam_light"], "meter": CASES["meter_gauge"], "track_map": CASES["track_line"]}[prim][1]["params"]
    assert _kit_problems(prim, copy.deepcopy(base)) == []                   # the unmodified sample is valid
    p = copy.deepcopy(base)
    mut(p)
    assert _kit_problems(prim, p), why


def test_compare_hosts_new_primitives_and_cue_keys():
    from robotics101.kitmeta import CUE_KEYS
    assert CUE_KEYS["beam"] == ("pulseOn", "hitOn") and CUE_KEYS["track_map"] == ("startOn", "eventOn")
    panel = {"title": "white", "kit": {"primitive": "beam", "params": CASES["beam_light"][1]["params"]}}
    assert _kit_problems("compare", {"left": panel, "right": {**panel, "title": "black"}}) == []


def test_compare_of_two_beams_draws(tmp_path):
    pytest.importorskip("manim")
    from kit_golden import assert_golden, frame
    beam = CASES["beam_light"][1]["params"]
    black = copy.deepcopy(beam)
    black["target"]["surface"] = "black"
    ctx = {**BASE, "title": "White vs black", "cues": {"leftOn": [0.3], "rightOn": [0.4]},
           "params": {"left": {"title": "white", "kit": {"primitive": "beam", "params": beam}},
                      "right": {"title": "black", "kit": {"primitive": "beam", "params": black}}}}
    assert_golden(frame("kit_compare", ctx, 2.6), "kit_compare_beams", tmp_path)
