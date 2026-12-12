# Authoring track A1–A7 (built, offline) — implementation notes

Plan: `docs/PLAN-authoring.md` (rev 2, ff11426). Owner approved building A1–A7 (free, offline, fixture-only) on
2026-11-26 (relayed by Grok Bot, 10:00 AM CST). A8 (first paid milestone: `ANTHROPIC_API_KEY` + ≈ $15 S1 cap) is
**not** started and needs the owner's explicit yes.

No paid calls: no LLM/API calls, no ElevenLabs credits; tests run with recorded/hand-written fixtures and sockets
blocked.

## A1 — contracts, curriculum, catalogue, reviews
- Contracts: `contracts/authoring/*.schema.json` (request, curriculum, sources, facts, outline, visual_bindings,
  visual_gaps, trace, critique, authoring_report, review_packet, review_approval, sequence, canon);
  `robotics101.authoring.schemas` validates and writes canonical JSON (sorted keys, no wall-clock) and returns the
  SHA-256. (The plan's `contracts/authoring-request.schema.json` lives at `contracts/authoring/request.schema.json`.)
- Curriculum: `curriculum/sequence.yaml` (ep-001 published; ep-002 `distance_with_light`, ep-003 `line_following`,
  ep-004 `arms_and_grippers`; 8 backlog topics, each with `expectedVisuals`). **Topic order is the plan's
  provisional default** (`provisional: [order]`), owner-editable. `curriculum/canon.json` from ep-001 (3 m range,
  0.5 m threshold, 60° high-five, vocabulary); `canon_problems` flags a spoken value for a canon quantity that
  differs, unless the line marks a different robot/sensor.
- Catalogue: `robotics101 authoring catalog [--out]` joins code (cartoon templates, visuals, icons, vignettes, SFX,
  music, sets, backgrounds, kit primitives) with capability cards in `authoring/capabilities.yaml`; the card↔code
  test fails on any mismatch; snapshot `tests/golden/authoring/catalog.json`.
- Reviews: `robotics101.authoring.review` — packets R1/R2 with artifact hashes (R2 embeds the R1 packet hash, so an
  R1 change voids R2), approval checker (missing | invalid | not_approved | sha_mismatch | stale_chain | approved),
  R3 = existing `approval.json`. `robotics101 authoring review <run> R1|R2 [--write]` never approves.

## A2 — providers, prompts, trace, budget, no network
- `robotics101.authoring.llm`: `LLMProvider.complete(stage, prompt_id, prompt_version, model, messages, schema)`;
  `FixtureProvider` (default; replays `<key>.json`, $0, missing fixture → `MissingFixture` naming the key),
  `RecordingProvider` (wraps a real provider, writes fixtures — A8), `AnthropicProvider` (lazy import; refuses
  unless `ROBOTICS101_AUTHORING_LIVE=1` and `ANTHROPIC_API_KEY` is configured; key via env/.env, never logged).
  Fixture key = SHA-256 of (prompt id, prompt version, model, whitespace-normalised messages, schema). Malformed or
  schema-violating output → `ProviderOutputError`.
- Prompt registry: `src/robotics101/authoring/prompts/<id>.md` (plan, research, extract, outline, script, bind,
  critique, revise); effective version = declared + sha12 of template + registry excerpt (a registry edit changes
  the version and every fixture key).
- `trace.py`: `trace.jsonl` records (contract-validated; fixture latency 0, no wall-clock), prices from
  `authoring/prices.yaml` (**unverified plan prices; A8 must verify**), budget guard prices the worst case before
  every call: run budget (default $8), per-stage caps, monthly cap (`ROBOTICS101_AUTHORING_MAX_USD_MONTH`).
- `authoring/config.yaml`: all plan defaults that are still open are marked `provisional` (budget caps, engagement
  and rubric thresholds, reading level, age band default, role line-up).
- Tests: conftest blocks AF_INET/AF_INET6 `connect` for the whole suite and clears the live flag/key; an AST test
  forbids network imports in `authoring/` and `cartoon/kit/` outside `llm.py`.

## A3 — deterministic gates + engagement gate (calibrated on ep-001)
- `robotics101 authoring gate <spec> [--facts F] [--outline O] [--gaps G] [--age-band B] [--out DIR] [--screenplay]`
  writes a contract-valid `authoring_report.json` (+ optional Markdown screenplay). Blocking gates: format.schema
  (existing validator incl. `lint.fact_problems`), facts.numbers (every spoken number ↔ a verified claim, exact or
  min..max range, plus canon `curriculum/canon.json`), facts.ranges (`authoring/ranges.yaml`), facts.cross_scene,
  facts.teaching_lines (every teaching line cites a verified claim via `lineClaims`), kidsafe.topic, caption.dry_run
  (subtitle chunker on an estimated timeline: max 2 lines, ≥ 80 % one-line), layout.dry_run (explain lines inside an
  illustration/solo shot; `visual_gap` only if listed in visual_gaps.json), engagement.*. Warnings: reading level
  (Flesch-Kincaid), timing vs `durationTargetSeconds`.
- `timeline.estimate_timing(spec, wps=2.6)` gives a timing.json-shaped estimate with the voice.dialogue rules, so
  gates run before any audio exists.
- `independence.py`: source allowlist `authoring/sources.yaml` (tiers/groups, blocked list), independence reasons
  (not allowlisted, wikipedia, same publisher group, near-duplicate / syndicated by shingle Jaccard + longest shared
  run, cites each other, same upstream), `verify_claims` recomputes status (verified needs 2 independent sources
  with the excerpt present; else single_source / unverified; contradicted kept).
- Engagement (`engagement.py`, provisional thresholds in `authoring/config.yaml`): visual change ≤ **9.0 s**
  (plan said 8; ep-001 measures 8.43 s estimated / 7.58 s on real v7 timing), cold open ≤ **40 s** (plan said 30;
  ep-001 = 37.4 s), gag density, reaction density, monologue length, hook + hook callback, chant, audience
  questions, first concept time. Visual events counted: scene/shot bounds, concept card, actions, emotion poses,
  readouts, impact SFX, card/kit cue words. Both changes are calibration to the shipped, owner-approved ep-001 and
  are user-tunable.
- **ep-001 result:** all blocking gates pass with `tests/golden/authoring/robots_sense_think_act/facts.extracted.json`
  + `curriculum/outlines/ep-001.json`; the QA check `engagement.*` (cartoon/qa.py, hard when an outline exists) passes
  9/9 on the real out/m05.8-v7 timing. Fixture source pages are hand-written, labelled, on `*.fixture.test` domains.
- `cartoon/lint.py` units extended (mm, seconds, Hz, percent). lint.py and qa.py are outside the scene-lock code
  hash, so no ep-001 lock changed.

## A4 — visual gaps, `visual_gap` placeholder, QA + publish blocker
- `authoring/gaps.py`: `make_gap`/`gaps_doc` (contract `visual_gaps`), `placeholder_shot`, `apply_placeholders`,
  `gap_problems` (every placeholder listed, same scene), `publish_blockers`. CLI `robotics101 authoring gaps
  <visual_gaps.json> [--spec S] [--apply OUT]` prints the report, checks consistency, writes a spec with placeholders.
- Spec: a shot may carry `gap: {gapId, what}` with `visual: "visual_gap"` (additive in schemas 1.1–1.3; validation
  requires both together). The placeholder (`cartoon/kit/placeholder.py`) is hazard-striped, says
  "VISUAL COMING SOON", what must be shown and the gap id, and is always animated. Golden:
  `tests/golden/kit/visual_gap-960.png`.
- QA `authoring.visual_gaps` (hard, every cartoon bundle): fails when any placeholder is shown (R3 cannot approve
  it) or a placeholder is not listed in the bundle's `visual_gaps.json`; passes when none is shown.
- `publish --dry-run`: blocker gaps listed in `visual_gaps.json` and shown placeholders are publish blockers.
  `authoring.review.check_r3` returns `placeholder` for such a bundle.
- Render hooks (shared code): `visuals.visual()` dispatches `visual_gap` / `kit_<primitive>` to `cartoon/kit`,
  `scenes.stage_shots` carries `kit` / `gap` on the shot, `scenes.shot_context` resolves kit cues. `kit_` and
  `visual_gap` count as teaching/example visuals. `approvals.code_sha256` now also hashes `cartoon/kit/*.py`
  (honest: kit code draws frames). These change the code hash, so the 9 ep-001 locks are refreshed by frame-identical
  re-previews after A6 (see PROGRESS).

## A5–A6 — visual kit + coverage
See PROGRESS (A5/A6 rows), `docs/COVERAGE-authoring.md`, contracts/kit/, `cartoon/kit/`, tests/golden/kit/.

## A7 — end-to-end fixture run (episode-1 topic), golden spec, malformed-output tests
- `authoring/pipeline.py` `run(request, out_root, fixture_dir, mode="fixture", allowlist, revise_rounds=2)` and CLI
  `robotics101 authoring run <request.json> --fixtures DIR [--allowlist Y] [--out out/authoring]`. Stages:
  plan → research (allowlist filter; fixture "web" = `<fixtures>/pages.json` url → stored page) → extract → verify
  (`independence.verify_claims`, deterministic) → outline → **R1 packet** → script (one call per scene) →
  [gates → critique (critic + critic_second; the lower score counts) → revise] ≤ 2 rounds (gate errors skip the
  critic and go straight to revise) → bind (catalogue names, kit params/cues via `kitmeta.kit_problems`, gaps →
  placeholders) → final gates (A3 gates + `format.strict` + `rubric.*` + `budget`) → `episode.source.json`,
  `screenplay.md`, **R2 packet**, `run.json`. Every model call goes through `LLMProvider.complete` (budget guard +
  trace). Any failure raises (`AuthoringError` / `ProviderOutputError` / `MissingFixture` / `BudgetExceeded`) and
  leaves **no** `episode.source.json`. Nothing approves R1/R2.
- Run dir `out/authoring/<episodeId>/<runId>/` (runId = sha12 of the normalised request + prompt versions + roles +
  mode): request, curriculum, sources (+ pages/), facts.extracted, facts, verify, outline, line_claims,
  critique/pass-N, revisions/round-N, visual_bindings, visual_gaps, authoring_report, episode.source.json,
  screenplay.md, review/R1.json + R2.json, trace.jsonl, run.json.
- The teaching-line → claim map comes from the script stage (after R1), so it lives in `line_claims.json`, not in the
  R1-hashed `facts.json` (an R1 approval stays valid while the script is written); gates merge the two.
- Authored specs are schema 1.3 (`example` on derived template shots). Header (title, cast, set, music, publishing,
  `sources[]` = verified claims behind teaching lines) is assembled deterministically, not by the model.
- Hand-written fixtures: `authoring/handwritten_ep001.py` (plan/research/extract/outline from the A3 material, the 8
  ep-001 scenes, critique/revise/bind written by hand; scene-004's first draft over-claims the sensor range so the
  critic's accuracy blocker → one revise round is exercised; bind adds a sound `beam` (scene-004 beats 2–4, after Bolt's ping gag) and a
  distance `meter` (scene-005 beats 10–15)). `build()` replays them through `ScriptedProvider` (new, call-order
  outputs, $0) wrapped in `RecordingProvider` → `tests/fixtures/authoring/robots_sense_think_act/<key>.json`
  (18 fixtures) + request.json + pages.json. Rebuild after a prompt/registry/catalogue change (keys change);
  `test_fixtures_are_current` catches drift.
- Golden: `tests/golden/authoring/robots_sense_think_act/episode.source.json` + `authoring_report.json`
  (byte-identical across runs; validate --strict, all gates, expand idempotence).
- `tests/test_authoring_a7.py`: golden run (artifacts, byte identity, rerun identity, trace = 18 fixture calls at
  $0, packets never approved, CLI, live/record refuse without opt-in, missing fixture names its key) + 17
  malformed-output cases (truncated JSON, unknown template/sfx/visual/kit primitive, bad kit params, unresolved
  `$param`, Nib speaking, number not in parameters, fabricated citation, syndicated second source, unverified claim
  in dialogue, caption overflow, missing hook callback, missing chant, 12 s+ without a visual change, low fun score)
  + over-budget stop before the first call. Each yields its specific error and no spec.
- Gate additions: `facts.claims` blocks a teaching line backed only by a `single_source` **numeric** claim (§3.4);
  `captions` also enforces the §5.1 line limits (≤ 110 chars, explain ≤ 180).
- Fix found by A7 (shared validation, not lock-hashed): `_check_cartoon` checked kit cues on the authored shot range
  against the *expanded* beat list, but `expand_episode` shifts authored shots past inserted concept stings, so the
  check was off by one in scenes with a concept card (and the A5/A6 demo specs were authored to the wrong indices —
  their cues fell back to even spacing at render). The validator now shifts the range like expand does; the demo
  specs were re-indexed to authored beats.
- Not wired yet (later milestones): `render` does not call `review.render_allowed` for authored specs; live research
  (web search/fetch) and the Anthropic provider path are A8.
- Render check of the authored spec (offline preview of scene-004/005, Kokoro voices, separate approvals file): the
  first binding draft (beam over beats 0–4, meter cued on keep/fine/close/stop) hid Bolt's ping gag and updated the
  readout at the end of each line; the hand-written bind now starts the beam at beat 2 and cues the meter on the
  first distinctive word of each reading (keep/still/getting/half). Remaining render-QA findings on kit shots are
  listed in PROGRESS (QA keyword source for kit shots, idle animation of beam/meter between cues).


## A8 — first live run (ep-002 `distance_with_light`, stopped at R1)

Owner-approved paid scope: Anthropic only, **hard cap $15 total** (`ROBOTICS101_AUTHORING_MAX_USD_MONTH=15`, per-episode
budget $8), no TTS / ElevenLabs, nothing past R1. Models and prices were verified on 2026-12-05 against
https://docs.anthropic.com/en/docs/about-claude/pricing (IDs: `claude-opus-5-5` $4/$20, `claude-sonnet-5-5` $2/$10,
`claude-haiku-5-5` $0.10/$0.50 per MTok; web search $10/1,000) and recorded in `authoring/prices.yaml` (`verified: true`).

- **Guard.** `Budget.check` prices every call at its worst case *before* it is sent (including the tool-context growth
  of a research call, `pipeline.research_worst_case`); after the call it is charged, traced and appended to the
  append-only `authoring/ledger.jsonl` **before its output is validated**, then `Budget.breach()` aborts the run if the
  run, a stage or the month cap is exceeded. The month cap sums the ledger (a re-run of the same run id cannot reset it).
  Offline proof: `tests/test_authoring_a8.py` (fake client; pre-call abort, post-call overshoot, month ledger, billed
  malformed reply, failed multi-step call). This fired for real: run 4's research cost $2.10 > the $2.00 stage cap and
  the run aborted (stage cap is now $3.00; totals unchanged).
- **Provider.** No `temperature`/`top_p`/`top_k` (rejected by the 5.5 models), `output_config.effort` per stage
  (`authoring/config.yaml` `live:`), SDK retries off, `pause_turn` continued, pages from `web_fetch_tool_result` blocks
  kept. `LIVE=1` is only ever set in the environment of the one command; no key or header is written anywhere
  (`test_no_key_material_in_fixtures_goldens_or_ledger`).
- **Live research.** `web_search_20250305` + `web_fetch_20250910`, allowlisted counting domains only (no Wikipedia; BBC
  excluded — Anthropic's crawler cannot reach it), 8 searches / 8 fetches. The fetch tool only opens URLs that appeared
  in an earlier result (prompt v4 says so). Sources that were not fetched, are not https or are off-list are dropped
  with a reason in `run.json` `droppedReasons`.
- **R1 only.** `robotics101 authoring run … --mode record --stop-after R1` ends after the outline + R1 packet; nothing
  is approved. Record mode reuses an already-recorded identical call (a free resume).
- **Third-party text stays local.** Page bodies go to `*.pages.json` sidecars and the ep-002 fixtures hold short
  verbatim excerpts, so `tests/fixtures/authoring/distance_with_light/*` (except `request.json`) is git-ignored (the repo
  is public). The test that replays them skips when they are absent.
- **Result.** Ledger: 19 rows, 14 billed calls, $3.5736 in total (four attempts: crawler-blocked domain,
  thin research, off-topic research, then the accepted run). Accepted run `r-795826c661d2`: 6 sources, 16 claims (2
  verified, 14 single-source), 8-scene outline. Gap for the owner at R1: the infrared-sensor mechanism, reflection and
  tricky-surface claims are single-source (the one second source, a CMU page, is http-only), so the outline teaches
  light-vs-sound and infrared-as-warmth and leaves those concepts without a verified claim.


### A8b — refocused ep-002 research (IR distance-sensor mechanism), still stopped at R1

Owner chose option (b). Allowlist broadened (`authoring/sources.yaml`, https only; tiers A standards, B agencies/universities,
C manufacturers/maker publishers): st.com C, ti.com C, vishay.com C, global.sharp C and sharp-world.com C (Sharp group, same as
sharpsde.com), adafruit.com C, learn.sparkfun.com C, pololu.com C, learn.parallax.com C, mit.edu B, stanford.edu B,
berkeley.edu B, cornell.edu B, gatech.edu B, noaa.gov B, exploratorium.edu B, nist.gov A. The request carries the focus
(`mustInclude`/`avoid`/objectives), live outlines may cite only verified claims (one rewrite, then abort), every fetched
allowlisted https page becomes a source even if the model did not list it, and prompt rendering is one pass (page text
with `{...}` can no longer break it). Attempt 1 `r-9a3343029e76` (research $2.10) and the retry `r-343a8582cb9a` (plan and
research reused free; extract v5 + outline) cost $2.8846 in the ledger; the ledger now totals $6.4583 over 21 billed calls.
Result: 30 claims, 4 verified; only the time-of-flight mechanism (Pololu + Adafruit) is a verified *sensor* claim, so the
outline teaches that and flags range, triangulation, colour/shine and sunlight as coverage gaps.


### A8c — claim matching, source families, named manufacturer docs (extraction + verification only, $1 step cap)

Owner chose "re-check the saved pages and add ST/TI notes". **Matching:** verification was never the bug — a claim's status
is computed from its own `support` list, and any claim with an independent pair verifies. The split came from extraction:
one claim per source, written in different words (paraphrase overlap ≤ 0.17 token-Jaccard, so no lexical matcher can join
them). Fix = a `consolidate` stage (prompt `consolidate.md`): one cheap model call reads all claims + all page text and returns
extra supports, merges and new claims; code accepts only excerpts found **verbatim** in the named page, never sets a status,
and logs everything in `consolidation.json`. **Families:** pages of `retailer: true` domains (Pololu, Adafruit, SparkFun shop
pages; not `learn.*`) that share a chip/part number are ONE source family (`independence.retailer_family`); a maker document
(ST, TI) stays independent of a retailer. **Named docs:** `robotics101 authoring fetch-extra <urls> --fixtures <dir>` is a free,
https-only, allowlisted plain GET (PDF via `pdftotext`) into a git-ignored `extra_pages.json`; they become extra sources after
the recorded extraction set. Recorded fixtures (and fixture replays) skip the worst-case pre-check. Outline prompt v4: teach
one sensing method; every Explain/Fix on a new concept needs a verified claim (checked in code, one rewrite then abort).


### A9 — R1 approved with two edits; script stage blocked by a missing host template (R2 not reached)

Owner approved the ep-002 R1 outline with two edits (scene-004 "1-millimeter steps" → "measures very precisely"; scene-006
rewritten as a red/blue/black colour test on c-09, shiny tray + "tricky conditions" line removed). The edited outline is
`outline.json` (pre-edit copy `outline.pre-edit.json`, edit log `review/R1.edits.json`); the R1 packet was rebuilt and the owner's
approval recorded in `review/R1.approval.json` bound to the edited packet hash. `robotics101 authoring run … --resume-from
<run dir> [--budget-usd N]` continues an R1-approved run (refuses unless `check_review` says approved at the current hashes; the
R1 `run.json` is kept as `run.r1.json`, the continuation traces to `trace.r2.jsonl`). First live attempt (8 scene scripts + 2
revise calls, $1.0409) stopped at the format gate: the writer set `template: null` on scenes 2–6, which the EpisodeSpec schema
rejects (`template` must be a registered string), and every registered template is a bespoke ep-001 staging (sound ping, robot
checkup, servo, …) with its own default shots — there is no generic host for a new "light sensor" concept scene. That is a template
library decision for the owner (new host template vs. closest-template host + gap), not something to paper over in code.

### A9b — `cartoon_concept` (staging deferred) + R2 script retry

- **`cartoon_concept`** (engine `cartoon`): topic-agnostic concept scene. Optional, closed params — `layout`
  (`dialogue|diagram|split`), `diagram` (`none` or a kit primitive), `props` (≤ 4 distinct of `box, lamp, flag, marker,
  stopwatch`), `values` (name → number or list of 1–12 numbers). Kit `$name` params resolve against the scene parameters
  plus `parameters.values` (`kitmeta.param_namespace`; the future staging must resolve through the same helper).
- Its capability card has `stagingDeferred: true`: `card_problems()` skips the STAGING check for it; `catalog.staging_deferred()`
  / `unstaged_templates(spec)` list such templates. `cartoon/` is untouched (`code_sha256()` still `bfb824c8…`, ep-001
  locks valid). **Rendering fails loudly**: `render`, `render-scenes` and `render-cartoon` refuse a spec with an unstaged
  template before any voice/TTS work (`_refuse_unstaged`, exit `EXIT_INPUT`), and `build_scene` itself raises `KeyError`
  (no silent fallback) — tests in `tests/test_authoring_a9.py`.
- Writer: `script.md` v2 / `revise.md` v3 — template always a catalogue name, background `"auto"` or `{theme}`, no
  scene `schemaVersion`, beats only line/sfx/action/pause/music (writer schema enforces template string + beat types), a
  citable-claims list with "cite only what the line says", and the owner's binding R1 decisions
  (`review/R1.approval.json` notes + `review/R1.edits.json`, `"none"` when absent). Revise also sees the catalogue.
- Deterministic normalisation of written/revised scenes (recorded as `normalized` in `run.json`): bare background theme →
  `{theme}`, stray scene `schemaVersion` dropped, music `id` → `cue`, bare pause → 1 s, a section repeating the previous
  section's theme → `"auto"`.
- A resumed run never rewrites the approved `review/R1.json`. `maxOutputTokens.revise` 12000 → 20000 (12000 hit max_tokens; above ~21k the SDK demands streaming).

- **Status (Dec 12, 2026):** R2 not yet produced for ep-002 — recorded replays reach the 3-round revise cap with `facts.claims` (unmapped teaching lines) and `engagement.monologue` still failing. Next step: a fresh live revise round (≈$0.3–0.5) from the cached drafts; needs the owner's go-ahead for the spend. A revise that returns no line mappings keeps the scene's old mapping (`merge_revised_line_claims`).
