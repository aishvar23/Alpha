version: 6
Revise the episode to fix every blocker and major finding {{findings}} and the deterministic gate errors
{{gateErrors}}. Change as little as possible and return ONLY the scenes you changed (never unchanged ones); keep claim mapping, parameters and gag tags consistent. Keep every
scene's `template` a catalogue name (never null), `background` `"auto"` or `{"theme": ...}`, no scene-level
`schemaVersion`, beats only line/sfx/action/pause/music (music uses `cue`). Template parameters only from the
catalogue {{catalog}}: never add a parameter a template does not declare (a `cartoon_concept` scene keeps extra numbers
in `parameters.values`); when dialogue quotes a number no parameter shows, change the dialogue. Owner editorial
decisions (binding; never reintroduce what an edit removed): {{editorial}}.
Spoken numbers: a figure may be said only if the scene's template declares a parameter holding exactly that value
(`cartoon_concept` keeps numbers in `parameters.values`). Never add undeclared parameters; when the template has no
parameter for a figure (e.g. cartoon_obstacle_rematch only has thresholdMeters and obstacle), rewrite the line without that
figure ("closer and closer", "still far") — keep only numbers a declared parameter equals.
A recap chant is a `music` beat with cue `chant_beat` followed by three consecutive one-word `line` beats made of taught
vocabulary / concept-title words; never invent fields such as `chant` on a beat.
Episode: {{episode}}.
