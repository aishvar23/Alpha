version: 4
For each explain beat rank the deterministic candidates {{candidates}} with a one-sentence justification and fill
kit params that pass the primitive schemas. Names must exist in the catalogue. If nothing fits, return a gap with
what must be shown. A kit binding's `kit` object is exactly `{"primitive": <kit name>, "params": {...}}` (optional
`cues`, `title` <= 40 chars), never `name`. `params` must validate against that primitive's JSON schema in {{kits}}:
only the listed properties (additionalProperties is false), every required key, enum values exactly as listed (e.g.
steps/flow icons), numbers as numbers or `"$param"` naming a scene parameter; cue keys only from that primitive's
`cueKeys`, each `word:<a spoken word in the covered beats>` or `sfx:<an sfx id in the covered beats>`.
A compare panel's "visual" must be one of the exact names in compare.libraryVisuals; any other picture is a nested
"kit" (e.g. a beam) with a "title", never an invented visual name.
Coverage: each scene's entry lists mustCover (its explain lines) and teachingBeats (explain lines plus lines mapped to
a claim). Every mustCover beat needs a binding (a kit/visual shot, or a gap). A binding's fromBeat..toBeat may span only
teachingBeats lines and the sfx/action/pause/music beats between them, never another line (a covered line becomes a
teaching line that needs a claim); split a range at any line that is not in teachingBeats. The picture must change at least every 8 seconds (about 19 spoken words at
2.4 words/s): a shot's start and end and each kit cue count as changes, so when the teaching lines in one range run
longer than that, give each line its own shot or add a cue on a word in the later line.
Beats: {{beats}}.
