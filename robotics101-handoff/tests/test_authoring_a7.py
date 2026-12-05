"""A7 (PLAN-authoring §9, §10): end-to-end fixture run for the episode-1 topic, golden spec + report, malformed-output
tests. Fixture mode only: no network, no paid calls, every call replayed at $0."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml

from robotics101.authoring import handwritten_ep001 as H
from robotics101.authoring.llm import (FixtureProvider, LiveDisabled, MissingFixture, ProviderOutputError,
                                       ScriptedProvider)
from robotics101.authoring.pipeline import AuthoringError, run
from robotics101.authoring.review import approval_path, check_review
from robotics101.authoring.trace import BudgetExceeded

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = H.GOLDEN_DIR
ARTS = ("request.json", "curriculum.json", "sources.json", "facts.extracted.json", "facts.json", "verify.json",
        "outline.json", "line_claims.json", "visual_bindings.json", "visual_gaps.json", "authoring_report.json",
        "episode.source.json", "screenplay.md", "run.json", "trace.jsonl", "critique/pass-1.json",
        "critique/pass-2.json", "revisions/round-1.json", "review/R1.json", "review/R2.json")


@pytest.fixture(scope="module")
def allow():
    return yaml.safe_load(H.ALLOWLIST.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def golden_run(tmp_path_factory, allow):
    out = tmp_path_factory.mktemp("a7-run")
    return run(H.REQUEST, out_root=out, fixture_dir=H.FIXTURE_DIR, allowlist=allow)


# ---------------------------------------------------------------- the golden run

def test_fixture_run_produces_every_artifact(golden_run):
    for name in ARTS:
        assert (golden_run.run_dir / name).is_file(), name
    assert golden_run.episode_id == "ep-001" and golden_run.report["status"] == "pass"
    assert golden_run.rounds == 1                                  # the critic's accuracy blocker → one revise round


def test_spec_and_report_match_golden_byte_for_byte(golden_run):
    for name in ("episode.source.json", "authoring_report.json"):
        assert (golden_run.run_dir / name).read_bytes() == (GOLDEN / name).read_bytes(), \
            f"{name} drifted from tests/golden/authoring/{H.TOPIC}/ (rerun and review before updating the golden)"
    assert (golden_run.run_dir / "sources.json").read_bytes() == (GOLDEN / "sources.json").read_bytes()


def test_rerun_is_byte_identical(golden_run, tmp_path, allow):
    again = run(H.REQUEST, out_root=tmp_path, fixture_dir=H.FIXTURE_DIR, allowlist=allow)
    assert again.run_id == golden_run.run_id
    for name in ARTS:
        assert (again.run_dir / name).read_bytes() == (golden_run.run_dir / name).read_bytes(), name


def test_trace_is_all_fixture_and_free(golden_run):
    recs = [json.loads(x) for x in (golden_run.run_dir / "trace.jsonl").read_text().splitlines()]
    assert len(recs) == golden_run.calls == 18
    assert {r["provider"] for r in recs} == {"fixture"} and sum(r["usd"] for r in recs) == 0.0
    assert [r["stage"] for r in recs] == (["plan", "research", "extract", "outline"] + ["script"] * 8 +
                                          ["critique"] * 2 + ["revise"] + ["critique"] * 2 + ["bind"])
    assert {r["model"] for r in recs if r["stage"] == "critique"} == {"claude-opus-5-5", "claude-sonnet-5-5"}
    assert all((H.FIXTURE_DIR / f"{r['fixtureKey']}.json").is_file() for r in recs)


def test_research_verify_and_revise_did_their_jobs(golden_run):
    d = golden_run.run_dir
    summary = json.loads((d / "run.json").read_text())
    assert summary["droppedSources"] == ["https://random-blog.example/robots-are-easy"]     # not allowlisted
    facts = json.loads((d / "facts.json").read_text())
    assert {c["status"] for c in facts["claims"]} == {"verified"} and len(facts["claims"]) == 19
    p1 = json.loads((d / "critique/pass-1.json").read_text())
    p2 = json.loads((d / "critique/pass-2.json").read_text())
    assert p1["scores"]["accuracy"]["score"] == 2 and any(f["severity"] == "blocker" for f in p1["findings"])
    assert p2["scores"]["accuracy"]["score"] == 5 and p2["changed"]
    spec = json.loads((d / "episode.source.json").read_text())
    s4 = next(s for s in spec["scenes"] if s["sceneId"] == "scene-004")
    assert s4["beats"][13]["text"] == "Perfect! Your sensor can measure things up to 3 meters away."
    assert H.FLAWED_LINE not in (d / "episode.source.json").read_text()


def test_binding_includes_kit_shots(golden_run):
    spec = json.loads((golden_run.run_dir / "episode.source.json").read_text())
    kits = {(s["sceneId"], sh["kit"]["primitive"]) for s in spec["scenes"] for sh in s.get("shots") or []
            if sh.get("kit")}
    assert kits == {("scene-004", "beam"), ("scene-005", "meter")}
    b = json.loads((golden_run.run_dir / "visual_bindings.json").read_text())["bindings"]
    assert {x["kind"] for x in b} == {"kit", "template"}
    assert json.loads((golden_run.run_dir / "visual_gaps.json").read_text()) == {"gaps": []}


def test_review_packets_written_never_approved(golden_run):
    d = golden_run.run_dir
    for point in ("R1", "R2"):
        assert not approval_path(d, point).exists()
        assert check_review(d, point)["status"] == "missing"
    r2 = json.loads((d / "review/R2.json").read_text())
    assert set(r2["artifacts"]) == {"episode.source.json", "visual_bindings.json", "visual_gaps.json",
                                    "authoring_report.json"} and r2["previous"]["point"] == "R1"
    assert not list((ROOT / "approvals").glob("**/R*.approval.json"))


def test_golden_passes_strict_validation_gates_and_expand_idempotence():
    from robotics101.authoring.gates import run_gates
    from robotics101.cartoon.episode import expand_episode
    from robotics101.characters import load_registry
    from robotics101.validation import validate_episode
    spec = json.loads((GOLDEN / "episode.source.json").read_text())
    v = validate_episode(copy.deepcopy(spec))
    assert v.ok and not v.warnings
    reg = load_registry()
    once = expand_episode(copy.deepcopy(spec), reg)
    assert expand_episode(copy.deepcopy(once), reg) == once
    run_dir_facts = json.loads((GOLDEN / "facts.extracted.json").read_text())
    assert run_dir_facts["claims"]                                             # A3 inputs still present
    rep = json.loads((GOLDEN / "authoring_report.json").read_text())
    assert rep["status"] == "pass" and all(g["ok"] for g in rep["gates"] if g["blocking"])
    assert run_gates(spec)["gates"][0]["ok"]                                   # schema gate on the golden itself


def test_fixtures_are_current(tmp_path):
    """The committed fixtures are exactly what the hand-written outputs record to (prompt/registry/catalogue drift
    changes the keys → rebuild with ``handwritten_ep001.build()`` and review)."""
    built = H.build(tmp_path / "fx", out_root=tmp_path / "out")
    names = sorted(p.name for p in built.glob("*.json"))
    assert names == sorted(p.name for p in H.FIXTURE_DIR.glob("*.json"))
    for n in names:
        if n == "pages.json":                   # relative paths differ by location; compare the resolved targets
            a, b = (json.loads((x / n).read_text()) for x in (built, H.FIXTURE_DIR))
            assert {u: (built / r).resolve() for u, r in a.items()} == {u: (H.FIXTURE_DIR / r).resolve()
                                                                         for u, r in b.items()}
            continue
        assert (built / n).read_bytes() == (H.FIXTURE_DIR / n).read_bytes(), n


def test_cli_run(tmp_path, capsys):
    from robotics101.cli import main
    rc = main(["authoring", "run", str(H.FIXTURE_DIR / "request.json"), "--fixtures", str(H.FIXTURE_DIR),
               "--allowlist", str(H.ALLOWLIST), "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0 and "18 calls, $0.0000" in out and "never auto-approved" in out
    assert len(list(tmp_path.glob("ep-001/*/episode.source.json"))) == 1


def test_live_and_record_modes_refuse_without_opt_in(tmp_path, monkeypatch, allow):
    monkeypatch.delenv("ROBOTICS101_AUTHORING_LIVE", raising=False)
    for mode in ("live", "record"):
        with pytest.raises(LiveDisabled):
            run(H.REQUEST, out_root=tmp_path, fixture_dir=H.FIXTURE_DIR, mode=mode, allowlist=allow)
    assert not list(tmp_path.glob("**/episode.source.json"))


def test_missing_fixture_names_the_key(tmp_path, allow):
    with pytest.raises(MissingFixture, match="key [0-9a-f]{64}"):
        run({**H.REQUEST, "durationTargetSeconds": 240}, out_root=tmp_path, fixture_dir=H.FIXTURE_DIR,
            allowlist=allow)
    assert not list(tmp_path.glob("**/episode.source.json"))


# ---------------------------------------------------------------- malformed outputs → right error, no partial spec

def clean_outputs() -> dict:
    """The hand-written run without the revise round (scene-004 already correct), so one bad output is the only
    problem and ``revise_rounds=0`` reports it."""
    o = H.outputs()
    o[("script", 3)]["scene"] = H.revise()["scenes"][0]
    o[("critique", 0)], o[("critique", 1)] = H.critique(2, 0), H.critique(2, 1)
    for k in (("revise", 0), ("critique", 2), ("critique", 3)):
        o.pop(k)
    return o


def _scene(o, sid):
    return o[("script", int(sid.split("-")[1]) - 1)]["scene"]


def _bind(o):
    return o[("bind", 0)]["bindings"]


def _kit(o, prim):
    return next(b["kit"] for b in _bind(o) if b["kind"] == "kit" and b["kit"]["primitive"] == prim)


def m_truncated(o):
    o[("script", 2)] = '{"scene": {"sceneId": "scene-003", "template": "cartoon_robot_checkup", "beats": ['


def m_template(o):
    _scene(o, "scene-003")["template"] = "cartoon_does_not_exist"


def m_sfx(o):
    _scene(o, "scene-002")["beats"].append({"type": "sfx", "id": "kaboom_xl"})


def m_visual(o):
    _bind(o).append({"sceneId": "scene-003", "fromBeat": 1, "toBeat": 1, "kind": "visual", "visual": "warp_drive",
                     "justification": "x"})


def m_kit_primitive(o):
    _kit(o, "beam")["primitive"] = "hologram"


def m_kit_params(o):
    _kit(o, "meter")["params"]["max"] = "lots"


def m_kit_param_ref(o):
    _kit(o, "beam")["params"]["distance"] = "$wallDistance"


def m_nib_speaks(o):
    _scene(o, "scene-006")["beats"].append({"type": "line", "speaker": "nib", "text": "Hello, I can talk now!"})


def m_number(o):
    _scene(o, "scene-004")["beats"][12]["text"] = "Ping! Nib is 2.7 meters away!"


def m_fabricated(o):
    c15 = next(c for c in o[("extract", 0)]["claims"] if c["claimId"] == "c-15")
    c15["support"][1]["excerpt"] = "Hobby ultrasonic modules measure distances from 2 cm to 40 m"


def m_unverified(o):
    c14 = next(c for c in o[("extract", 0)]["claims"] if c["claimId"] == "c-14")
    for sup in c14["support"]:
        sup["excerpt"] = "bats are tiny robots with sonar"


def m_syndicated(o):
    o[("research", 0)]["sources"].append({"url": "https://copycat.fixture.test/ultrasonic-copy", "title": "Copy",
                                          "publisher": "Copycat", "excerpts": ["Measuring range: about 2 cm to 4 m"]})
    c15 = next(c for c in o[("extract", 0)]["claims"] if c["claimId"] == "c-15")
    c15["support"] = [c15["support"][0], {"sourceId": "s-08", "excerpt": "Measuring range: about 2 cm to 4 m"}]


def m_caption(o):
    _scene(o, "scene-005")["beats"][5]["text"] = (
        "Sense, think, act. Like a tiny dance, but with math, and with wheels, and with beeps, and with a lot of "
        "very loud and happy noises!")


def m_hook_callback(o):
    for sid in ("scene-007", "scene-008"):
        for b in _scene(o, sid)["beats"]:
            if b.get("text"):
                b["text"] = (b["text"].replace("boxes", "things").replace("Boxes", "Things").replace("bonk", "bump")
                             .replace("box", "thing"))


def m_chant(o):
    for i in range(8):
        for b in o[("script", i)]["scene"]["beats"]:
            if b.get("text"):
                b["text"] = b["text"].replace("Sense, think, act", "We sense and think and act")
    for i, t in ((1, "Yay!"), (2, "Woo!"), (3, "Hooray!")):
        _scene(o, "scene-008")["beats"][i]["text"] = t


def m_no_visual(o):
    filler = ["Let me tell you a little more about that before we go on.",
              "Okay, I am listening very carefully to every word you say.",
              "Good, because there is a lot to think about with these parts.",
              "I like thinking. Thinking is one of my favourite things to do.",
              "Me too. Thinking is how we figure out what to do next today."]
    _scene(o, "scene-006")["beats"][11:11] = [{"type": "line", "speaker": "bolt" if i % 2 else "maya", "text": t}
                                              for i, t in enumerate(filler)]


def m_low_fun(o):
    o[("critique", 1)]["scores"]["fun"] = {"score": 2, "reason": "the jokes are explained, not played",
                                           "evidence": "Like a tiny dance, but with math!"}


MALFORMED = {
    "truncated_json": (m_truncated, ProviderOutputError, "not valid JSON"),
    "unknown_template": (m_template, AuthoringError, "format.schema"),
    "unknown_sfx": (m_sfx, AuthoringError, "format.schema"),
    "unknown_visual": (m_visual, AuthoringError, "unknown visual 'warp_drive'"),
    "unknown_kit_primitive": (m_kit_primitive, (AuthoringError, ProviderOutputError), "hologram"),
    "bad_kit_params": (m_kit_params, AuthoringError, "kit meter: params"),
    "unresolved_param": (m_kit_param_ref, AuthoringError, r"\$wallDistance does not resolve"),
    "nib_speaking": (m_nib_speaks, AuthoringError, "format.schema"),
    "number_not_in_parameters": (m_number, AuthoringError, "'2.7 meters'.*no scene parameter has that value"),
    "fabricated_citation": (m_fabricated, AuthoringError, r"facts.claims.*c-15.*only one independent source"),
    "syndicated_second_source": (m_syndicated, AuthoringError, r"facts.claims.*c-15.*only one independent source"),
    "unverified_claim_in_dialogue": (m_unverified, AuthoringError, r"facts.claims.*unverified.*c-14"),
    "caption_overflow": (m_caption, AuthoringError, r"captions:.*chars \(> 110\)"),
    "missing_hook_callback": (m_hook_callback, AuthoringError, "engagement.hook_callback"),
    "missing_chant": (m_chant, AuthoringError, "engagement.chant"),
    "no_visual_change_12s": (m_no_visual, AuthoringError, "engagement.visual_change"),
    "low_fun_score": (m_low_fun, AuthoringError, r"critique: rubric not met.*critic fun 2"),
}


@pytest.fixture(scope="module")
def fixture_web(tmp_path_factory):
    """Fixture page store with absolute paths + a syndicated copy of s-03 on an allowlisted copycat domain."""
    d = tmp_path_factory.mktemp("a7-web")
    idx = {u: str((H.FIXTURE_DIR / rel).resolve()) for u, rel in H.pages_index().items()}
    s03 = (GOLDEN / "pages" / "s-03.txt").read_text(encoding="utf-8")
    (d / "copy.txt").write_text("[copy] " + s03, encoding="utf-8")
    idx["https://copycat.fixture.test/ultrasonic-copy"] = str(d / "copy.txt")
    (d / "pages.json").write_text(json.dumps(idx), encoding="utf-8")
    return d


def test_clean_variant_passes_without_revise(tmp_path, allow, fixture_web):
    res = run(H.REQUEST, out_root=tmp_path, fixture_dir=fixture_web, provider=ScriptedProvider(clean_outputs()),
              allowlist=allow, revise_rounds=0)
    assert res.report["status"] == "pass" and res.rounds == 0


@pytest.mark.parametrize("case", sorted(MALFORMED))
def test_malformed_output_fails_with_the_right_error(case, tmp_path, allow, fixture_web):
    mut, exc, pattern = MALFORMED[case]
    o = clean_outputs()
    mut(o)
    with pytest.raises(exc, match=pattern):
        run(H.REQUEST, out_root=tmp_path, fixture_dir=fixture_web, provider=ScriptedProvider(o), allowlist=allow,
            revise_rounds=0)
    assert not list(tmp_path.glob("**/episode.source.json")), "a failed run must not leave a spec"


def test_fabricated_citation_is_recorded_by_verify(tmp_path, allow, fixture_web):
    o = clean_outputs()
    m_fabricated(o)
    with pytest.raises(AuthoringError):
        run(H.REQUEST, out_root=tmp_path, fixture_dir=fixture_web, provider=ScriptedProvider(o), allowlist=allow,
            revise_rounds=0)
    v = json.loads(next(tmp_path.glob("**/verify.json")).read_text())
    assert any("c-15" in p and "fabricated" in p for p in v["problems"]) and v["status"]["c-15"] == "single_source"


def test_over_budget_stops_before_any_call(tmp_path, allow):
    prov = ScriptedProvider(clean_outputs())
    with pytest.raises(BudgetExceeded, match="stopped before the call"):
        run({**H.REQUEST, "budgetUsd": 0.01}, out_root=tmp_path, fixture_dir=H.FIXTURE_DIR, provider=prov,
            allowlist=allow)
    assert prov.calls == {} and not list(tmp_path.glob("**/episode.source.json"))


def test_fixture_provider_is_free(tmp_path):
    p = FixtureProvider(H.FIXTURE_DIR)
    assert p.free and p.name == "fixture"
