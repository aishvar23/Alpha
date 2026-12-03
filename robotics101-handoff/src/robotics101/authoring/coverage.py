"""A6 coverage report (PLAN-authoring §5.5): which ``expectedVisuals`` of the curriculum topics the catalogue can draw.

Deterministic and offline. An expected visual lists the ``keywords`` it must SEE (curriculum/sequence.yaml). A
catalogue entry (template, library visual, kit primitive; each with its capability card) *covers* it when every keyword
is among the entry's ``shows`` tokens and none is among its ``cannotShow`` tokens. A visual covered by no single entry
is a **gap** (``partial`` if one entry covers at least half of the keywords, naming what is missing). Coverage is
measured twice: with the whole catalogue and without the kit, so the kit's contribution is visible."""

from __future__ import annotations

from robotics101.authoring import catalog as C
from robotics101.authoring import curriculum as CU

DEFAULT_EPISODES = (2, 3, 4)
TARGET = 0.80


def _tokens(vals) -> set[str]:
    return {str(v).strip().lower() for v in (vals or [])}


def _best(keywords: list[str], entries: list[dict]) -> tuple[list[str], list[str], list[str]]:
    """(covering entries, best partial entry, missing keywords of the best partial)."""
    kw = _tokens(keywords)
    full, best, miss = [], "", sorted(kw)
    for e in entries:
        shows, cannot = _tokens(e["shows"]), _tokens(e["cannotShow"])
        have = kw & shows
        blocked = kw & cannot
        if kw and have == kw and not blocked:
            full.append(f"{e['kind']}:{e['name']}")
        elif len(kw - shows) < len(miss) and have:
            best, miss = f"{e['kind']}:{e['name']}", sorted(kw - shows)
    return full, ([best] if best and not full else []), ([] if full else miss)


def coverage(episodes=DEFAULT_EPISODES, seq: dict | None = None, cat: dict | None = None) -> dict:
    seq = seq or CU.sequence()
    ents = C.entries(cat)
    no_kit = [e for e in ents if e["kind"] != "kit"]
    topics, rows = [], []
    for t in seq["topics"]:
        if t.get("episode") not in episodes:
            continue
        tr = []
        for ev in t.get("expectedVisuals") or []:
            full, part, miss = _best(ev["keywords"], ents)
            full0, _, _ = _best(ev["keywords"], no_kit)
            row = {"topicId": t["topicId"], "episode": t["episode"], "id": ev["id"], "need": ev["need"],
                   "status": "covered" if full else ("partial" if part else "gap"),
                   "coveredBy": full, "bestPartial": part, "missingKeywords": miss,
                   "coveredWithoutKit": bool(full0), "usesKit": bool(full) and not full0}
            tr.append(row)
            rows.append(row)
        n = len(tr)
        c = sum(r["status"] == "covered" for r in tr)
        topics.append({"topicId": t["topicId"], "episode": t["episode"], "title": t["title"], "needed": n,
                       "covered": c, "coverage": round(c / n, 3) if n else None,
                       "gaps": [r["id"] for r in tr if r["status"] != "covered"]})
    total = len(rows)
    cov = sum(r["status"] == "covered" for r in rows)
    nokit = sum(r["coveredWithoutKit"] for r in rows)
    return {"schema": "robotics101.authoring.coverage/1", "episodes": list(episodes), "target": TARGET,
            "method": "every expectedVisuals keyword must be in one catalogue entry's `shows` and none in its "
                      "`cannotShow` (authoring/capabilities.yaml cards + code inventory)",
            "needed": total, "covered": cov, "coverage": round(cov / total, 3) if total else None,
            "withoutKit": nokit, "coverageWithoutKit": round(nokit / total, 3) if total else None,
            "meetsTarget": bool(total) and cov / total >= TARGET, "topics": topics, "visuals": rows}


def markdown(rep: dict) -> str:
    out = ["# Visual-kit coverage report (A6)", "",
           f"Method: {rep['method']}.", "",
           f"**Overall: {rep['covered']} of {rep['needed']} needed visuals covered = {rep['coverage']:.0%}** "
           f"(target {rep['target']:.0%}: {'met' if rep['meetsTarget'] else 'NOT met'}). "
           f"Without the kit: {rep['withoutKit']} of {rep['needed']} = {rep['coverageWithoutKit']:.0%}.", "",
           "| episode | topic | covered | coverage | gaps |", "|---|---|---|---|---|"]
    for t in rep["topics"]:
        out.append(f"| {t['episode']} | {t['topicId']} | {t['covered']}/{t['needed']} | "
                   f"{(t['coverage'] or 0):.0%} | {', '.join(t['gaps']) or '-'} |")
    out += ["", "| episode | visual | status | covered by | missing |", "|---|---|---|---|---|"]
    for r in rep["visuals"]:
        out.append(f"| {r['episode']} | {r['id']} | {r['status']} | {', '.join(r['coveredBy']) or '-'} | "
                   f"{', '.join(r['missingKeywords']) or '-'} |")
    return "\n".join(out) + "\n"


__all__ = ["DEFAULT_EPISODES", "TARGET", "coverage", "markdown"]
