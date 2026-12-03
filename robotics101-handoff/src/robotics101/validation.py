"""EpisodeSpec validation: JSON Schema contract + semantic checks.

Severity policy
---------------
ERROR   -> spec cannot be rendered safely/deterministically; `validate` exits 1.
           Schema violations, duplicate sceneIds, non-contiguous sequences,
           unknown (engine, template), invalid template parameters.
WARNING -> editorial/pacing concern; spec is still renderable, exit 0
           (unless --strict). Applies to durations:
           * episode durationTargetSeconds outside the product window
             the episode length window (default 270..420 s, configurable, ADR-034). The schema allows 120..900.
           * sum of scene durationTargetSeconds deviates > 10% from the
             episode target. Real timing is derived from narration audio
             later (M01.2), so scene targets are planning hints only.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from robotics101.templates.registry import get_template

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "contracts" / "episode.schema.json"
SCHEMA_PATHS = {"1.0": DEFAULT_SCHEMA_PATH, "1.1": PROJECT_ROOT / "contracts" / "episode.v1.1.schema.json",
                "1.2": PROJECT_ROOT / "contracts" / "episode.v1.2.schema.json",
                "1.3": PROJECT_ROOT / "contracts" / "episode.v1.3.schema.json"}
DIALOGUE_WPS = 2.6            # planning estimate: words per second of cartoon dialogue
MIN_DIALOGUE_COVERAGE = 0.6   # warn when estimated dialogue covers less of a scene's target

# ADR-034: the finished-episode length window is a pipeline default, configurable per episode (spec
# ``final.durationRangeSeconds: [min, max]``) or per run (env ROBOTICS101_DURATION_RANGE="min,max"). The owner allows
# longer episodes (ep1 is 6:38): default 270..420 s. Used by validation, dialogue QA and final QA.
DEFAULT_EPISODE_DURATION_RANGE_S = (270.0, 420.0)
DURATION_RANGE_ENV = "ROBOTICS101_DURATION_RANGE"


def episode_duration_range(spec: dict | None = None) -> tuple[float, float]:
    """(min, max) seconds for a finished episode: spec ``final.durationRangeSeconds``, else the env override, else
    DEFAULT_EPISODE_DURATION_RANGE_S."""
    import os
    rng = ((spec or {}).get("final") or {}).get("durationRangeSeconds")
    if not rng and os.environ.get(DURATION_RANGE_ENV):
        rng = [x.strip() for x in os.environ[DURATION_RANGE_ENV].split(",")]
    if rng:
        lo, hi = float(rng[0]), float(rng[1])
        if not 0 < lo < hi:
            raise ValueError(f"episode duration range must be 0 < min < max, got {rng}")
        return lo, hi
    return DEFAULT_EPISODE_DURATION_RANGE_S


def episode_duration_range_for(out_dir) -> tuple[float, float]:
    """The duration range for a bundle (reads ``<out_dir>/episode.json`` when present)."""
    import json as _json
    p = Path(out_dir) / "episode.json"
    try:
        spec = _json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    except (OSError, ValueError):
        spec = None
    return episode_duration_range(spec)


EPISODE_DURATION_WINDOW_S = DEFAULT_EPISODE_DURATION_RANGE_S     # back-compat name
SCENE_SUM_TOLERANCE = 0.10


@dataclass(frozen=True)
class Issue:
    severity: str  # "error" | "warning"
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.severity.upper():7} {self.path}: {self.message}"


@dataclass
class ValidationReport:
    issues: list[Issue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, path: str, message: str) -> None:
        self.issues.append(Issue("error", path, message))

    def warn(self, path: str, message: str) -> None:
        self.issues.append(Issue("warning", path, message))


def schema_path() -> Path:
    return Path(os.environ.get("ROBOTICS101_SCHEMA", DEFAULT_SCHEMA_PATH))


def load_schema(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or schema_path()).read_text(encoding="utf-8"))


def _json_path(parts) -> str:
    out = "$"
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else f".{p}"
    return out


def validate_episode(spec: Any, schema: dict[str, Any] | None = None) -> ValidationReport:
    """Validate a parsed EpisodeSpec. Semantic checks run only if the schema passes."""
    report = ValidationReport()
    if schema is None:
        version = spec.get("schemaVersion") if isinstance(spec, dict) else None
        schema = load_schema(SCHEMA_PATHS.get(version, DEFAULT_SCHEMA_PATH))
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    for err in sorted(validator.iter_errors(spec), key=lambda e: list(e.absolute_path)):
        report.error(_json_path(err.absolute_path), f"schema: {err.message}")
    if not report.ok:
        return report

    scenes = spec["scenes"]
    _check_scene_ids(scenes, report)
    _check_sequences(scenes, report)
    _check_durations(spec, report)
    _check_templates(scenes, report)
    if spec.get("schemaVersion") in ("1.1", "1.2", "1.3"):
        _check_cartoon(spec, report)
    if spec.get("schemaVersion") in ("1.2", "1.3"):
        _check_sections(spec, report)
    return report


def _check_sections(spec: dict, report: ValidationReport) -> None:
    """v1.2 (M05.5): section ids are contiguous, one background per section, known theme/palette, and two adjacent
    sections never name the same theme (a section change must change the background)."""
    from robotics101.cartoon import BACKGROUND_THEMES
    from robotics101.cartoon.episode import _authored, sections
    scenes = spec["scenes"]
    groups = sections(scenes)
    seen: set[str] = set()
    prev = None
    for gi, grp in enumerate(groups):
        sid = grp[0].get("section") or grp[0]["sceneId"]
        if sid in seen:
            report.error(f"scenes[{scenes.index(grp[0])}].section",
                         f"section {sid!r} is split by another section (a section's scenes must be consecutive)")
        seen.add(sid)
        named = {(t, p) for t, p in map(_authored, grp) if t}
        if len({t for t, _ in named}) > 1:
            report.error(f"scenes[{scenes.index(grp[0])}].background",
                         f"section {sid!r} names more than one background {sorted(t for t, _ in named)}")
        for t, pal in named:
            if t not in BACKGROUND_THEMES:
                report.error(f"scenes[{scenes.index(grp[0])}].background.theme", f"unknown theme {t!r}")
            elif pal and pal not in BACKGROUND_THEMES[t]:
                report.error(f"scenes[{scenes.index(grp[0])}].background.palette",
                             f"unknown palette {pal!r} for {t} (choose from {list(BACKGROUND_THEMES[t])})")
        theme = next(iter(sorted(t for t, _ in named)), None)
        if theme and theme == prev:
            report.error(f"scenes[{scenes.index(grp[0])}].background",
                         f"section {sid!r} uses the same background theme {theme!r} as the section before it")
        prev = theme


def _expanded_beats(spec: dict, scene: dict, reg, cache: dict) -> list[dict]:
    """Beats of ``scene`` after ``expand_episode`` (shot ranges and kit cues index this list). An already expanded
    scene (has ``transitionIn``) is used as is; if expansion fails, the authored beats are the fallback."""
    if "transitionIn" in scene:
        return scene["beats"]
    if "scenes" not in cache:
        try:
            from robotics101.cartoon.episode import expand_episode
            cache["scenes"] = {s["sceneId"]: s["beats"]
                               for s in expand_episode(json.loads(json.dumps(spec)), reg)["scenes"]}
        except Exception:
            cache["scenes"] = {}
    return cache["scenes"].get(scene["sceneId"], scene["beats"])


def _expanded_range(scene: dict, sh: dict) -> tuple[int, int]:
    """An authored shot's beat range after ``expand_episode`` (A7 fix): expansion inserts concept stings and shifts
    the authored shots past them (``insert_concept_stings``), so kit cues must be checked on the shifted range. An
    already expanded scene (``transitionIn``) is returned unchanged."""
    if "transitionIn" in scene:
        return sh["fromBeat"], sh["toBeat"]
    from robotics101.cartoon.episode import insert_concept_stings
    probe = {"beats": json.loads(json.dumps(scene["beats"])), "concepts": scene.get("concepts") or [],
             "shots": [{"fromBeat": sh["fromBeat"], "toBeat": sh["toBeat"]}]}
    insert_concept_stings(probe)
    return probe["shots"][0]["fromBeat"], probe["shots"][0]["toBeat"]


def _check_cartoon(spec: dict, report: ValidationReport) -> None:
    """v1.1: cast/registry, beats (speakers, emotions, actions, sfx, music), teaching facts, kid-safe wording."""
    from robotics101.cartoon import MUSIC_CUES, SETS, SFX_IDS
    from robotics101.cartoon.lint import fact_problems, kidsafe_problems
    from robotics101.characters import RegistryError, load_registry

    try:
        reg = load_registry()
    except (OSError, ValueError, RegistryError) as e:
        report.error("$.characters", f"character registry unavailable: {e}")
        return
    exp_cache: dict = {}
    cast = spec["characters"]
    for i, cid in enumerate(cast):
        if reg.get(cid) is None:
            report.error(f"$.characters[{i}]", f"unknown character '{cid}' (not in characters/registry.json)")
    if spec["set"] not in SETS:
        report.error("$.set", f"unknown set '{spec['set']}' (known: {sorted(SETS)})")
    theme = (spec.get("music") or {}).get("theme")
    if theme and theme not in MUSIC_CUES:
        report.error("$.music.theme", f"unknown music cue '{theme}'")
    in_cast = {c for c in cast if reg.get(c)}

    concept_ids: set[str] = set()
    for i, scene in enumerate(spec["scenes"]):
        words = 0
        lines = 0
        for j, b in enumerate(scene["beats"]):
            path = f"$.scenes[{i}].beats[{j}]"
            t = b["type"]
            if t == "line":
                lines += 1
                words += len(b["text"].split())
                ch = reg.get(b["speaker"])
                if b["speaker"] not in in_cast:
                    report.error(path + ".speaker", f"speaker '{b['speaker']}' is not in the episode cast {cast}")
                    continue
                if not ch.speaks:
                    report.error(path + ".speaker", f"'{b['speaker']}' does not speak (use sfx beats, e.g. nib_beep)")
                if b.get("emotion") and b["emotion"] not in ch.expressions:
                    report.error(path + ".emotion", f"'{b['emotion']}' is not an expression of {b['speaker']} {list(ch.expressions)}")
                if b.get("action") and not ch.allows_action(b["action"]):
                    report.error(path + ".action", f"'{b['action']}' is not an action of {b['speaker']}")
                if b.get("target") and b["target"] not in in_cast:
                    report.error(path + ".target", f"target '{b['target']}' is not in the cast")
            elif t == "action":
                ch = reg.get(b["who"])
                if b["who"] not in in_cast:
                    report.error(path + ".who", f"'{b['who']}' is not in the episode cast {cast}")
                    continue
                if not ch.allows_action(b["do"]):
                    report.error(path + ".do", f"'{b['do']}' is not an action of {b['who']} {list(ch.actions)}")
                if b.get("emotion") and b["emotion"] not in ch.expressions:
                    report.error(path + ".emotion", f"'{b['emotion']}' is not an expression of {b['who']}")
            elif t == "sfx":
                if b["id"] not in SFX_IDS:
                    report.error(path + ".id", f"unknown sfx '{b['id']}'")
                if b.get("who") and b["who"] not in in_cast:
                    report.error(path + ".who", f"'{b['who']}' is not in the cast")
            elif t == "music" and b["cue"] not in MUSIC_CUES:
                report.error(path + ".cue", f"unknown music cue '{b['cue']}'")
        if lines == 0:
            report.error(f"$.scenes[{i}].beats", "a cartoon scene needs at least one dialogue line")
        for k, c in enumerate(scene.get("concepts") or []):              # M03.2 concept markers
            if c.get("beforeBeat", 0) > len(scene["beats"]):
                report.error(f"$.scenes[{i}].concepts[{k}].beforeBeat", f"beyond the scene's {len(scene['beats'])} beats")
            if c["id"] in concept_ids:
                report.error(f"$.scenes[{i}].concepts[{k}].id", f"concept '{c['id']}' is introduced twice")
            concept_ids.add(c["id"])
        from robotics101.cartoon.acting import POSE_NAMES                  # M05.3 script cues
        for j, b in enumerate(scene["beats"]):
            for key in ("pose", "react"):
                if b.get("type") == "line" and b.get(key) and b[key] not in POSE_NAMES:
                    report.error(f"$.scenes[{i}].beats[{j}].{key}",
                                 f"unknown pose '{b[key]}' (choose from {', '.join(POSE_NAMES)})")
        for k, sh in enumerate(scene.get("shots") or []):                 # M05.1 layout shots
            where = f"$.scenes[{i}].shots[{k}]"
            if not 0 <= sh["fromBeat"] <= sh["toBeat"] < len(scene["beats"]):
                report.error(where, f"beat range {sh['fromBeat']}..{sh['toBeat']} outside the scene's "
                                    f"{len(scene['beats'])} beats")
            if sh["layout"] == "solo" and not sh.get("character"):
                report.error(where, "a solo shot needs its one `character`")
            vis = sh.get("visual")
            if (vis == "visual_gap") != bool(sh.get("gap")):                # A4 explicit placeholder
                report.error(where, "a `visual_gap` placeholder shot needs its `gap` {gapId, what}, and `gap` is "
                                    "only allowed on a `visual_gap` shot")
            if sh.get("kit"):                                                 # A5/A6 parametric kit
                from robotics101.kitmeta import kit_problems
                beats = _expanded_beats(spec, scene, reg, exp_cache)          # cues are checked where they render:
                lo, hi = _expanded_range(scene, sh)                           # authored range shifted like expand
                hi = min(hi, len(beats) - 1)
                for msg in kit_problems(sh["kit"], scene.get("parameters") or {}, beats[lo:hi + 1]):
                    report.error(f"{where}.kit", msg)
            if vis == "visual_gap":
                pass
            elif vis and not vis.startswith(("concept_", "example_", "part_")):
                from robotics101.cartoon.visuals import all_visuals
                known = all_visuals()
                if vis not in known:
                    report.error(where, f"unknown shot visual '{vis}' (known: {sorted(known)} or concept_<icon>)")
        est = words / DIALOGUE_WPS
        if est < MIN_DIALOGUE_COVERAGE * scene["durationTargetSeconds"]:
            report.warn(f"$.scenes[{i}].beats",
                        f"~{est:.0f}s of dialogue for a {scene['durationTargetSeconds']:g}s scene "
                        f"(< {MIN_DIALOGUE_COVERAGE:.0%}): add lines/gags or shorten the scene")

    thresholds = {s["parameters"]["thresholdMeters"] for s in spec["scenes"] if "thresholdMeters" in s["parameters"]}
    if len(thresholds) > 1:
        report.error("$.scenes", f"stop threshold must be the same in every scene, got {sorted(thresholds)}")
    for path, msg in fact_problems(spec):
        report.error(path, msg)
    kids = (spec.get("publishing") or {}).get("madeForKids", False)
    for path, msg in kidsafe_problems(spec):
        (report.error if kids else report.warn)(path, msg)


def _check_scene_ids(scenes: list[dict], report: ValidationReport) -> None:
    seen: dict[str, int] = {}
    for i, scene in enumerate(scenes):
        sid = scene["sceneId"]
        if sid in seen:
            report.error(f"$.scenes[{i}].sceneId", f"duplicate sceneId '{sid}' (first at scenes[{seen[sid]}])")
        else:
            seen[sid] = i


def _check_sequences(scenes: list[dict], report: ValidationReport) -> None:
    seqs = [s["sequence"] for s in scenes]
    dupes = sorted({q for q in seqs if seqs.count(q) > 1})
    if dupes:
        report.error("$.scenes", f"duplicate scene sequence numbers: {dupes}")
    expected = list(range(1, len(scenes) + 1))
    if sorted(seqs) != expected and not dupes:
        report.error("$.scenes", f"scene sequences must be contiguous 1..{len(scenes)}, got {sorted(seqs)}")


def _check_durations(spec: dict, report: ValidationReport) -> None:
    target = spec["durationTargetSeconds"]
    lo, hi = episode_duration_range(spec)
    if not lo <= target <= hi:
        report.warn(
            "$.durationTargetSeconds",
            f"episode target {target}s outside product window {lo:g}..{hi:g}s",
        )
    total = sum(s["durationTargetSeconds"] for s in spec["scenes"])
    if abs(total - target) > SCENE_SUM_TOLERANCE * target:
        report.warn(
            "$.scenes",
            f"sum of scene targets {total:g}s differs from episode target {target}s "
            f"by more than {SCENE_SUM_TOLERANCE:.0%}",
        )


def _check_templates(scenes: list[dict], report: ValidationReport) -> None:
    for i, scene in enumerate(scenes):
        engine, name = scene["engine"], scene["template"]
        tmpl = get_template(engine, name)
        if tmpl is None:
            report.error(f"$.scenes[{i}].template", f"unknown template '{name}' for engine '{engine}'")
            continue
        for msg in tmpl.validate_params(scene["parameters"]):
            report.error(f"$.scenes[{i}].parameters", f"{name}: {msg}")


def validate_file(path: Path) -> ValidationReport:
    """Load and validate an EpisodeSpec file. Raises OSError / json.JSONDecodeError on bad input."""
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_episode(spec)
