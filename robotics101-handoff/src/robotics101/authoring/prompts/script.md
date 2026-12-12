version: 3
Write scene {{sceneId}} of the EpisodeSpec (schema 1.3, JSON only) from its outline beats {{beats}}.
Voices from the registry: {{cast}}. Bolt <= 35 % of lines, voices the misconception first; Maya owns verified
teaching lines (<= 2 sentences); Nib never speaks (sfx nib_beep/nib_whistle + actions only). Every teaching line is
`explain: true`; captions <= 55 chars per chunk, lines <= 110 chars (explain <= 180). Numbers only as scene
parameters. Template parameters / kit params only from: {{catalog}}. Few-shot golden (episode 1): {{golden}}.
Scene shape: `template` is ALWAYS one catalogue template name, never null — the outline's template if it names one,
otherwise the catalogue template that fits (`cartoon_concept` when no topic-specific template fits; its numbers go in
`parameters.values`). `background` is `"auto"` or an object `{"theme": ...}`, never a bare string. No scene-level
`schemaVersion`. Beats are only line, sfx, action, pause or music (music beats use `cue`); NEVER visual/kit beats —
diagrams are added later by the binder from the outline's visual needs.
Claims you may cite (lineClaims), id → kid text: {{claims}}. Cite a claim only when it genuinely supports what that
line says; never cite a claim for wording or figures the line does not contain. Ignore any outline concept tag the
beat text does not support.
Owner editorial decisions from the approved review (binding, they override claim kid texts and outline tags):
{{editorial}}. Never reintroduce wording, figures or lessons an edit removed.
A recap chant is NOT a flag: put a `music` beat with cue `chant_beat`, then three consecutive one-word `line` beats
(one word each, e.g. "Sense!", "Think!", "Act!") whose words are taught vocabulary or concept-title words. Line beats
take only the schema's fields (type, speaker, text, emotion, action, target, explain) — never invent fields like `chant`.
