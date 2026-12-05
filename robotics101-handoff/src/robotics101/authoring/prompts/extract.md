version: 5
Turn the fetched sources into atomic claims {claimId, text, kidText, kind, concept, numbers, support[{sourceId,
excerpt}], status}. claimIds are c-01, c-02, ... Be thorough: for EACH research question, extract every distinct fact any
source states about it (expect roughly 15-25 claims), including how a sensor works (emit, reflect, detect), how distance
is worked out (triangulation / position-sensitive detector, time of flight), range numbers, and what fools it (dark, shiny,
clear surfaces, sunlight / ambient light). Give a claim a support entry from EVERY source that states that same fact in
its own words, so that independent pairs exist; a fact only one source states is still a claim (it just has one support).
Each excerpt must be copied verbatim (8+ characters, one sentence or less, no ellipses) from that source's stored page
text. Simplify by leaving out, never by changing; hedge where reality varies; label analogies. Set status to
"unverified" on every claim (the pipeline verifies it) and do NOT include lineClaims. concept must be one of the concept
ids given. Sources: {{sources}}. Concepts: {{concepts}}. Research questions: {{questions}}.
