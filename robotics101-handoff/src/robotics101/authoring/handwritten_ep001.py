"""A7 hand-written fixture outputs for the episode-1 topic ``robots_sense_think_act`` (PLAN-authoring §9).

These are the model replies the offline run replays — written by hand, not recorded from any model:

* plan / research / extract / outline come from the A3 hand-written material (``tests/golden/authoring/
  robots_sense_think_act/``, ``curriculum/outlines/ep-001.json``) and the curriculum sequence;
* the 8 script replies are the scenes of ``examples/episode-001-cartoon.json`` with their claim mapping — except
  scene-004, whose first draft over-claims the sensor range ("as far as you like") so the critic has a real accuracy
  blocker to catch and the revise round has something to fix (§4.5);
* critique / revise / bind replies are written here (bind adds two kit shots: a sound ``beam`` and a distance
  ``meter``).

``outputs()`` returns ``{(promptId, n): output}`` in call order; ``build(fixture_dir)`` replays them through the
pipeline with ``ScriptedProvider`` wrapped in ``RecordingProvider`` so every reply lands in ``<key>.json`` (the same
format A8 recording writes). Rebuild after any prompt / registry / catalogue change (that changes the keys).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from robotics101.authoring import ROOT

TOPIC = "robots_sense_think_act"
GOLDEN_DIR = ROOT / "tests" / "golden" / "authoring" / TOPIC
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "authoring" / TOPIC
ALLOWLIST = ROOT / "tests" / "golden" / "authoring" / "fixture_sources.yaml"
EP1 = ROOT / "examples" / "episode-001-cartoon.json"
OUTLINE = ROOT / "curriculum" / "outlines" / "ep-001.json"

REQUEST = {"topicId": TOPIC, "topic": "What a robot is: it senses, thinks and acts", "episodeNumber": 1,
           "ageBand": "6-9", "audience": "beginner", "durationTargetSeconds": 300,
           "learningObjectives": ["Explain that a robot senses, thinks and acts", "Name the main parts of a robot",
                                  "Describe how a distance sensor and a stop rule help a robot avoid obstacles"],
           "madeForKids": True, "cast": ["bolt", "maya", "nib"], "budgetUsd": 8.0, "mode": "fixture"}

FLAWED_LINE = "Perfect! Your sensor can find things as far away as you like."      # scene-004 beat 13, draft 1


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def curriculum() -> dict:
    return {"topicId": TOPIC, "title": "Bolt Bumps Into Everything",
            "objectives": list(REQUEST["learningObjectives"]),
            "standards": ["NGSS K-2-ETS1-1", "CSTA 1A-CS-01"], "prerequisites": [], "reuses": [],
            "newVocabulary": ["robot", "sense", "think", "act", "sensor", "actuator", "controller", "servo",
                              "threshold"],
            "concepts": [{"id": "what_is_a_robot", "title": "What is a robot?", "term": "robot", "icon": "robot"},
                         {"id": "robot_parts", "title": "Robot parts", "term": "actuator", "icon": "parts"},
                         {"id": "distance_sensor", "title": "Distance sensor", "term": "sensor", "icon": "sensor"},
                         {"id": "stop_rule", "title": "The stop rule", "term": "threshold", "icon": "rule"}],
            # the contract allows 2-4 concepts: the servo is taught as the actuator example of robot_parts
            "researchQuestions": [
                "What makes a machine a robot (sense, think, act)?",
                "Is a toaster a robot? (common misconception)",
                "What everyday robots can children recognise (vacuum, factory arm, rover)?",
                "What are the main parts of a robot?",
                "How does an ultrasonic distance sensor measure distance with an echo?",
                "What range can a hobby ultrasonic sensor measure (min and max)?",
                "How does a simple stop rule with a distance threshold work?",
                "What is a servo motor and what angles can a hobby servo turn to?"],
            "canonRecap": []}


def research() -> dict:
    src = _load(GOLDEN_DIR / "sources.json")["sources"]
    out = [{"url": s["url"], "title": s["title"], "publisher": s["publisher"],
            "excerpts": [], "outboundLinks": list(s.get("outboundLinks") or []),
            "references": list(s.get("references") or [])} for s in src]
    # a non-allowlisted page the research model "found": the pipeline must drop it (§3.2)
    out.insert(2, {"url": "https://random-blog.example/robots-are-easy", "title": "Robots are easy!",
                   "publisher": "Random blog", "excerpts": ["robots can see forever"]})
    claims = _load(GOLDEN_DIR / "facts.extracted.json")["claims"]
    for c in claims:
        for sup in c["support"]:
            i = int(sup["sourceId"].split("-")[1]) - 1
            ex = out[i if i < 2 else i + 1]["excerpts"]
            if sup["excerpt"] not in ex:
                ex.append(sup["excerpt"])
    return {"sources": out, "answers": [{"question": q, "claimHint": None} for q in curriculum()["researchQuestions"]]}


def extract() -> dict:
    f = _load(GOLDEN_DIR / "facts.extracted.json")
    return {"claims": copy.deepcopy(f["claims"])}


def line_claims() -> list[dict]:
    """The A3 mapping plus scene-005's practice readings (beats 10-15 apply the stop rule, c-16): the bound distance
    meter turns them into illustrated teaching lines, so the writer maps them too."""
    lc = copy.deepcopy(_load(GOLDEN_DIR / "facts.extracted.json")["lineClaims"])
    lc += [{"sceneId": "scene-005", "beat": b, "claimIds": ["c-16"]} for b in range(10, 16)]
    order = [s["sceneId"] for s in _load(EP1)["scenes"]]
    return sorted(lc, key=lambda x: (order.index(x["sceneId"]), x["beat"]))


def scripts() -> list[dict]:
    ep, lc = _load(EP1), line_claims()
    out = []
    for sc in ep["scenes"]:
        sc = copy.deepcopy(sc)
        if sc["sceneId"] == "scene-004":
            assert sc["beats"][13]["text"].startswith("Perfect! Your sensor can measure")
            sc["beats"][13]["text"] = FLAWED_LINE
        out.append({"scene": sc, "lineClaims": [{"beat": x["beat"], "claimIds": x["claimIds"]}
                                                for x in lc if x["sceneId"] == sc["sceneId"]]})
    return out


def _teaching(flag_404_13: bool) -> list[dict]:
    lc = line_claims()
    out = []
    for x in lc:
        bad = flag_404_13 and x["sceneId"] == "scene-004" and x["beat"] == 13
        t = {"sceneId": x["sceneId"], "beat": x["beat"], "trueAsStated": not bad}
        if bad:
            t["note"] = "c-15 says a few meters (2 cm to 4 m); 'as far away as you like' is false"
        out.append(t)
    return out


def _s(score: int, reason: str, evidence: str) -> dict:
    return {"score": score, "reason": reason, "evidence": evidence}


def critique(pass_no: int, sample: int) -> dict:
    if pass_no == 1:
        acc = _s(2 if sample == 0 else 3, "scene-004 overstates the sensor range and then contradicts itself when "
                 "Nib flies out of range", FLAWED_LINE)
        findings = [{"severity": "blocker", "sceneId": "scene-004", "beat": 13,
                     "message": "Not true as stated: an ultrasonic sensor measures only a few meters (c-15). Say the "
                                "sensor reaches up to the scene's range parameter (3 meters), which also sets up the "
                                "out-of-range gag at beat 17."},
                    {"severity": "minor", "sceneId": "scene-005", "beat": 5,
                     "message": "'Like a tiny dance, but with math' is fun; keep it."}]
    else:
        acc = _s(5, "every teaching line matches a verified claim; ranges and the threshold come from parameters",
                 "Your sensor can measure things up to 3 meters away.")
        findings = [{"severity": "minor", "sceneId": "scene-003", "beat": 0,
                     "message": "'Every robot has five main parts' is a simplification (c-06 says most robots); "
                                "acceptable for ages 6-9 because the parts list follows."}]
    hi = sample == 1
    return {"scores": {
        "accuracy": acc,
        "clarity": _s(5 if hi else 4, "one idea per scene, each explained once with a picture",
                      "The sound bounces off things and comes back."),
        "fun": _s(4, "a gag lands every few seconds; Bolt's bat line and the sleepy battery are strong",
                  "So I'm basically a bat. A bat with wheels!"),
        "engagement": _s(5 if hi else 4, "the boxes hook pays off in the rematch; the recap chant invites "
                         "joining in", "Sense, think, act!"),
        "character_voice": _s(4 if hi else 5, "Bolt is eager and wrong first; Maya teaches; Nib only beeps",
                              "Ping! Nib is 1.2 meters away!"),
        "age_fit": _s(5 if hi else 4, "short lines, concrete examples, no scary moments",
                      "Phew. Don't scare me like that, buddy!")},
        "findings": findings, "teachingLines": _teaching(pass_no == 1)}


def revise() -> dict:
    sc = next(copy.deepcopy(s) for s in _load(EP1)["scenes"] if s["sceneId"] == "scene-004")
    return {"scenes": [sc], "changed": ["scene-004 beat 13: range now 'up to 3 meters' (c-15, parameter "
                                        "rangeMeters) instead of 'as far away as you like'"]}


def bind() -> dict:
    lc = _load(GOLDEN_DIR / "facts.extracted.json")["lineClaims"]
    ep = {s["sceneId"]: s for s in _load(EP1)["scenes"]}
    beam = {"primitive": "beam", "title": "Sound out, echo back",
            "params": {"kind": "sound", "shape": "fan", "distance": "$obstacleDistanceMeters", "range": "$rangeMeters",
                       "target": {"kind": "box", "surface": "soft"}},
            "cues": {"pulseOn": "sfx:ping", "hitOn": "word:bounces"}}
    meter = {"primitive": "meter", "title": "Distance readout",
             "params": {"style": "readout", "min": 0, "max": 2, "unit": "m", "values": "$readings",
                        "threshold": "$thresholdMeters"},
             "cues": {"valueOn": ["word:keep", "word:still", "word:getting", "word:half"], "thresholdOn": "word:less"}}
    out = [{"sceneId": "scene-004", "fromBeat": 2, "toBeat": 4, "concept": "distance_sensor",
            "intent": "the sound goes out, bounces off the box and comes back", "kind": "kit", "kit": beam,
            "justification": "kit beam (sound fan) shows the ping travelling out and the echo returning, pulsing on the "
                             "ping sound and hitting on 'bounces'; starts after Bolt's ping gag (beat 1) so the "
                             "illustration does not hide it"},
           {"sceneId": "scene-005", "fromBeat": 10, "toBeat": 15, "concept": "stop_rule",
            "intent": "the distance readout drops past the threshold and Bolt stops", "kind": "kit", "kit": meter,
            "justification": "kit meter (readout) steps through the scene's readings against the 0.5 m threshold, "
                             "each value appearing as Bolt says it"}]
    for x in lc:
        if (x["sceneId"], x["beat"]) == ("scene-004", 4):
            continue
        out.append({"sceneId": x["sceneId"], "fromBeat": x["beat"], "toBeat": x["beat"], "kind": "template",
                    "template": ep[x["sceneId"]]["template"], "concept": None,
                    "justification": "the scene template's default teaching shot covers this line"})
    out.sort(key=lambda b: (b["sceneId"], b["fromBeat"]))
    for b in out:
        if b.get("concept") is None:
            b.pop("concept")
    return {"bindings": out, "gaps": []}


def outputs() -> dict:
    o = {("plan", 0): curriculum(), ("research", 0): research(), ("extract", 0): extract(),
         ("outline", 0): _load(OUTLINE)}
    for i, s in enumerate(scripts()):
        o[("script", i)] = s
    o[("critique", 0)], o[("critique", 1)] = critique(1, 0), critique(1, 1)
    o[("revise", 0)] = revise()
    o[("critique", 2)], o[("critique", 3)] = critique(2, 0), critique(2, 1)
    o[("bind", 0)] = bind()
    return o


def pages_index(fixture_dir: Path = FIXTURE_DIR) -> dict:
    """url → stored page text, relative to ``fixture_dir`` (the A3 synthetic pages; no network)."""
    import os
    src = _load(GOLDEN_DIR / "sources.json")["sources"]
    return {s["url"]: Path(os.path.relpath(GOLDEN_DIR / s["textFile"], Path(fixture_dir).resolve())).as_posix()
            for s in src}


def build(fixture_dir: Path = FIXTURE_DIR, out_root: Path | None = None) -> Path:
    """(Re)write the hand-written fixtures: request.json, pages.json and one ``<key>.json`` per call."""
    import shutil
    import tempfile

    import yaml

    from robotics101.authoring.llm import RecordingProvider, ScriptedProvider
    from robotics101.authoring.pipeline import run
    fixture_dir = Path(fixture_dir)
    fixture_dir.mkdir(parents=True, exist_ok=True)
    for old in fixture_dir.glob("*.json"):
        if len(old.stem) == 64:                 # only our own keyed fixtures
            old.unlink()
    (fixture_dir / "request.json").write_text(json.dumps(REQUEST, indent=2) + "\n", encoding="utf-8")
    (fixture_dir / "pages.json").write_text(json.dumps(pages_index(fixture_dir), indent=2, sort_keys=True) + "\n",
                                            encoding="utf-8")
    tmp = Path(out_root or tempfile.mkdtemp(prefix="a7-build-"))
    try:
        prov = RecordingProvider(ScriptedProvider(outputs()), fixture_dir)
        run(REQUEST, out_root=tmp, fixture_dir=fixture_dir, provider=prov,
            allowlist=yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")))
    finally:
        if out_root is None:
            shutil.rmtree(tmp, ignore_errors=True)
    return fixture_dir


__all__ = ["ALLOWLIST", "FIXTURE_DIR", "FLAWED_LINE", "GOLDEN_DIR", "REQUEST", "TOPIC", "build", "outputs",
           "pages_index"]
