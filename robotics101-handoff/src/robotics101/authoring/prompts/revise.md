version: 4
Revise the episode to fix every blocker and major finding {{findings}} and the deterministic gate errors
{{gateErrors}}. Change as little as possible and return ONLY the scenes you changed (never unchanged ones); keep claim mapping, parameters and gag tags consistent. Keep every
scene's `template` a catalogue name (never null), `background` `"auto"` or `{"theme": ...}`, no scene-level
`schemaVersion`, beats only line/sfx/action/pause/music (music uses `cue`). Template parameters only from the
catalogue {{catalog}}: never add a parameter a template does not declare (a `cartoon_concept` scene keeps extra numbers
in `parameters.values`); when dialogue quotes a number no parameter shows, change the dialogue. Owner editorial
decisions (binding; never reintroduce what an edit removed): {{editorial}}.
Episode: {{episode}}.
