"""``robotics101 authoring ...`` (offline; no paid calls)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _cmd_catalog(args) -> int:
    from robotics101.authoring.catalog import build_catalog, card_problems
    probs = card_problems()
    cat = build_catalog()
    text = json.dumps(cat, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"catalog: {args.out} ({', '.join(f'{k} {len(v)}' for k, v in cat.items() if isinstance(v, (dict, list)))})")
    else:
        sys.stdout.write(text)
    for p in probs:
        print(f"card problem: {p}", file=sys.stderr)
    return 1 if probs else 0


def _cmd_review(args) -> int:
    from robotics101.authoring.review import check_review, write_packet
    if args.write:
        path, sha = write_packet(args.run_dir, args.point)
        print(f"{args.point} packet: {path} sha256 {sha}")
    print(json.dumps(check_review(args.run_dir, args.point), indent=2))
    return 0


def add_parser(sub) -> None:
    a = sub.add_parser("authoring", help="topic-to-script authoring tools (offline, fixture mode; no paid calls)")
    asub = a.add_subparsers(dest="authoring_cmd", required=True)
    c = asub.add_parser("catalog", help="print/write the catalogue (code + capability cards); exit 1 on card problems")
    c.add_argument("--out", type=Path, default=None)
    c.set_defaults(func=_cmd_catalog)
    r = asub.add_parser("review", help="R1/R2 review packet status (--write builds the packet; never approves)")
    r.add_argument("run_dir", type=Path)
    r.add_argument("point", choices=["R1", "R2"])
    r.add_argument("--write", action="store_true")
    r.set_defaults(func=_cmd_review)
    _extra(asub)


def _cmd_gate(args) -> int:
    from robotics101.authoring.gates import run_gates
    from robotics101.authoring.schemas import write_artifact
    from robotics101.authoring.screenplay import screenplay
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    load = lambda p: json.loads(p.read_text(encoding="utf-8")) if p else None   # noqa: E731
    doc = run_gates(spec, facts=load(args.facts), outline=load(args.outline), gaps=load(args.gaps),
                    age_band=args.age_band)
    if args.out:
        write_artifact(args.out, doc, "authoring_report")
    if args.screenplay:
        args.screenplay.write_text(screenplay(spec, load(args.gaps)), encoding="utf-8")
    for g in doc["gates"]:
        flag = "ok  " if g["ok"] else ("FAIL" if g["blocking"] else "warn")
        print(f"{flag} {g['id']}: {g['message']}")
    print(f"authoring gates: {doc['status'].upper()}")
    return 0 if doc["status"] == "pass" else 1


def _extra(asub) -> None:
    g = asub.add_parser("gate", help="run the deterministic + engagement gates on an authored spec (no render)")
    g.add_argument("spec", type=Path)
    g.add_argument("--facts", type=Path, default=None)
    g.add_argument("--outline", type=Path, default=None, help="outline.json (gag tags, hook)")
    g.add_argument("--gaps", type=Path, default=None)
    g.add_argument("--age-band", default="6-9", choices=["6-9", "9-12"])
    g.add_argument("--out", type=Path, default=None, help="write authoring_report.json")
    g.add_argument("--screenplay", type=Path, default=None, help="write the R2 screenplay view (.md)")
    g.set_defaults(func=_cmd_gate)
    _extra2(asub)


def _cmd_coverage(args) -> int:
    import json
    from robotics101.authoring import coverage as CV
    rep = CV.coverage()
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print(CV.markdown(rep), end="")
    if args.out:
        Path(args.out).write_text(CV.markdown(rep), encoding="utf-8")
        Path(args.out).with_suffix(".json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    return 0 if rep["meetsTarget"] else 1


def _cmd_gaps(args) -> int:
    from robotics101.authoring.gaps import apply_placeholders, gap_problems, load_gaps
    gaps = load_gaps(args.gaps)
    if gaps is None:
        print(f"no such file: {args.gaps}", file=sys.stderr)
        return 2
    for g in gaps["gaps"]:
        print(f"{g['gapId']} [{g['severity']}] {g['sceneId']} beats {g['beats']}: {g['whatMustBeShown']} "
              f"(suggested {g['suggestedKind']}; closest {g.get('closestExisting') or '-'})")
    n_block = sum(g["severity"] == "blocker" for g in gaps["gaps"])
    print(f"visual gaps: {len(gaps['gaps'])} ({n_block} blocker)")
    if not args.spec:
        return 0
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    if args.apply:
        spec = apply_placeholders(spec, gaps)
        args.apply.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"spec with placeholders: {args.apply}")
    probs = gap_problems(spec, gaps)
    for p in probs:
        print(f"FAIL {p}")
    return 1 if probs else 0


def _extra2(asub) -> None:
    cv = asub.add_parser("coverage", help="A6: coverage of ep-002..004 expectedVisuals by the catalogue (exit 1 below 80 %)")
    cv.add_argument("--out", help="write the markdown report here (+ .json beside it)")
    cv.add_argument("--json", action="store_true")
    cv.set_defaults(func=_cmd_coverage)
    g = asub.add_parser("gaps", help="A4: print a visual_gaps.json report; --spec checks placeholder consistency, "
                                     "--apply OUT writes the spec with VISUAL COMING SOON placeholder shots")
    g.add_argument("gaps", type=Path)
    g.add_argument("--spec", type=Path, default=None)
    g.add_argument("--apply", type=Path, default=None)
    g.set_defaults(func=_cmd_gaps)
    _extra3(asub)


def _cmd_run(args) -> int:
    import yaml

    from robotics101.authoring.pipeline import AuthoringError, run
    req = json.loads(args.request.read_text(encoding="utf-8"))
    if args.budget_usd is not None:
        req = {**req, "budgetUsd": args.budget_usd}
    allow = yaml.safe_load(args.allowlist.read_text(encoding="utf-8")) if args.allowlist else None
    try:
        res = run(req, out_root=args.out, fixture_dir=args.fixtures, mode=args.mode, allowlist=allow,
                  revise_rounds=args.revise_rounds, stop_after=args.stop_after, resume_from=args.resume_from,
                  polish=args.polish)
    except AuthoringError as e:
        print(f"authoring run FAILED at {e}", file=sys.stderr)
        return 1
    if res.spec_path is None:                      # --stop-after R1
        print(f"run {res.run_id}: {res.calls} calls, ${res.usd:.4f}; stopped after R1 (no script, no R2)")
        print(f"review: {res.run_dir / 'review' / 'R1.json'} written - awaiting the owner (never auto-approved)")
        return 0
    for g in res.report["gates"]:
        flag = "ok  " if g["ok"] else ("FAIL" if g["blocking"] else "warn")
        print(f"{flag} {g['id']}: {g['message']}")
    print(f"run {res.run_id}: {res.calls} calls, ${res.usd:.4f}, {res.rounds} revise round(s)")
    print(f"spec: {res.spec_path}")
    print(f"review: {res.run_dir / 'review' / 'R1.json'} and R2.json written - awaiting the owner (never auto-approved)")
    return 0


def _cmd_fetch_extra(args) -> int:
    from robotics101.authoring.fetch import FetchError, fetch_extra
    try:
        got = fetch_extra(args.urls, args.fixtures / "extra_pages.json")
    except (FetchError, OSError) as e:
        print(f"fetch-extra FAILED: {e}", file=sys.stderr)
        return 1
    for u in args.urls:
        print(f"{u}: {got[u]['chars']} chars{' (truncated)' if got[u]['truncated'] else ''}")
    print(f"wrote {args.fixtures / 'extra_pages.json'} (third-party text: local only, git-ignored)")
    return 0


def _extra3(asub) -> None:
    f = asub.add_parser("fetch-extra", help="plain (free, no search) fetch of NAMED https documents on allowlisted "
                                            "hosts into <fixtures>/extra_pages.json (A8c)")
    f.add_argument("urls", nargs="+")
    f.add_argument("--fixtures", type=Path, required=True)
    f.set_defaults(func=_cmd_fetch_extra)
    r = asub.add_parser("run", help="A7: full authoring run (plan → … → bind → gates → spec + R1/R2 packets); "
                                    "fixture mode by default (offline, $0)")
    r.add_argument("request", type=Path, help="request.json (PLAN-authoring §1.1)")
    r.add_argument("--fixtures", type=Path, required=True, help="fixture dir (<key>.json + pages.json)")
    r.add_argument("--out", type=Path, default=Path("out/authoring"))
    r.add_argument("--allowlist", type=Path, default=None, help="source allowlist (default authoring/sources.yaml)")
    r.add_argument("--mode", choices=["fixture", "record", "live"], default="fixture",
                   help="record/live need ROBOTICS101_AUTHORING_LIVE=1 + a key (A8, owner-approved only)")
    r.add_argument("--revise-rounds", type=int, default=2)
    r.add_argument("--stop-after", choices=["R1"], default=None,
                   help="stop after the outline + R1 packet (no script, no R2)")
    r.add_argument("--resume-from", type=Path, default=None,
                   help="continue an R1-APPROVED run dir: script → critique/revise → bind → gates → R2 packet (A9)")
    r.add_argument("--budget-usd", type=float, default=None, help="override the request's run budget")
    r.add_argument("--polish", type=Path, default=None,
                   help="owner's R2 polish JSON (A9): reviewed line/claim/objective edits applied before bind + accepted "
                        "rubric scores; written from the owner's words, never by code")
    r.set_defaults(func=_cmd_run)


__all__ = ["add_parser"]
