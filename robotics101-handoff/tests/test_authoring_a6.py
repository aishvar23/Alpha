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
    "parts_arm": ("labeled_parts", {**BASE, "title": "Parts of an arm", "cues": {"revealOn": [0.4, 0.8, 1.2]},
                                    "params": {"body": "arm", "parts": [
                                        {"id": "base", "label": "base", "anchor": "base"},
                                        {"id": "joint", "label": "joint", "anchor": "joint_2"},
                                        {"id": "grip", "label": "gripper", "anchor": "gripper"}]}}, 2.0),
    "parts_suction": ("labeled_parts", {**BASE, "title": "Suction gripper", "cues": {"revealOn": [0.4, 0.8]},
                                        "params": {"body": "suction_gripper", "parts": [
                                            {"id": "hose", "label": "air hose", "anchor": "hose"},
                                            {"id": "cup", "label": "suction cup", "anchor": "cup"}]}}, 2.0),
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


# ------------------------------------------------------------------ coverage report

def test_coverage_report_meets_target_and_is_committed():
    from robotics101.authoring import coverage as CV
    rep = CV.coverage()
    assert rep["needed"] == 23 and rep["covered"] >= 19 and rep["meetsTarget"]
    by_ep = {t["episode"]: t["covered"] for t in rep["topics"]}
    assert by_ep == {2: 7, 3: 7, 4: 5}
    assert rep["coverageWithoutKit"] < 0.3                                   # the kit is what makes the plan work
    gaps = {r["id"] for r in rep["visuals"] if r["status"] != "covered"}
    assert gaps == {"bolt_belly_sensor_side", "grip_strength", "dof_joints", "gripper_open_close"}
    committed = (ROOT / "docs" / "COVERAGE-authoring.md").read_text()
    assert committed == CV.markdown(rep), "regenerate: robotics101 authoring coverage --out docs/COVERAGE-authoring.md"
    assert json.loads((ROOT / "docs" / "COVERAGE-authoring.json").read_text()) == rep


def test_coverage_rules_cannot_show_blocks_and_missing_keywords_are_named():
    from robotics101.authoring import coverage as CV
    cat = {"templates": {}, "visuals": {}, "vignettes": {}, "visualPrefixes": {},
           "kit": {"meter": {"shows": ["bar", "threshold", "squish_animation"], "cannotShow": ["squish_animation"]}}}
    seq = {"topics": [{"topicId": "t", "title": "t", "episode": 9, "expectedVisuals": [
        {"id": "a", "need": "a", "keywords": ["bar", "threshold"]},
        {"id": "b", "need": "b", "keywords": ["bar", "squish_animation"]},
        {"id": "c", "need": "c", "keywords": ["teleport"]}]}]}
    ents = [{"kind": "kit", "name": "meter", **cat["kit"]["meter"], "teaches": [], "presets": {}}]
    import robotics101.authoring.coverage as mod
    orig = mod.C.entries
    mod.C.entries = lambda c=None: ents
    try:
        rep = CV.coverage(episodes=(9,), seq=seq)
    finally:
        mod.C.entries = orig
    st = {r["id"]: r for r in rep["visuals"]}
    assert st["a"]["status"] == "covered" and st["b"]["status"] == "partial" and st["c"]["status"] == "gap"
    assert st["b"]["missingKeywords"] == ["squish_animation"] or st["b"]["coveredBy"] == []
    assert rep["coverage"] == round(1 / 3, 3)


def test_cli_coverage(capsys, tmp_path):
    from robotics101.cli import main
    out = tmp_path / "c.md"
    assert main(["authoring", "coverage", "--out", str(out)]) == 0
    assert "19 of 23" in capsys.readouterr().out and out.with_suffix(".json").is_file()


def test_threshold_and_param_refs_resolve_before_schema_check():
    from robotics101.kitmeta import kit_problems
    kit = {"primitive": "meter", "params": {"style": "readout", "unit": "m", "max": 2, "values": "$readings",
                                            "threshold": "$t"}}
    assert kit_problems(kit, {"readings": [1.5, 0.4], "t": 0.5}, []) == []
    assert any("$t" in m for m in kit_problems(kit, {"readings": [1.0]}, []))
    assert kit_problems(kit, {"readings": [1.5, 9.9], "t": 0.5}, [])           # resolved value outside min..max


# ------------------------------------------------------------------ parts must be attached (no floating pieces)

def _components(parts, eps=0.012):
    boxes = []
    for m in parts:
        if m.get_width() <= 0 and m.get_height() <= 0:
            continue
        boxes.append((m.get_left()[0] - eps, m.get_right()[0] + eps, m.get_bottom()[1] - eps, m.get_top()[1] + eps))
    comp = list(range(len(boxes)))

    def find(i):
        while comp[i] != i:
            comp[i] = comp[comp[i]]
            i = comp[i]
        return i
    for i, a in enumerate(boxes):
        for j, b in enumerate(boxes[:i]):
            if a[0] <= b[1] and b[0] <= a[1] and a[2] <= b[3] and b[2] <= a[3]:
                comp[find(i)] = find(j)
    return len({find(i) for i in range(len(boxes))})


@pytest.mark.parametrize("name", ["robot", "arm", "claw_gripper", "suction_gripper", "soft_gripper", "ir_sensor"])
def test_body_parts_are_attached_through_the_animation(name):
    pytest.importorskip("manim")
    from robotics101.cartoon.kit.bodies import body
    for t in (0.0, 0.7, 1.4, 2.1, 2.8):
        g = body(name, t)
        parts = [m for m in g.submobjects if not getattr(m, "decor", False) and m.get_width() < 3.99]
        assert _components(parts) == 1, f"{name} has a floating part at t={t}"


def test_compare_arm_gripper_is_attached_to_the_arm_tip_in_every_phase():
    pytest.importorskip("manim")
    import numpy as np
    from robotics101.cartoon import vignettes as V
    from robotics101.cartoon.kit import arm_rig
    for t in np.linspace(0.0, V.ARM_PERIOD, 17):
        target, _ = V.arm_target(float(t))
        _, tip = V._ik(target)
        gr = arm_rig.gripper(tip, 0.088)
        assert _components(list(gr.submobjects), 0.002) == 1
        wrist = gr.submobjects[-1].get_center()
        assert np.allclose(wrist[:2], tip[:2], atol=1e-6)               # joint sits exactly on the arm tip
        assert gr.get_top()[1] >= tip[1] - 1e-6 and gr.get_bottom()[1] < tip[1]


def _kit_part(g, name):
    for m in g.get_family():
        if getattr(m, "kit_part", None) == name:
            return m
    raise AssertionError(f"missing kit_part {name!r}")


def test_suction_hose_is_curved_and_its_ends_stay_on_the_arm():
    pytest.importorskip("manim")
    import numpy as np
    from robotics101.cartoon.kit.bodies import body
    from robotics101.kitmeta import BODIES
    for t in (0.0, 0.7, 1.4, 2.1, 2.8):
        g = body("suction_gripper", t)
        hose, wrist, collar, tip = (_kit_part(g, n) for n in ("hose", "wrist", "hose_collar", "hose_tip"))
        start, end = np.array(hose.get_start()), np.array(hose.get_end())
        # start sits on the wrist (the arm/body); the collar marks the joint
        assert wrist.get_left()[0] - 0.08 <= start[0] <= wrist.get_right()[0] + 0.08
        assert wrist.get_bottom()[1] - 0.08 <= start[1] <= wrist.get_top()[1] + 0.08
        assert np.linalg.norm(start[:2] - collar.get_center()[:2]) < 0.08
        assert np.linalg.norm(end[:2] - tip.get_center()[:2]) < 0.08
        # not a straight bar: the path bows well away from the chord
        chord = end - start
        length = float(np.linalg.norm(chord[:2]))
        assert length > 0.8
        normal = np.array([-chord[1], chord[0]]) / length
        bow = max(abs(float(np.dot((np.array(hose.point_from_proportion(a)) - start)[:2], normal)))
                  for a in np.linspace(0, 1, 24))
        assert bow > 0.25, f"hose looks straight at t={t}: bow={bow:.3f}"
        # the hose anchor used by labels still sits on the hose
        ax, ay = (BODIES["suction_gripper"]["hose"][0] * 4.0, BODIES["suction_gripper"]["hose"][1] * 4.0)
        near = min(np.linalg.norm(np.array(hose.point_from_proportion(a))[:2] - (ax, ay))
                   for a in np.linspace(0, 1, 24))
        assert near < 0.25, f"hose anchor misses the hose at t={t}: {near:.3f}"


def test_suction_cup_opens_downward_and_the_rim_touches_the_object():
    pytest.importorskip("manim")
    import numpy as np
    from robotics101.cartoon.kit.bodies import body
    from robotics101.kitmeta import BODIES
    for t in (0.0, 0.7, 1.4, 2.1, 2.8):
        g = body("suction_gripper", t)
        cup, opening, obj, shaft = (_kit_part(g, n) for n in ("cup", "cup_opening", "object", "shaft"))
        # wider at the rim than at the neck (a bell, not a bowl)
        assert cup.get_width() > 1.5 * shaft.get_width()
        # the opening is at the bottom of the cup, below its vertical centre
        mid = 0.5 * (cup.get_top()[1] + cup.get_bottom()[1])
        assert opening.get_center()[1] < mid
        assert abs(opening.get_bottom()[1] - cup.get_bottom()[1]) < 0.10
        # rim (cup bottom) touches the object (object top)
        gap = obj.get_top()[1] - cup.get_bottom()[1]
        assert -0.06 <= gap <= 0.10, f"rim does not touch the object at t={t}: gap={gap:.3f}"
        # cup stays on the shaft neck, object stays under the rim (one attached body)
        parts = [m for m in g.submobjects if not getattr(m, "decor", False) and m.get_width() < 3.99]
        assert _components(parts) == 1, f"suction gripper comes apart at t={t}"
        # the cup label anchor stays on the cup body
        ax, ay = (BODIES["suction_gripper"]["cup"][0] * 4.0, BODIES["suction_gripper"]["cup"][1] * 4.0)
        assert cup.get_left()[0] - 0.05 <= ax <= cup.get_right()[0] + 0.05
        assert cup.get_bottom()[1] - 0.05 <= ay <= cup.get_top()[1] + 0.05
