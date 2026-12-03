"""A5 (PLAN-authoring §5.2-5.4): the `kit` shot field, per-primitive schemas and the first four primitives
(labeled_parts, flow, steps, compare). Offline; frames are drawn straight from params (no episode render)."""

import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "kit-demo-a5.json"
PRIMS = ("labeled_parts", "flow", "steps", "compare")

CTX = {
    "labeled_parts": {"title": "Distance sensor", "t0": 0.35, "t1": 4.0,
                      "cues": {"revealOn": [0.8, 1.8], "highlightOn": [2.6]},
                      "params": {"body": "sensor_module", "highlight": "speaker",
                                 "parts": [{"id": "speaker", "label": "sends a sound", "anchor": "emitter"},
                                           {"id": "mic", "label": "hears the echo", "anchor": "receiver"}]}},
    "flow": {"title": "Brain to servo to arm", "t0": 0.35, "t1": 4.0, "cues": {"activeOn": [0.8, 1.8, 2.8]},
             "params": {"nodes": [{"id": "brain", "label": "BRAIN", "icon": "think"},
                                  {"id": "servo", "label": "SERVO", "icon": "motor"},
                                  {"id": "arm", "label": "ARM", "icon": "act"}],
                        "edges": [["brain", "servo"], ["servo", "arm"]]}},
    "steps": {"title": "High-five in three steps", "t0": 0.35, "t1": 4.0, "cues": {},
              "params": {"steps": [{"label": "brain decides", "icon": "think"},
                                   {"label": "servo turns", "icon": "motor"},
                                   {"label": "high-five!", "icon": "check"}]}},
    "compare": {"title": "Actuators make things move", "t0": 0.35, "t1": 4.0, "cues": {"leftOn": [0.8], "rightOn": [1.8]},
                "params": {"left": {"title": "motors: wheels", "vignette": "rover"},
                           "right": {"title": "servos: arms", "vignette": "arm"}, "verdict": "none"}},
}


def test_registered_and_schemas_exist():
    from robotics101.cartoon import kit
    from robotics101.kitmeta import schema
    for p in PRIMS:
        assert p in kit.PRIMITIVES
        assert schema(p)["type"] == "object"


@pytest.mark.parametrize("prim", PRIMS)
def test_frame_golden_animated_and_inside_the_illustration_box(prim, tmp_path):
    pytest.importorskip("manim")
    from kit_golden import assert_golden, frame, moving
    from manim import VGroup
    from robotics101.cartoon import visuals as VZ
    from robotics101.cartoon.layout import band_overlap, norm_box
    ctx = CTX[prim]
    assert_golden(frame("kit_" + prim, ctx, 3.5), "kit_" + prim, tmp_path)
    assert moving("kit_" + prim, ctx, 1.2, 2.6) > 0.3                       # animated, never a still board
    box = VZ.default_box("illustration")
    g = VZ.visual("kit_" + prim)(3.5, ctx, box)
    nb = norm_box(g.get_left()[0], g.get_bottom()[1], g.get_right()[0], g.get_top()[1])
    assert band_overlap(nb) == 0                                            # clear of the caption band
    assert nb[0] >= -0.001 and nb[2] <= 1.001                               # within the frame


def test_demo_spec_validates_and_expands():
    from robotics101.cartoon.episode import expand_episode
    from robotics101.characters import load_registry
    from robotics101.validation import validate_episode
    spec = json.loads(DEMO.read_text())
    assert validate_episode(spec).ok
    exp = expand_episode(spec, load_registry())
    used = {sh["kit"]["primitive"] for s in exp["scenes"] for sh in s.get("shots", []) if sh.get("kit")}
    assert used == set(PRIMS)


def _with_kit(kit):
    spec = json.loads(DEMO.read_text())
    sc = next(s for s in spec["scenes"] if s["sceneId"] == "scene-006")
    sh = next(x for x in sc["shots"] if x.get("kit", {}).get("primitive") == "flow")
    sh["kit"] = kit
    return spec


@pytest.mark.parametrize("mut,why", [
    (lambda k: k.update(primitive="nope"), "unknown primitive"),
    (lambda k: k["params"]["nodes"][0].update(label="X" * 30), "label too long"),
    (lambda k: k["params"]["edges"].append(["brain", "ghost"]), "unknown edge node"),
    (lambda k: k["params"]["nodes"][0].update(icon="no_such_icon"), "unknown icon"),
    (lambda k: k["params"].update(nodes="x"), "bad nodes"),
    (lambda k: k.update(cues={"bogusOn": "word:brain"}), "unknown cue key"),
    (lambda k: k.update(cues={"activeOn": "word:zzzzzz"}), "cue word not spoken"),
    (lambda k: k["params"]["nodes"][0].update(label="$missing"), "unresolved $param"),
])
def test_malformed_kit_is_rejected(mut, why):
    from robotics101.validation import validate_episode
    kit = copy.deepcopy(json.loads(DEMO.read_text())["scenes"][5]["shots"][2]["kit"])
    mut(kit)
    assert not validate_episode(_with_kit(kit)).ok, why


def test_kit_field_is_additive_only_old_specs_unchanged():
    from robotics101.validation import validate_episode
    spec = json.loads((ROOT / "examples" / "episode-001-cartoon.json").read_text())
    assert validate_episode(spec).ok
