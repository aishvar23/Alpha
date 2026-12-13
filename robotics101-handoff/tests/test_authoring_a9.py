"""A9: topic-agnostic ``cartoon_concept`` template (staged), render preflight, ep-001 locks untouched."""

from __future__ import annotations

import copy
import json

import pytest

from robotics101.authoring import ROOT
from robotics101.templates.registry import get_template

GOLDEN = ROOT / "tests" / "golden" / "authoring" / "robots_sense_think_act" / "episode.source.json"


def _concept_spec(params=None) -> dict:
    spec = json.loads(GOLDEN.read_text(encoding="utf-8"))
    sc = spec["scenes"][3]
    sc["template"] = "cartoon_concept"
    sc["parameters"] = params if params is not None else {"layout": "diagram", "diagram": "beam",
                                                            "values": copy.deepcopy(sc["parameters"])}
    return spec


def test_cartoon_concept_params_are_optional_typed_and_closed():
    v = get_template("cartoon", "cartoon_concept").validate_params
    assert v({}) == []
    assert v({"layout": "split", "diagram": "compare", "props": ["box", "lamp"], "values": {"d": 2, "xs": [1, 0.5]}}) == []
    assert v({"layout": "wide"}) and v({"diagram": "graph"}) and v({"props": ["tree"]})
    assert v({"props": ["box"] * 2}) and v({"props": ["box", "lamp", "flag", "marker", "stopwatch"]})
    assert v({"values": {"d": "two"}}) and v({"values": [1]}) and v({"values": {"d": []}})
    assert v({"rangeMeters": 2}) == ["unknown parameter 'rangeMeters'"]


def test_cartoon_concept_validates_and_dollar_params_resolve_from_values():
    from robotics101.validation import validate_episode
    rep = validate_episode(_concept_spec())
    assert rep.ok, [e.message for e in rep.errors]
    bad = _concept_spec({"layout": "diagram"})                 # $rangeMeters etc. now resolve nowhere
    assert any("does not resolve" in e.message for e in validate_episode(bad).errors)


def test_cartoon_concept_is_staged_and_catalogue_is_consistent():
    from robotics101.authoring import catalog as C
    from robotics101.cartoon.scenes import STAGING
    assert C.card_problems() == []
    assert "cartoon_concept" not in C.staging_deferred() and "cartoon_concept" in STAGING
    assert "cartoon_concept" in C.build_catalog()["templates"]
    assert C.unstaged_templates(_concept_spec()) == []
    assert C.unstaged_templates(json.loads(GOLDEN.read_text())) == []


@pytest.fixture
def concept_unstaged(monkeypatch):
    """The fail-loudly guard still protects any template without staging (simulated by removing cartoon_concept's)."""
    from robotics101.cartoon import scenes
    monkeypatch.delitem(scenes.STAGING, "cartoon_concept")


def test_render_fails_loudly_before_any_voice_work(tmp_path, capsys, concept_unstaged):
    from robotics101 import cli
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(_concept_spec()), encoding="utf-8")
    out = tmp_path / "bundle"
    rc = cli.main(["render", str(p), "--out", str(out), "--tts", "fixture"])
    err = capsys.readouterr().err
    assert rc != 0 and "cartoon_concept" in err and "no renderer staging" in err
    assert not out.exists() or not any(out.rglob("*.wav"))          # nothing voiced, nothing rendered


def test_renderer_itself_has_no_silent_fallback(tmp_path, concept_unstaged):
    from robotics101.cartoon.scenes import STAGING, build_scene
    assert "cartoon_concept" not in STAGING
    with pytest.raises(KeyError, match="cartoon_concept"):
        build_scene({"template": "cartoon_concept", "parameters": {}},
                    {"sceneId": "scene-x", "beats": [], "scene_duration_s": 1.0}, tmp_path)


EP001_LOCKED_CODE = "bfb824c818f10a8abdd8311212d6d7dbe0b6b14586f33d0a63b97ab5aa970d8a"


def test_ep001_scene_locks_are_untouched_and_pin_the_pre_concept_renderer():
    """The ep-001 locks (approvals/ is never edited by code) still pin the renderer hash from before the A9
    cartoon_concept staging; the staging changed cartoon/ so every ep-001 scene needs the owner's re-approval before an
    approved ep-001 stitch (the lock check reports it; it is never auto-approved)."""
    from robotics101.cartoon.approvals import code_sha256
    locks = json.loads((ROOT / "approvals" / "ep-001" / "scene_approvals.json").read_text())["scenes"]
    assert len(locks) == 9 and {r["codeSha256"] for r in locks.values()} == {EP001_LOCKED_CODE}
    assert code_sha256() != EP001_LOCKED_CODE


def test_normalize_scene_is_deterministic_and_meaning_preserving():
    from robotics101.authoring.pipeline import normalize_scene
    raw = {"sceneId": "scene-002", "template": "cartoon_concept", "schemaVersion": "1.3", "background": "lab_bench",
           "beats": [{"type": "music", "id": "sting_up"}, {"type": "line", "speaker": "maya", "text": "Hi", "id": "x"},
                     {"type": "music", "cue": "calm", "id": "y"}]}
    sc, notes = normalize_scene(raw)
    assert sc["background"] == {"theme": "lab_bench"} and "schemaVersion" not in sc and len(notes) == 3
    assert sc["beats"][0] == {"type": "music", "cue": "sting_up"} and sc["beats"][1]["id"] == "x"
    assert sc["beats"][2] == {"type": "music", "cue": "calm", "id": "y"}            # never clobbers a real cue
    assert raw["background"] == "lab_bench"                                           # input untouched
    assert normalize_scene({**sc})[1] == [] and normalize_scene({"sceneId": "s", "background": "auto"})[1] == []


def test_writer_schema_forbids_null_templates_and_visual_beats():
    import jsonschema
    from robotics101.authoring.pipeline import revise_schema, script_schema
    item = script_schema()["properties"]["scene"]
    ok = {"sceneId": "s", "template": "cartoon_concept", "beats": [{"type": "line"}]}
    jsonschema.validate(ok, item)
    for bad in ({**ok, "template": None}, {**ok, "beats": [{"type": "visual", "kit": {}}]}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, item)
    assert revise_schema()["properties"]["scenes"]["items"] == item


def test_editorial_notes_come_from_the_approved_review(tmp_path):
    from robotics101.authoring.pipeline import editorial_notes
    assert editorial_notes(tmp_path) == "none"
    rv = tmp_path / "review"
    rv.mkdir()
    (rv / "R1.approval.json").write_text(json.dumps({"decision": "approved", "notes": "drop the 1 mm figure"}))
    (rv / "R1.edits.json").write_text(json.dumps({"edits": [{"id": "a", "from": "x", "to": "y", "why": "z"}]}))
    assert editorial_notes(tmp_path) == {"approvalNotes": "drop the 1 mm figure",
                                         "edits": [{"from": "x", "to": "y", "why": "z"}]}
    (rv / "R1.approval.json").write_text(json.dumps({"decision": "changes_requested", "notes": "no"}))
    assert "approvalNotes" not in editorial_notes(tmp_path)


def test_repeated_section_theme_becomes_auto_and_validates():
    from robotics101.authoring.pipeline import normalize_backgrounds
    from robotics101.validation import validate_episode
    spec = json.loads(GOLDEN.read_text(encoding="utf-8"))
    for sc in spec["scenes"][2:4]:
        sc["background"] = {"theme": "lab_bench"}
    assert any("same background theme" in e.message for e in validate_episode(spec).errors)
    notes = normalize_backgrounds(spec["scenes"])
    assert len(notes) == 1 and spec["scenes"][3]["background"] == "auto"
    assert spec["scenes"][2]["background"] == {"theme": "lab_bench"}
    assert validate_episode(spec).ok and normalize_backgrounds(spec["scenes"]) == []


def test_bare_pause_gets_one_second():
    from robotics101.authoring.pipeline import normalize_scene
    sc, notes = normalize_scene({"sceneId": "s", "beats": [{"type": "pause"}, {"type": "pause", "seconds": 0.5}]})
    assert [b["seconds"] for b in sc["beats"]] == [1.0, 0.5] and len(notes) == 1


def test_live_provider_streams_instead_of_one_long_request(monkeypatch):
    """Long writer calls (revise) must use the streaming API: a plain request is cut off after ~7 minutes."""
    import types
    from robotics101.authoring import llm as L
    calls = []

    class Stream:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get_final_message(self):
            usage = types.SimpleNamespace(input_tokens=5, output_tokens=7, server_tool_use=None)
            return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text="{}")], usage=usage,
                                         stop_reason="end_turn")

    class Messages:
        def stream(self, **kw): calls.append(kw); return Stream()
        def create(self, **kw): raise AssertionError("non-streaming create must not be used")

    prov = L.AnthropicProvider.__new__(L.AnthropicProvider)
    prov._client = types.SimpleNamespace(messages=Messages())
    out = prov._raw("k", "revise", "m", [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
                    {}, 100)
    assert out["output"] == "{}" and out["usage"]["outputTokens"] == 7 and calls[0]["max_tokens"] == 100


def test_gesture_a_speaker_cannot_perform_is_dropped_valid_ones_kept():
    from robotics101.authoring.pipeline import normalize_scene
    from robotics101.characters import load_registry
    reg = load_registry()
    bad = next(a for a in ("point", "cheer", "wave", "flip") if not reg.get("bolt").allows_action(a))
    good = sorted(reg.get("bolt").actions)[0]
    sc, notes = normalize_scene({"sceneId": "s", "beats": [
        {"type": "line", "speaker": "bolt", "text": "Hi", "action": bad},
        {"type": "line", "speaker": "bolt", "text": "Yo", "action": good}]})
    assert "action" not in sc["beats"][0] and sc["beats"][1]["action"] == good and len(notes) == 1


def test_layout_and_visual_change_are_deferred_to_bind_only_for_shotless_templates():
    from robotics101.authoring.pipeline import defer_visual_gates

    def report():
        return {"status": "fail", "gates": [
            {"id": "layout", "ok": False, "blocking": True, "message": "m"},
            {"id": "engagement.visual_change", "ok": False, "blocking": True, "message": "m"},
            {"id": "facts.claims", "ok": False, "blocking": True, "message": "m"}]}
    d = defer_visual_gates(report(), _concept_spec())
    by = {g["id"]: g for g in d["gates"]}
    assert not by["layout"]["blocking"] and by["layout"]["message"].startswith("deferred")
    assert not by["engagement.visual_change"]["blocking"] and by["facts.claims"]["blocking"]
    assert d["status"] == "fail"                                         # facts.claims still blocks
    from robotics101.cartoon.episode import DEFAULT_SHOTS
    gold = json.loads(GOLDEN.read_text(encoding="utf-8"))               # only default-shot templates: untouched
    gold["scenes"] = [sc for sc in gold["scenes"] if sc["template"] in DEFAULT_SHOTS]
    assert gold["scenes"]
    assert defer_visual_gates(report(), gold)["gates"] == report()["gates"]


def test_invented_chant_flag_is_dropped():
    from robotics101.authoring.pipeline import normalize_scene
    sc, notes = normalize_scene({"sceneId": "s", "beats": [{"type": "line", "speaker": "maya", "text": "Sense!", "chant": True}]})
    assert "chant" not in sc["beats"][0] and len(notes) == 1


def test_revise_without_returned_mapping_keeps_the_scenes_claims():
    from robotics101.authoring.pipeline import merge_revised_line_claims as m
    old = [{"sceneId": "a", "beat": 1, "claimIds": ["c-01"]}, {"sceneId": "b", "beat": 2, "claimIds": ["c-02"]}]
    assert m(old, None) == old and m(old, []) == old
    new = [{"sceneId": "a", "beat": 1, "claimIds": ["c-03"]}]
    assert sorted(m(old, new), key=lambda x: x["sceneId"]) == [new[0], old[1]]       # a returned entry overrides per beat


def _scene(sid, *texts):
    return {"sceneId": sid, "beats": [{"type": "line", "speaker": "maya", "text": t, "explain": True} if t else
                                      {"type": "sfx", "id": "boing"} for t in texts]}


def test_revise_partial_mapping_is_a_per_beat_override_and_follows_inserted_beats():
    """Regression (ep-002 R2): the reviser returned mappings for only 1–6 lines of a scene (and inserted beats that shift
    indices); the old merge replaced the scene's whole mapping, unmapping 29 teaching lines."""
    from robotics101.authoring.pipeline import merge_revised_line_claims as m
    old_sc = {"a": _scene("a", "One.", "Two.", None, "Three."), "b": _scene("b", "Bee.")}
    old = [{"sceneId": "a", "beat": 0, "claimIds": ["c-01"]}, {"sceneId": "a", "beat": 1, "claimIds": ["c-02"]},
           {"sceneId": "a", "beat": 3, "claimIds": ["c-03"]}, {"sceneId": "b", "beat": 0, "claimIds": ["c-09"]}]
    new_sc = {"a": _scene("a", "One.", None, "Two.", None, "Three.", "Four."), "b": old_sc["b"]}   # sfx inserted, a line added
    got = m(old, [{"sceneId": "a", "beat": 5, "claimIds": ["c-04"]}], old_sc, new_sc)
    by = {(x["sceneId"], x["beat"]): x["claimIds"] for x in got}
    assert by == {("a", 0): ["c-01"], ("a", 2): ["c-02"], ("a", 4): ["c-03"], ("a", 5): ["c-04"], ("b", 0): ["c-09"]}


def test_revise_reworded_line_keeps_its_mapping_in_place_but_not_when_it_also_moved():
    from robotics101.authoring.pipeline import merge_revised_line_claims as m
    old = [{"sceneId": "a", "beat": 0, "claimIds": ["c-01"]}, {"sceneId": "a", "beat": 1, "claimIds": ["c-02"]}]
    old_sc = {"a": _scene("a", "One.", "Two.")}
    in_place = {"a": _scene("a", "One.", "Two, reworded.")}
    assert m(old, None, old_sc, in_place) == old
    moved = {"a": _scene("a", None, "One.", "Two, reworded.")}                # reworded AND shifted: cannot be followed
    assert m(old, None, old_sc, moved) == [{"sceneId": "a", "beat": 1, "claimIds": ["c-01"]}]
    dup_old, dup_new = {"a": _scene("a", "Same.", "Same.")}, {"a": _scene("a", None, "Same.", "Same.")}
    dm = [{"sceneId": "a", "beat": 0, "claimIds": ["c-01"]}, {"sceneId": "a", "beat": 1, "claimIds": ["c-02"]}]
    assert {x["beat"]: x["claimIds"] for x in m(dm, None, dup_old, dup_new)} == {1: ["c-01"], 2: ["c-02"]}


def test_revised_scene_inherits_the_scene_level_fields_it_omitted():
    """Regression (ep-002 R2): the reviser returned scene-003/004 with only sceneId/template/background/beats."""
    from robotics101.authoring.pipeline import inherit_scene_fields as inh
    old = {"sceneId": "a", "title": "T", "sequence": 2, "engine": "cartoon", "parameters": {"x": 1}, "concepts": [{"id": "k"}],
           "template": "t", "beats": [{"type": "pause"}]}
    new, notes = inh(old, {"sceneId": "a", "template": "t2", "beats": []})
    assert new["title"] == "T" and new["sequence"] == 2 and new["parameters"] == {"x": 1} and new["template"] == "t2"
    assert new["beats"] == [] and len(notes) == 1 and "title" in notes[0]
    new["parameters"]["x"] = 9
    assert old["parameters"] == {"x": 1}                                              # inherited by copy
    full = dict(old, template="t3")
    assert inh(old, full) == (full, []) and inh(None, full) == (full, [])


def test_r1_editorial_decisions_reach_the_critique_prompt(tmp_path, monkeypatch):
    """The critic must see the owner's R1 notes/edits (they supersede the outline), like the writer and reviser do."""
    import yaml
    from robotics101.authoring import handwritten_ep001 as H
    from robotics101.authoring import pipeline as PL
    from robotics101.authoring import prompts as P
    from robotics101.authoring.llm import MissingFixture
    from robotics101.authoring.review import approval_path, packet, packet_sha256
    from robotics101.authoring.schemas import write_artifact
    allow = yaml.safe_load(H.ALLOWLIST.read_text())
    r1 = PL.run(H.REQUEST, out_root=tmp_path / "o", fixture_dir=H.FIXTURE_DIR, allowlist=allow, stop_after="R1")
    assert PL.editorial_notes(r1.run_dir) == "none"
    write_artifact(approval_path(r1.run_dir, "R1"), {
        "point": "R1", "approvedSha256": packet_sha256(packet(r1.run_dir, "R1")), "reviewer": "test-owner",
        "decision": "approved", "timestamp": "t", "notes": "Drop the surfaces lesson; say 'precisely' without a figure."},
        "review_approval")
    (r1.run_dir / "review" / "R1.edits.json").write_text(json.dumps({"edits": [{"id": "e1", "what": "removed lesson X"}]}))
    seen = []
    real = P.render

    def spy(pid, **v):
        seen.append((pid, v))
        if pid in ("script", "revise"):                       # keep the recorded script/revise keys; only critique sees the notes
            v = {**v, "editorial": "none"}
        return real(pid, **v)
    monkeypatch.setattr(PL.P, "render", spy)
    with pytest.raises(MissingFixture):                       # the recorded critique fixture was keyed without the notes
        PL.run(H.REQUEST, out_root=tmp_path / "x", fixture_dir=H.FIXTURE_DIR, allowlist=allow, resume_from=r1.run_dir)
    crit = [v for pid, v in seen if pid == "critique"]
    assert crit and crit[0]["editorial"]["approvalNotes"].startswith("Drop the surfaces lesson")
    assert crit[0]["editorial"]["edits"] == [{"what": "removed lesson X"}]
    text = real("critique", rubric={}, facts={}, cast={}, episode={}, editorial=crit[0]["editorial"])
    assert "removed lesson X" in text and "never flag" in text


def test_owner_polish_edits_lines_claims_objectives_and_accepts_rubric():
    from robotics101.authoring.pipeline import AuthoringError, accepted_rubric, apply_polish
    spec = {"learningObjectives": ["A", "B"], "scenes": [_scene("s", "One.", None, "Two.")]}
    lc = [{"sceneId": "s", "beat": 0, "claimIds": ["c-01", "c-10"]}, {"sceneId": "s", "beat": 2, "claimIds": ["c-02"]}]
    pol = {"source": "owner", "lineEdits": [{"sceneId": "s", "beat": 2, "text": "Two!", "explain": False}],
           "lineClaims": [{"sceneId": "s", "beat": 0, "claimIds": ["c-01"]}, {"sceneId": "s", "beat": 2, "claimIds": []}],
           "dropLearningObjectives": ["B"], "acceptRubric": {"accuracy": 4}}
    sp, got, notes = apply_polish(spec, lc, pol)
    assert sp["learningObjectives"] == ["A"] and sp["scenes"][0]["beats"][2] == {"type": "line", "speaker": "maya", "text": "Two!"}
    assert got == [{"sceneId": "s", "beat": 0, "claimIds": ["c-01"]}] and spec["learningObjectives"] == ["A", "B"]
    with pytest.raises(AuthoringError):
        apply_polish(spec, lc, {"source": "o", "lineEdits": [{"sceneId": "s", "beat": 1, "text": "x"}]})   # sfx beat
    g = [{"id": "rubric.accuracy", "ok": False, "value": 4, "message": "m"}, {"id": "rubric.fun", "ok": False, "value": 3, "message": "m"}]
    out = accepted_rubric(g, pol)
    assert out[0]["ok"] and "accepted by the owner" in out[0]["message"] and not out[1]["ok"]
    assert accepted_rubric(g, None) == g

def test_binder_gets_kit_shapes_and_param_schemas_and_valid_kits_resolve():
    """Regression (ep-002 bind): kit candidates carried names only, so the binder wrote {name, params} with invented
    params. Candidates now carry the primitive and the prompt gets every kit's params JSON schema + cue keys."""
    from robotics101.authoring.catalog import build_catalog
    from robotics101.authoring.pipeline import bind_candidates, binding_problems, kit_contracts
    from robotics101.kitmeta import PRIMITIVE_NAMES, schema
    k = kit_contracts()
    assert set(k) == set(PRIMITIVE_NAMES)
    assert k["beam"]["paramsSchema"]["required"] == schema("beam")["required"] and \
        k["beam"]["paramsSchema"]["additionalProperties"] is False and "pulseOn" in k["beam"]["cueKeys"]
    assert "icon" in json.dumps(k["steps"]["paramsSchema"]) and k["meter"]["shape"]["primitive"] == "meter"
    spec = json.loads(GOLDEN.read_text(encoding="utf-8"))
    outline = {"scenes": [{"sceneId": s["sceneId"], "concept": None, "beats": []} for s in spec["scenes"]]}
    cat = build_catalog()
    kits = [c for sc in bind_candidates(spec, outline, cat) for c in sc["candidates"] if c["kind"] == "kit"]
    assert kits and all(c["primitive"] == c["name"] for c in kits)
    sc = spec["scenes"][3]
    good = {"sceneId": sc["sceneId"], "fromBeat": 0, "toBeat": 0, "kind": "kit",
            "kit": {"primitive": "beam", "params": {"kind": "light", "target": {"kind": "box", "surface": "black"},
                                                    "distance": 1.0}}}
    assert binding_problems(spec, {"bindings": [good]}, {"gaps": []}, cat) == []
    bad = {**good, "kit": {"name": "beam", "params": {"mode": "pulse"}}}
    assert binding_problems(spec, {"bindings": [bad]}, {"gaps": []}, cat)


def test_null_valued_undeclared_keys_are_dropped_before_the_schema_check():
    """Regression (ep-002 bind): {"toBeatNote": null} failed the whole reply on additionalProperties."""
    from robotics101.authoring.llm import _schema_errors_for, drop_null_extras
    sch = {"type": "object", "additionalProperties": False, "properties": {"items": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "properties": {"a": {"type": "integer"}, "n": {}}}}}}
    doc = {"items": [{"a": 1, "toBeatNote": None, "n": None}, {"a": 2, "junk": "x"}]}
    out = drop_null_extras(doc, sch)
    assert out["items"][0] == {"a": 1, "n": None} and out["items"][1] == {"a": 2, "junk": "x"}
    assert _schema_errors_for(sch, out)                               # an invented key WITH a value still fails


def test_bindings_never_turn_gag_lines_into_teaching_lines():
    """Regression (ep-002 bind, scene-004): a binding 0-10 spanning Bolt's stopwatch/bananas gags put them in an
    illustration shot, cartoon expansion stamped explain=True on them, and facts.claims went 24 -> 27 unmapped. Bindings
    are split at non-teaching lines; the binder also gets each scene's mustCover (its explain beats)."""
    from robotics101.authoring.catalog import build_catalog
    from robotics101.authoring.pipeline import bind_candidates, explain_beats, fit_bindings_to_teaching
    L = lambda t, e=False: {"type": "line", "speaker": "maya", "text": t, **({"explain": True} if e else {})}
    sc = {"sceneId": "s", "beats": [L("Light bounces back.", True), {"type": "sfx", "id": "pop"}, L("Bananas!"),
                                    L("It times the trip.", True), {"type": "sfx", "id": "pop"}, L("Nice try!")]}
    spec = {"scenes": [sc]}
    assert explain_beats(sc) == [0, 3]
    b = {"sceneId": "s", "fromBeat": 0, "toBeat": 5, "kind": "kit",
         "kit": {"primitive": "beam", "params": {}, "cues": {"hitOn": "word:bounces"}}}
    gap = {"sceneId": "s", "fromBeat": 2, "toBeat": 2, "kind": "gap"}
    out, notes = fit_bindings_to_teaching(spec, {"bindings": [b, gap]})
    got = [(x["fromBeat"], x["toBeat"]) for x in out["bindings"] if x["kind"] == "kit"]
    assert got == [(0, 1), (3, 4)] and notes
    kits = [x["kit"] for x in out["bindings"] if x["kind"] == "kit"]
    assert kits[0].get("cues") == {"hitOn": "word:bounces"} and "cues" not in kits[1]   # cue word not in beat 3
    assert out["bindings"][-1] == gap and b["toBeat"] == 5                             # gaps + input untouched
    only_gags = {"sceneId": "s", "fromBeat": 5, "toBeat": 5, "kind": "visual", "visual": "x"}
    assert fit_bindings_to_teaching(spec, {"bindings": [only_gags]})[0]["bindings"] == []
    gold = json.loads(GOLDEN.read_text(encoding="utf-8"))
    outline = {"scenes": [{"sceneId": s["sceneId"], "concept": None, "beats": []} for s in gold["scenes"]]}
    cands = bind_candidates(gold, outline, build_catalog())
    assert all(c["mustCover"] == explain_beats(s) and set(c["mustCover"]) <= set(c["teachingBeats"]) for c, s in zip(cands, gold["scenes"]))
    lc = [{"sceneId": "s", "beat": 2, "claimIds": ["c-01"]}]
    kept = fit_bindings_to_teaching(spec, {"bindings": [b]}, lc)[0]["bindings"]
    assert [(x["fromBeat"], x["toBeat"]) for x in kept] == [(0, 4)]                    # a claimed line may be covered


def test_owner_polish_can_add_a_line_action_from_the_registry():
    from robotics101.authoring.pipeline import AuthoringError, apply_polish
    spec = {"scenes": [{"sceneId": "s", "beats": [{"type": "line", "speaker": "bolt", "text": "Is it shy?"}]}]}
    sp, _, notes = apply_polish(spec, [], {"source": "o", "lineEdits": [{"sceneId": "s", "beat": 0, "action": "wiggle"}]})
    assert sp["scenes"][0]["beats"][0]["action"] == "wiggle" and notes
    with pytest.raises(AuthoringError):
        apply_polish(spec, [], {"source": "o", "lineEdits": [{"sceneId": "s", "beat": 0, "action": "write_board"}]})



def test_binding_edits_replace_one_recorded_binding_and_stale_edits_fail():
    from robotics101.authoring.pipeline import AuthoringError, apply_binding_edits
    k = lambda p: {"sceneId": "s", "fromBeat": 1, "toBeat": 2, "kind": "kit", "kit": {"primitive": p, "params": {}}}
    other = {"sceneId": "s", "fromBeat": 5, "toBeat": 5, "kind": "kit", "kit": {"primitive": "flow", "params": {}}}
    src = {"bindings": [k("compare"), other], "x": 1}
    pol = {"bindingEdits": [{"sceneId": "s", "fromBeat": 1, "toBeat": 2, "binding": k("beam")}]}
    out, notes = apply_binding_edits(src, pol)
    assert [b["kit"]["primitive"] for b in out["bindings"]] == ["beam", "flow"] and out["x"] == 1 and notes
    assert src["bindings"][0]["kit"]["primitive"] == "compare"                           # input untouched
    assert apply_binding_edits(src, None)[0] == src
    for bad in ({"sceneId": "s", "fromBeat": 9, "toBeat": 9, "binding": {**k("beam"), "fromBeat": 9, "toBeat": 9}},
                {"sceneId": "s", "fromBeat": 1, "toBeat": 2, "binding": {**k("beam"), "toBeat": 3}}):
        with pytest.raises(AuthoringError):
            apply_binding_edits(src, {"bindingEdits": [bad]})


def test_compare_kit_contract_lists_the_valid_library_visuals():
    """Regression (ep-002 bind): the binder invented a compare-panel visual 'dark_box' that does not exist."""
    from robotics101.authoring.pipeline import kit_contracts
    from robotics101.cartoon.visuals import all_visuals
    vis = kit_contracts()["compare"]["libraryVisuals"]
    assert vis == sorted(all_visuals()) and vis and "dark_box" not in vis and "libraryVisuals" not in kit_contracts()["beam"]
    assert "libraryVisuals" in (ROOT / "src" / "robotics101" / "authoring" / "prompts" / "bind.md").read_text(encoding="utf-8")



def _concept_timing(beats, dur=12.0):
    out, t = [], 0.3
    for i, b in enumerate(beats):
        d = 1.5 if b["type"] == "line" else 0.8
        out.append({**b, "index": i, "start_s": t, "end_s": t + d})
        t += d + 0.1
    return {"sceneId": "scene-c", "beats": out, "scene_duration_s": max(dur, t + 0.5)}


def test_cartoon_concept_stages_the_present_cast_props_and_nib_flights(tmp_path):
    """A9 staging: only the characters that speak/act are on stage; "box" draws a pile; Nib flies to a perch and back."""
    from robotics101.cartoon import scenes as S
    beats = [{"type": "action", "who": "nib", "do": "fly_to"}, {"type": "action", "who": "nib", "do": "return"},
             {"type": "action", "who": "maya", "do": "cheer"}]
    sc = S.Scene("scene-c", "cartoon_concept", {"props": ["box", "lamp"], "layout": "diagram", "diagram": "beam"},
                 _concept_timing(beats)["beats"], 12.0, tmp_path)
    S.stage_concept(sc)
    assert set(sc.perf) == {"maya", "nib"} and len(sc.back) == 1
    assert sc.facts["concept"] == {"cast": ["maya", "nib"], "props": ["box", "lamp"], "drawnProps": ["box"],
                                   "layout": "diagram", "diagram": "beam"}
    fly, ret = sc.beats[0], sc.beats[1]
    nib = sc.perf["nib"]
    assert nib.position_at(fly["end_s"])[0] == pytest.approx(S.CONCEPT_PERCH[0], abs=0.05)
    assert nib.position_at(ret["end_s"])[0] == pytest.approx(S.CONCEPT_HOME["nib"][0], abs=0.05)
    bare = S.Scene("scene-d", "cartoon_concept", {}, _concept_timing([{"type": "action", "who": "bolt", "do": "hop"}])["beats"],
                   12.0, tmp_path)
    S.stage_concept(bare)
    assert set(bare.perf) == {"bolt"} and bare.back == [] and bare.facts["concept"]["layout"] == "dialogue"


def test_cold_open_without_land_fall_or_title_sting_still_stages(tmp_path):
    """An authored cold open (ep-002) has no Nib land/fall gag and no title sting: it stages without them."""
    from robotics101.cartoon import scenes as S
    beats = [{"type": "action", "who": "bolt", "do": "zoom"}, {"type": "line", "speaker": "maya", "text": "Whoa!"}]
    sc = S.Scene("scene-001", "cartoon_cold_open", {}, _concept_timing(beats)["beats"], 12.0, tmp_path)
    S.stage_cold_open(sc)
    assert set(sc.perf) == {"maya", "bolt", "nib"}


def test_authored_obstacle_rematch_uses_drive_and_skid_beats(tmp_path):
    """A9: ep-002's rematch has Bolt 'drive' / 'skid' ACTION beats (no line actions, no turn/resume); it stages, the
    approach stops at the threshold and the HUD/robot-cam stop line is Bolt's first line after the skid."""
    from robotics101.cartoon import scenes as S
    L = lambda who, t: {"type": "line", "speaker": who, "text": t}
    beats = [L("maya", "Rematch time!"), {"type": "action", "who": "bolt", "do": "drive"}, L("maya", "Far away."),
             L("maya", "Closer and closer."), L("bolt", "Brakes?"), L("maya", "Not yet."), L("maya", "Stop now!"),
             {"type": "action", "who": "bolt", "do": "skid"}, L("bolt", "Stopped right in front!")]
    sc = S.Scene("scene-007", "cartoon_obstacle_rematch", {"thresholdMeters": 0.5}, _concept_timing(beats)["beats"],
                 14.0, tmp_path)
    S.stage_obstacle_rematch(sc, None)
    a = sc.facts["approach"]
    assert a.t0 == pytest.approx(sc.beats[1]["start_s"], abs=0.15) and a.stop_t == pytest.approx(sc.beats[7]["start_s"], abs=0.15)
    assert sc.facts["stopDistance"] <= 0.5 + 1e-3
    bad = S.Scene("scene-007", "cartoon_obstacle_rematch", {}, _concept_timing([L("maya", "Hi")])["beats"], 5.0, tmp_path)
    with pytest.raises(ValueError, match="drive"):
        S.stage_obstacle_rematch(bad, None)


def test_recap_chant_finds_the_chant_run_quiz_line_and_end_card_without_outro(tmp_path):
    from robotics101.cartoon import scenes as S
    L = lambda who, t: {"type": "line", "speaker": who, "text": t}
    beats = [L("maya", "Send a flash, time the trip!"), L("bolt", "What next?"), L("maya", "Sense!"), L("bolt", "Think!"),
             L("maya", "Act!"), L("maya", "Quiz time! What does the sensor time?"), L("bolt", "Got it!")]
    sc = S.Scene("scene-008", "cartoon_recap_chant", {"question": "What does the sensor time?"},
                 _concept_timing(beats)["beats"], 14.0, tmp_path)
    assert [b["text"] for b in S.chant_lines(sc, ["SENSE", "THINK", "ACT"])] == ["Sense!", "Think!", "Act!"]
    S.stage_recap_chant(sc)
    card = sc.facts["stageCards"][-1]
    assert S.recap_card_time(sc) <= card["cardAt"] < sc.duration
    plain = S.Scene("s", "cartoon_recap_chant", {}, _concept_timing([L("maya", "One"), L("bolt", "Two"),
                                                                       L("maya", "Three"), L("bolt", "Four")])["beats"],
                    10.0, tmp_path)
    assert [b["text"] for b in S.chant_lines(plain, ["SENSE", "THINK", "ACT"])] == ["One", "Two", "Three"]



def test_kit_shot_topic_words_come_from_what_the_kit_draws():
    """A9 sync.visual_topic: a kit shot's topic is its title, labels, cue words and params, not only the primitive name."""
    from robotics101.cartoon.sync import keywords_for
    kit = {"primitive": "beam", "title": "Light bounces into our eyes", "cues": {"hitOn": "word:bounces"},
           "params": {"kind": "light", "target": {"kind": "box", "surface": "white"}, "distance": 40}}
    kws = keywords_for({"visual": "kit_beam", "kit": kit})
    assert {"beam", "light", "bounces", "box", "eyes"} <= set(kws) and not {"into", "our", "the"} & set(kws)
    assert keywords_for({"visual": "kit_beam"}) == ("beam",)                     # no kit data: unchanged
    assert keywords_for({"visual": "echo_diagram"})[0] == "sound"                 # library visuals unchanged


def test_beam_and_labeled_parts_keep_moving_while_idle():
    """A9 illustrations.animated: an idle beam (before its pulse cue, after a non-reflecting hit) and a fully revealed
    labeled_parts kit draw an expanding idle wave, so two frames 0.4 s apart differ."""
    from robotics101.cartoon.kit.common import IDLE_WAVE_S, idle_wave
    import numpy as np
    a, b = idle_wave(np.array([0.0, 0.0, 0.0]), 0.1, "#4CC9F0"), idle_wave(np.array([0.0, 0.0, 0.0]), 0.5, "#4CC9F0")
    assert b.width > a.width and IDLE_WAVE_S <= 2.0
    import inspect
    from robotics101.cartoon.kit import beam, labeled_parts
    assert "idle_wave(" in inspect.getsource(beam.beam) and "idle_wave(" in inspect.getsource(labeled_parts.labeled_parts)


def test_rule_board_fact_check_is_episode_aware():
    """A9 facts.rule_board: ep-001 (rule-board scene) checks its board; an authored episode without one checks its own
    stop rule (the rematch threshold) and fails when that disagrees with the spec."""
    import inspect
    from robotics101.cartoon import qa
    src = inspect.getsource(qa)
    assert 'if "cartoon_rule_board" in sp:' in src and "no rule-board scene" in src



def test_beam_shimmer_bands_sweep_the_board_continuously():
    """A9 root cause: the beam board is a whole-board illustration region; the small pulse + emitter ping changed it by
    < 1.0 mean grey, so QA illustrations.animated saw 5 s holds. Travelling bands now cover the beam path at all times
    and move a full band width within every 0.25 s."""
    import inspect

    from robotics101.cartoon.kit import beam as B
    assert "shimmer(" in inspect.getsource(B.beam)
    for shape_h in (lambda x: 0.45, lambda x: max(0.3, 0.8 * x / 10.0)):
        prev = None
        for i in range(16):
            t = i * 0.25
            g = B.shimmer(0.0, 0.0, 10.0, t, "#F4B400", shape_h)
            assert len(g) >= 7                                            # bands span the whole 10-unit path
            area = sum(m.width * m.height for m in g)
            assert area >= 7 * B.SHIMMER_W * 0.6 * 0.8
            xs = sorted(round(m.get_left()[0], 3) for m in g)
            if prev is not None:
                assert xs != prev
            prev = xs
        assert B.SHIMMER_SPEED * 0.25 >= B.SHIMMER_W                       # a band clears its own width every 0.25 s




def test_polish_drop_beats_cuts_lines_and_follows_claims_and_cards(tmp_path):
    """A9 scene-003 trim: dropBeats cuts whole beats; every other polish index and the claim map use the numbering BEFORE
    the cut, afterwards claims/concept cards are renumbered; cutting the last line / a music beat fails loudly."""
    from robotics101.authoring.pipeline import AuthoringError, apply_polish, load_polish
    beats = [{"type": "music", "cue": "c"}, {"type": "line", "speaker": "bolt", "text": "gag"},
             {"type": "line", "speaker": "maya", "text": "lesson"}, {"type": "sfx", "id": "ping"},
             {"type": "line", "speaker": "bolt", "text": "gag2"}, {"type": "line", "speaker": "maya", "text": "lesson2"}]
    spec = {"scenes": [{"sceneId": "s", "beats": beats, "concepts": [{"beforeBeat": 1, "id": "k"}]},
                       {"sceneId": "t", "beats": [{"type": "line", "speaker": "bolt", "text": "x"}]}]}
    lc = [{"sceneId": "s", "beat": 2, "claimIds": ["c-1"]}, {"sceneId": "s", "beat": 5, "claimIds": ["c-2"]},
          {"sceneId": "s", "beat": 4, "claimIds": ["c-9"]}, {"sceneId": "t", "beat": 0, "claimIds": ["c-3"]}]
    pol = {"source": "o", "lineEdits": [{"sceneId": "s", "beat": 5, "text": "lesson2 edited"}],
           "dropBeats": [{"sceneId": "s", "beats": [1, 4], "reason": "gags"}]}
    sp, claims, notes = apply_polish(spec, lc, pol)
    assert [b.get("text") or b.get("id") or b.get("cue") for b in sp["scenes"][0]["beats"]] == \
        ["c", "lesson", "ping", "lesson2 edited"]                                   # edit used the OLD index 5
    assert sp["scenes"][0]["concepts"][0]["beforeBeat"] == 1                          # card now before the first lesson
    assert sorted((c["sceneId"], c["beat"], tuple(c["claimIds"])) for c in claims) == \
        [("s", 1, ("c-1",)), ("s", 3, ("c-2",)), ("t", 0, ("c-3",))]                 # the cut line's claim is gone
    assert sum("CUT line bolt: gag" in n for n in notes) == 2 and len(spec["scenes"][0]["beats"]) == 6   # input untouched
    for bad in ({"sceneId": "s", "beats": [0]}, {"sceneId": "s", "beats": [9]}, {"sceneId": "zz", "beats": [1]},
                {"sceneId": "s", "beats": [1, 2, 4, 5]}, {"sceneId": "s", "beats": []}):
        with pytest.raises(AuthoringError):
            apply_polish(spec, lc, {"source": "o", "dropBeats": [bad]})
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"source": "o", "dropBeats": [{"sceneId": "s", "beats": [1], "reason": "r"}]}))
    assert load_polish(f)["dropBeats"][0]["beats"] == [1]

