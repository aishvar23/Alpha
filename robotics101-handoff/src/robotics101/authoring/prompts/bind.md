version: 2
For each explain beat rank the deterministic candidates {{candidates}} with a one-sentence justification and fill
kit params that pass the primitive schemas. Names must exist in the catalogue. If nothing fits, return a gap with
what must be shown. A kit binding's `kit` object is exactly `{"primitive": <kit name>, "params": {...}}` (optional
`cues`, `title` <= 40 chars), never `name`. `params` must validate against that primitive's JSON schema in {{kits}}:
only the listed properties (additionalProperties is false), every required key, enum values exactly as listed (e.g.
steps/flow icons), numbers as numbers or `"$param"` naming a scene parameter; cue keys only from that primitive's
`cueKeys`, each `word:<a spoken word in the covered beats>` or `sfx:<an sfx id in the covered beats>`.
Beats: {{beats}}.
