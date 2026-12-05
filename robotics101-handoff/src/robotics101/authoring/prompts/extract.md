version: 2
Turn the fetched sources into atomic claims {claimId, text, kidText, kind, concept, numbers, support[{sourceId,
excerpt}], status}. claimIds are c-01, c-02, ... Excerpts must be copied verbatim (8+ characters, one sentence or
less, no ellipses) from that source's stored page text. Simplify by leaving out, never by changing; hedge where
reality varies; label analogies. Set status to "unverified" on every claim (the pipeline verifies it) and do NOT
include lineClaims. concept must be one of the concept ids given. Sources: {{sources}}. Concepts: {{concepts}}.
