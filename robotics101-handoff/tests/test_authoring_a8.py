"""A8 (live authoring run, owner-approved $15 hard cap): everything here is OFFLINE — a fake Anthropic client stands in
for the network, so these tests spend $0 and prove the guard, the request shape and the R1 stop."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from robotics101.authoring import handwritten_ep001 as H
from robotics101.authoring import llm as L
from robotics101.authoring.config import prices
from robotics101.authoring.pipeline import AuthoringError, research_tools, research_worst_case, run
from robotics101.authoring.trace import Budget, BudgetExceeded, Trace

ROOT = Path(__file__).resolve().parents[1]


class Blk(SimpleNamespace):
    def model_dump(self, **_):
        return {"type": self.type}


def reply(text="{}", *, inp=100, out=100, stop="end_turn", searches=0, fetches=0, extra=()):
    u = SimpleNamespace(input_tokens=inp, output_tokens=out, cache_read_input_tokens=0, cache_creation_input_tokens=0,
                        server_tool_use=SimpleNamespace(web_search_requests=searches, web_fetch_requests=fetches))
    return SimpleNamespace(content=[*extra, Blk(type="text", text=text)], usage=u, stop_reason=stop)


class FakeClient:
    """Records every request; replies come from a list or a function of the request kwargs."""

    def __init__(self, replies):
        self.replies, self.requests = replies, []
        self.messages = SimpleNamespace(stream=self._stream)          # the live provider streams (A9)

    def _stream(self, **kw):
        client = self

        class _Ctx:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def get_final_message(self): return client._create(**kw)
        return _Ctx()

    def _create(self, **kw):
        self.requests.append(kw)
        r = self.replies(kw) if callable(self.replies) else self.replies[len(self.requests) - 1]
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture(autouse=True)
def live_env(monkeypatch):
    monkeypatch.setenv(L.LIVE_ENV, "1")
    monkeypatch.delenv("ROBOTICS101_AUTHORING_MAX_USD_MONTH", raising=False)


def provider(client, tmp_path, **bkw):
    trace = Trace(tmp_path / "trace.jsonl")
    budget = Budget.from_config(**{"run_usd": 8.0, **bkw})
    return L.AnthropicProvider(client=client, trace=trace, budget=budget, ledger=tmp_path / "ledger.jsonl")


MSG = [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]


# ------------------------------------------------------------------ prices + gate
def test_prices_are_verified_with_url_and_date():
    p = prices()
    assert p["verified"] is True and p["verifiedOn"] == "2026-12-05"
    assert p["source"].startswith("https://docs.anthropic.com/") and "pricing" in p["source"]
    assert set(p["models"]) >= {"claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"}
    assert p["models"]["claude-opus-5-5"]["output"] == 20.0 and p["searchPer1000"] == 10.0


def test_live_provider_refuses_without_the_env_flag(monkeypatch, tmp_path):
    monkeypatch.delenv(L.LIVE_ENV)
    with pytest.raises(L.LiveDisabled):
        L.AnthropicProvider(client=FakeClient([]))


# ------------------------------------------------------------------ the cap aborts the run
def test_pre_call_check_aborts_before_any_request(tmp_path):
    c = FakeClient([reply()])
    p = provider(c, tmp_path, run_usd=0.01)                   # an Opus call with 8000 max output costs > $0.16
    with pytest.raises(BudgetExceeded):
        p.complete("plan", "plan", "1", "claude-opus-5-5", MSG, None, 8000)
    assert c.requests == [] and not (tmp_path / "ledger.jsonl").exists()


def test_post_call_overshoot_aborts_and_is_still_ledgered(tmp_path):
    big = reply(inp=3_000_000, out=500_000)                   # far more than the estimate allowed: $16
    c = FakeClient([big])
    p = provider(c, tmp_path, run_usd=50.0, month_spent=0.0)
    p.budget.stage_caps = {}                                  # only the run/month caps matter here
    p.budget.month_usd = 15.0
    with pytest.raises(BudgetExceeded, match="after the call that crossed the cap"):
        p.complete("research", "research", "1", "claude-opus-5-5", MSG, None, 100)
    rows = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["usd"] == pytest.approx(22.0) and p.trace.usd == pytest.approx(22.0)


def test_month_cap_counts_the_persistent_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBOTICS101_AUTHORING_MAX_USD_MONTH", "15")
    from datetime import datetime, timezone
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "usd": 14.95}) + "\n"
                      + json.dumps({"ts": "2020-01-01T00:00:00+00:00", "usd": 99.0}) + "\n")   # old month ignored
    assert L.ledger_month_spent(ledger) == pytest.approx(14.95)
    c = FakeClient([reply(json.dumps(H.curriculum()))])
    prov = L.AnthropicProvider(client=c)
    with pytest.raises(BudgetExceeded, match="monthly"):
        run(H.REQUEST, out_root=tmp_path / "out", fixture_dir=tmp_path, mode="record", provider=prov,
            allowlist=yaml.safe_load(H.ALLOWLIST.read_text()), ledger=ledger)
    assert c.requests == []                                   # aborted BEFORE the first paid call


def test_billed_but_malformed_reply_is_still_charged(tmp_path):
    c = FakeClient([reply("not json at all", inp=1000, out=500)])
    p = provider(c, tmp_path)
    with pytest.raises(L.ProviderOutputError):
        p.complete("plan", "plan", "1", "claude-sonnet-5-5", MSG, {"type": "object"}, 1000)
    assert p.trace.usd > 0 and len(p.trace.records) == 1
    assert len((tmp_path / "ledger.jsonl").read_text().splitlines()) == 1


def test_failed_multi_step_call_charges_what_ran(tmp_path):
    c = FakeClient([reply(stop="pause_turn", inp=5000, out=100), RuntimeError("boom")])
    p = provider(c, tmp_path)
    with pytest.raises(L.ProviderCallError):
        p.complete("research", "research", "1", "claude-sonnet-5-5", MSG, None, 1000)
    assert p.trace.records[0]["inputTokens"] == 5000 and p.trace.usd > 0


# ------------------------------------------------------------------ request shape
def test_request_has_no_sampling_params_and_sets_effort(tmp_path):
    c = FakeClient([reply('{"ok": true}')])
    p = provider(c, tmp_path)
    r = p.complete("plan", "plan", "1", "claude-opus-5-5", MSG, None, 2000, effort="medium")
    kw = c.requests[0]
    assert r.output == {"ok": True} and kw["model"] == "claude-opus-5-5" and kw["output_config"] == {"effort": "medium"}
    assert not {"temperature", "top_p", "top_k", "thinking"} & set(kw)
    assert kw["system"] == "sys" and kw["messages"] == [{"role": "user", "content": "hi"}]


def test_json_fence_is_stripped():
    assert L.parse_json_text('Here:\n```json\n{"a": 1}\n```', "x") == {"a": 1}
    assert L.parse_json_text('ok {"a": [1]} done', "x") == {"a": [1]}
    with pytest.raises(L.ProviderOutputError):
        L.parse_json_text("nothing", "x")


def test_pause_turn_is_continued_and_pages_are_collected(tmp_path):
    page = Blk(type="web_fetch_tool_result", content=SimpleNamespace(
        type="web_fetch_result", url="https://www.nasa.gov/x", retrieved_at="2026-12-05T10:00:00Z",
        content=SimpleNamespace(title="T", source=SimpleNamespace(type="text", data="page body"))))
    err = Blk(type="web_fetch_tool_result", content=SimpleNamespace(type="web_fetch_tool_error", error_code="x"))
    c = FakeClient([reply("", stop="pause_turn", inp=1000, out=50, searches=1, extra=[err]),
                    reply('{"done": true}', inp=2000, out=60, fetches=1, extra=[page])])
    p = provider(c, tmp_path)
    r = p.complete("research", "research", "1", "claude-sonnet-5-5", MSG, None, 2000,
                   tools=[{"type": "web_search_20250305", "name": "web_search"}])
    assert len(c.requests) == 2 and c.requests[1]["messages"][-1]["role"] == "assistant"
    assert r.output == {"done": True} and r.input_tokens == 3000 and r.output_tokens == 110 and r.searches == 1
    assert r.pages == {"https://www.nasa.gov/x": {"text": "page body", "title": "T",
                                                   "retrievedAt": "2026-12-05T10:00:00Z"}}


def test_research_tools_are_allowlisted_capped_and_worst_case_fits_the_stage_cap():
    from robotics101.authoring import independence as I
    from robotics101.authoring.config import config
    cfg = config()
    tools = research_tools(I.allowlist(), cfg["live"])
    assert {t["name"] for t in tools} == {"web_search", "web_fetch"}
    for t in tools:
        assert "wikipedia.org" not in t["allowed_domains"] and "medium.com" not in t["allowed_domains"]
        assert "jpl.nasa.gov" not in t["allowed_domains"] and "nasa.gov" in t["allowed_domains"]   # parent covers it
        assert t["max_uses"] <= 8
    extra, n = research_worst_case(cfg["live"])
    worst = L.price_call(cfg["roles"]["research"], 4000 + extra, cfg["live"]["maxOutputTokens"]["research"], n)
    assert worst <= cfg["budget"]["stageCapsUsd"]["research"]


# ------------------------------------------------------------------ whole live path, fake client, stop at R1
def _stage_reply(outputs, golden_pages):
    first = {"You plan one": "plan", "Answer the research": "research", "Turn the fetched": "extract",
             "Write the beat outline": "outline", "You are cross-checking": "consolidate"}

    def f(kw):
        text = kw["messages"][-1]["content"]
        stage = next((v for k, v in first.items() if text.startswith(k)), None)
        assert stage, f"the live run asked for a stage beyond R1: {text[:60]!r}"
        extra = []
        if stage == "research":
            assert kw["tools"] and kw["output_config"]["effort"] == "medium"
            extra = [Blk(type="web_fetch_tool_result", content=SimpleNamespace(
                type="web_fetch_result", url=u, retrieved_at="2026-12-05T10:00:00Z",
                content=SimpleNamespace(title="t", source=SimpleNamespace(type="text", data=t))))
                for u, t in golden_pages.items()]
        else:
            assert "tools" not in kw
        assert "Output contract (JSON Schema)" in text
        out = outputs[(stage, 0)] if stage != "consolidate" else {"supports": [], "merges": [], "newClaims": []}
        return reply(json.dumps(out), inp=4000, out=1500, searches=3 if stage == "research" else 0,
                     extra=extra)
    return f


def test_live_run_stops_at_r1_with_a_fake_client(tmp_path):
    allow = yaml.safe_load(H.ALLOWLIST.read_text())
    gold = {s["url"]: (H.GOLDEN_DIR / s["textFile"]).read_text()
            for s in json.loads((H.GOLDEN_DIR / "sources.json").read_text())["sources"]}
    c = FakeClient(_stage_reply(H.outputs(), gold))
    ledger = tmp_path / "ledger.jsonl"
    fx = tmp_path / "fx"
    fx.mkdir()
    prov = L.RecordingProvider(L.AnthropicProvider(client=c, ledger=ledger), fx)
    res = run(H.REQUEST, out_root=tmp_path / "out", fixture_dir=fx, mode="record", provider=prov, allowlist=allow,
              stop_after="R1", ledger=ledger)
    d = res.run_dir
    assert res.spec_path is None and res.calls == 5 == len(c.requests)
    assert (d / "review" / "R1.json").is_file() and (d / "outline.json").is_file() and (d / "facts.json").is_file()
    for absent in ("episode.source.json", "authoring_report.json", "screenplay.md", "line_claims.json"):
        assert not (d / absent).exists(), absent
    assert not (d / "review" / "R2.json").exists()
    assert len(ledger.read_text().splitlines()) == 5 and res.usd == pytest.approx(
        sum(json.loads(x)["usd"] for x in ledger.read_text().splitlines()))
    run_json = json.loads((d / "run.json").read_text())
    assert run_json["stoppedAfter"] == "R1" and run_json["review"]["R1"]["status"] == "awaiting owner"
    # recorded fixtures: model output only; page bodies sit in git-ignored sidecars
    keyed = [p for p in fx.glob("*.json") if len(p.stem) == 64]
    assert len(keyed) == 5 and len(list(fx.glob("*.pages.json"))) == 1
    assert not any("pages" in json.loads(p.read_text()) for p in keyed)
    # and they replay offline, byte for byte, with no client
    again = run(H.REQUEST, out_root=tmp_path / "out2", fixture_dir=fx, mode="fixture",
                allowlist=allow, stop_after="R1")
    assert again.usd == 0 and (again.run_dir / "outline.json").read_bytes() == (d / "outline.json").read_bytes()


def test_unfetched_source_is_dropped_with_a_reason(tmp_path):
    allow = yaml.safe_load(H.ALLOWLIST.read_text())
    gold = {s["url"]: (H.GOLDEN_DIR / s["textFile"]).read_text()
            for s in json.loads((H.GOLDEN_DIR / "sources.json").read_text())["sources"]}
    urls = sorted(gold)
    fetched = {u: gold[u] for u in urls[1:]}                  # the model cites a page the tool never fetched
    c = FakeClient(_stage_reply(H.outputs(), fetched))
    prov = L.AnthropicProvider(client=c, ledger=tmp_path / "l.jsonl")
    res = run(H.REQUEST, out_root=tmp_path / "o", fixture_dir=tmp_path / "fx", mode="live", provider=prov,
              allowlist=allow, stop_after="R1", ledger=tmp_path / "l.jsonl")
    why = json.loads((res.run_dir / "run.json").read_text())["droppedReasons"]
    assert urls[0] in why and "not fetched" in why[urls[0]]


# ------------------------------------------------------------------ secrets hygiene
SECRET = re.compile(r"sk-ant|x-api-key|authorization\s*[:=]|bearer\s+[a-z0-9]|ANTHROPIC_API_KEY|api[_-]?key\s*[:=]", re.I)


def test_no_key_material_in_fixtures_goldens_or_ledger():
    roots = [ROOT / "tests" / "fixtures" / "authoring", ROOT / "tests" / "golden" / "authoring",
             ROOT / "authoring"]
    hits = [str(p) for r in roots for p in r.rglob("*") if p.is_file() and SECRET.search(p.read_text(errors="ignore"))]
    assert hits == []


def test_page_sidecars_are_gitignored():
    assert "tests/fixtures/authoring/**/*.pages.json" in (ROOT / ".gitignore").read_text()


def test_record_mode_reuses_an_existing_fixture_without_a_paid_call(tmp_path):
    fx = tmp_path / "fx"
    c1 = FakeClient([reply('{"ok": true}', inp=1000, out=200)])
    first = L.RecordingProvider(provider(c1, tmp_path), fx, reuse=True)
    a = first.complete("plan", "plan", "1", "claude-opus-5-5", MSG, None, 2000)
    c2 = FakeClient([])                                        # a second client must never be called
    second = L.RecordingProvider(L.AnthropicProvider(client=c2, ledger=tmp_path / "ledger.jsonl",
                                                     trace=Trace(tmp_path / "t2.jsonl"), budget=Budget.from_config(8.0)),
                                 fx, reuse=True)
    b = second.complete("plan", "plan", "1", "claude-opus-5-5", MSG, None, 2000)
    assert c2.requests == [] and b.output == a.output and b.usd == 0 and b.cache_hit
    assert len((tmp_path / "ledger.jsonl").read_text().splitlines()) == 2        # a $0 row, the original spend kept


def test_plain_http_source_is_dropped_then_unverified_claims_may_not_be_taught(tmp_path):
    """The http page is dropped (https only), its claims lose their second publisher, and a live outline that still
    cites them gets exactly one rewrite request and then aborts the run (no teaching on single-source claims)."""
    allow = yaml.safe_load(H.ALLOWLIST.read_text())
    gold = {s["url"]: (H.GOLDEN_DIR / s["textFile"]).read_text()
            for s in json.loads((H.GOLDEN_DIR / "sources.json").read_text())["sources"]}
    outs = H.outputs()
    first = outs[("research", 0)]["sources"][0]
    http = first["url"].replace("https://", "http://", 1)
    outs[("research", 0)]["sources"][0] = {**first, "url": http}
    c = FakeClient(_stage_reply(outs, {**{u: t for u, t in gold.items() if u != first["url"]}, http: gold[first["url"]]}))
    prov = L.AnthropicProvider(client=c, ledger=tmp_path / "l.jsonl")
    with pytest.raises(AuthoringError, match="not verified"):
        run(H.REQUEST, out_root=tmp_path / "o", fixture_dir=tmp_path / "fx", mode="live", provider=prov,
            allowlist=allow, stop_after="R1", ledger=tmp_path / "l.jsonl")
    outline_calls = [r for r in c.requests if r["messages"][-1]["content"].startswith("Write the beat outline")]
    assert len(outline_calls) == 2 and "without a verified" in outline_calls[1]["messages"][-1]["content"]



EP2 = ROOT / "tests" / "fixtures" / "authoring" / "distance_with_light"


@pytest.mark.skipif(len([p for p in EP2.glob("*.json") if len(p.stem) == 64]) < 5 or not list(EP2.glob("*.pages.json")),
                    reason="ep-002 recorded fixtures are local-only (third-party excerpts); record them with the A8 run")
def test_ep002_live_recording_replays_offline_to_r1(tmp_path):
    req = {**json.loads((EP2 / "request.json").read_text()), "budgetUsd": 3.0}   # replay still pre-checks the research worst case
    try:
        a = run(req, out_root=tmp_path / "a", fixture_dir=EP2, mode="fixture", stop_after="R1")
    except L.MissingFixture as e:                  # local recordings predate the consolidate stage
        pytest.skip(f"local ep-002 recording is incomplete: {str(e)[:80]}")
    b = run(req, out_root=tmp_path / "b", fixture_dir=EP2, mode="fixture", stop_after="R1")
    assert a.usd == 0 and a.calls == 5 and a.spec_path is None
    assert (a.run_dir / "outline.json").read_bytes() == (b.run_dir / "outline.json").read_bytes()
    assert (a.run_dir / "review" / "R1.json").is_file() and not (a.run_dir / "review" / "R2.json").exists()


def test_broadened_allowlist_is_https_domains_with_valid_tiers():
    from robotics101.authoring import independence as I
    allow = I.allowlist()
    for dom, info in allow["domains"].items():
        assert re.fullmatch(r"[a-z0-9.-]+\.[a-z]+", dom) and "/" not in dom and info["tier"] in "ABCD" and info["group"]
    for added in ("st.com", "ti.com", "adafruit.com", "learn.sparkfun.com", "pololu.com", "global.sharp", "noaa.gov",
                  "mit.edu", "vishay.com"):
        assert added in allow["domains"]
    # Sharp's two domains share one publisher group, so they can never count as two independent sources
    assert allow["domains"]["global.sharp"]["group"] == allow["domains"]["sharpsde.com"]["group"]
    assert I.domain_info("https://learn.adafruit.com/x", allow)["group"] == "Adafruit"
    assert I.domain_info("https://www.reddit.com/x", allow) is None


def test_fetched_but_uncited_pages_become_sources():
    from robotics101.authoring import independence as I
    from robotics101.authoring.pipeline import uncited_pages
    allow = I.allowlist()
    fetched = {"https://www.pololu.com/product/136": {"text": "a"}, "https://www.st.com/x": {"text": "b"},
               "http://www.cs.cmu.edu/x": {"text": "c"}, "https://www.reddit.com/r": {"text": "d"}}
    got = uncited_pages(fetched, ["https://www.pololu.com/product/136/"], allow, I.domain_info)
    assert [u for u, _, _ in got] == ["https://www.st.com/x"] and got[0][2]["group"] == "STMicroelectronics"


def test_prompt_values_containing_braces_are_not_re_scanned():
    from robotics101.authoring import prompts as PR
    out = PR.render("extract", sources=[{"text": "menu {{level_1.title}} and {{concepts}}"}], concepts=["c"], questions=[])
    assert "{{level_1.title}}" in out and "{{concepts}}" in out        # literal page text survives untouched
    with pytest.raises(KeyError, match="unfilled"):
        PR.render("extract", sources=[])


# ------------------------------------------------------------------ A8c: independence, consolidation, plain fetch
def _src(sid, url, group, tier="C"):
    return {"sourceId": sid, "url": url, "title": sid, "publisher": group, "publisherGroup": group, "tier": tier,
            "retrievedAt": "t", "contentSha256": "0" * 64, "textFile": f"pages/{sid}.txt", "outboundLinks": [],
            "references": []}


def _verify(supports):
    from robotics101.authoring import independence as I
    srcs = {"sources": [_src("s-01", "https://www.pololu.com/product/2490", "Pololu"),
                        _src("s-02", "https://www.adafruit.com/product/3317", "Adafruit"),
                        _src("s-03", "https://www.st.com/resource/en/datasheet/vl53l0x.pdf", "STMicroelectronics"),
                        _src("s-04", "https://www.ti.com/lit/wp/sloa190b/sloa190b.pdf", "Texas Instruments")]}
    texts = {"s-01": "The VL53L0X VL53L0X board measures distance with pulses of light. It has a small chip.",
             "s-02": "Adafruit sells the VL53L0X breakout. The VL53L0X time of flight sensor reaches two metres.",
             "s-03": "Pulses of infrared are emitted and reflected back by the target to the detector array.",
             "s-04": "A modulated light source lights the scene and the camera watches the reflected light."}
    claim = {"claimId": "c-01", "text": "t", "kidText": "k", "kind": "mechanism", "concept": "x", "status": "unverified",
             "support": [{"sourceId": sid, "excerpt": ex} for sid, ex in supports]}
    facts, problems = I.verify_claims({"claims": [claim]}, srcs, texts, I.allowlist())
    return facts["claims"][0]["status"], problems


def test_two_retailer_pages_for_the_same_chip_are_one_source_family():
    from robotics101.authoring import independence as I
    a = _src("s-01", "https://www.pololu.com/product/2490", "Pololu")
    b = _src("s-02", "https://www.adafruit.com/product/3317", "Adafruit")
    t1 = "VL53L0X VL53L0X pulses of light"
    t2 = "VL53L0X VL53L0X time of flight sensor"
    ev = I.pair_independence(a, b, t1, t2, I.allowlist())
    assert ev["independent"] is False and "same source family" in " ".join(ev["reasons"]) and "VL53L0X" in ev["reasons"][0]
    # a retailer pair for DIFFERENT chips is not one family; a maker's own document is independent of a shop page
    assert I.pair_independence(a, b, t1, "GP2Y0A21YK0F GP2Y0A21YK0F other words here", I.allowlist())["independent"]
    st = _src("s-03", "https://www.st.com/resource/en/datasheet/vl53l0x.pdf", "STMicroelectronics")
    assert I.pair_independence(a, st, t1, "VL53L0X VL53L0X pulses emitted reflected", I.allowlist())["independent"]
    # learn.* guides of a retailer domain are tutorials, not shop pages
    guide = _src("s-05", "https://learn.sparkfun.com/tutorials/x", "SparkFun")
    assert not I.is_retailer_page(guide["url"], I.domain_info(guide["url"], I.allowlist()))


def test_retailer_pair_alone_is_not_verified_but_with_a_maker_document_it_is():
    two_shops = [("s-01", "VL53L0X board measures distance with pulses of light"),
                 ("s-02", "VL53L0X time of flight sensor reaches two metres")]
    assert _verify(two_shops)[0] == "single_source"                       # c-07 / c-13 style: shops only
    maker = ("s-03", "Pulses of infrared are emitted and reflected back by the target")
    assert _verify([two_shops[0], maker])[0] == "verified"                # shop + maker: two families
    assert _verify([maker, ("s-04", "the camera watches the reflected light")])[0] == "verified"   # ST + TI


def test_consolidation_adds_only_verbatim_supports_merges_and_rejects_the_rest():
    from robotics101.authoring.pipeline import apply_consolidation, consolidate_schema
    from robotics101.authoring.schemas import errors  # noqa: F401  (schema is plain JSON Schema)
    texts = {"s-01": "Light goes out and bounces back.", "s-02": "The beam reflects off the object and returns.",
             "s-03": "Distance comes from how long the pulse takes."}
    cl = lambda i, ids: {"claimId": i, "text": i, "kidText": i, "kind": "mechanism", "concept": "x", "status": "unverified",
                         "support": [{"sourceId": s, "excerpt": texts[s]} for s in ids]}
    facts = {"claims": [cl("c-01", ["s-01"]), cl("c-02", ["s-02"]), cl("c-03", ["s-03"])]}
    cons = {"supports": [{"claimId": "c-01", "sourceId": "s-02", "excerpt": "The beam reflects off the object"},
                         {"claimId": "c-01", "sourceId": "s-03", "excerpt": "an invented sentence not on the page"},
                         {"claimId": "c-09", "sourceId": "s-03", "excerpt": "how long the pulse takes"}],
            "merges": [{"keep": "c-01", "drop": ["c-02"]}, {"keep": "c-77", "drop": ["c-03"]}],
            "newClaims": [{"text": "n", "kidText": "n", "kind": "number", "concept": "x",
                           "support": [{"sourceId": "s-03", "excerpt": "Distance comes from how long"}]},
                          {"text": "bad", "kidText": "b", "kind": "number", "concept": "x",
                           "support": [{"sourceId": "s-03", "excerpt": "not in the page at all"}]}]}
    out, log = apply_consolidation(facts, cons, texts, {"x"})
    ids = [c["claimId"] for c in out["claims"]]
    assert ids == ["c-01", "c-03", "c-04"]                                 # c-02 merged into c-01, c-04 is new
    assert {x["sourceId"] for x in out["claims"][0]["support"]} == {"s-01", "s-02"}
    assert len(log["addedSupports"]) == 1 and len(log["rejectedSupports"]) == 2
    assert len(log["merges"]) == 1 and len(log["rejectedMerges"]) == 1
    assert len(log["newClaims"]) == 1 and len(log["rejectedNewClaims"]) == 1
    assert out["claims"][2]["status"] == "unverified"                       # verify decides, never the model
    assert consolidate_schema()["required"] == ["supports", "merges", "newClaims"]


def test_a_reused_fixture_skips_the_worst_case_pre_check(tmp_path):
    fx = tmp_path / "fx"
    c1 = FakeClient([reply('{"ok": true}', inp=1000, out=200)])
    L.RecordingProvider(provider(c1, tmp_path), fx, reuse=True).complete("plan", "plan", "1", "claude-opus-5-5", MSG, None, 2000)
    tiny = Budget.from_config(0.0001)                                      # a worst case of 2000 output tokens cannot fit
    prov = L.RecordingProvider(L.AnthropicProvider(client=FakeClient([]), ledger=tmp_path / "ledger.jsonl",
                                                   trace=Trace(tmp_path / "t3.jsonl"), budget=tiny), fx, reuse=True)
    assert prov.complete("plan", "plan", "1", "claude-opus-5-5", MSG, None, 2000).usd == 0
    with pytest.raises(BudgetExceeded):                                     # a NEW call is still refused before any request
        prov.complete("plan", "plan", "2", "claude-opus-5-5", MSG, None, 2000)


def test_plain_fetch_is_https_allowlisted_and_text_only(tmp_path):
    from robotics101.authoring import fetch as F
    with pytest.raises(F.FetchError, match="https only"):
        F.fetch_one("http://www.st.com/resource/en/datasheet/vl53l0x.pdf")
    with pytest.raises(F.FetchError, match="blocked or not on the source allowlist"):
        F.fetch_one("https://www.reddit.com/r/robotics")
    text, title = F.html_to_text("<html><title>T</title><nav>menu</nav><script>x=1</script><p>Light bounces.</p></html>")
    assert text == "Light bounces." and title == "T"


# ------------------------------------------------------------------ A9: continue from an owner-approved R1
def _approve(run_dir, who="test-owner"):
    """A TEST stand-in for the owner's approval record (code in src/ never writes one)."""
    from robotics101.authoring.review import approval_path, packet, packet_sha256
    from robotics101.authoring.schemas import write_artifact
    write_artifact(approval_path(run_dir, "R1"), {"point": "R1", "approvedSha256": packet_sha256(packet(run_dir, "R1")),
                                                  "reviewer": who, "decision": "approved", "timestamp": "t"}, "review_approval")


def test_resume_requires_an_approved_unchanged_r1_and_continues_to_r2(tmp_path):
    import shutil
    allow = yaml.safe_load(H.ALLOWLIST.read_text())
    r1 = run(H.REQUEST, out_root=tmp_path / "o", fixture_dir=H.FIXTURE_DIR, allowlist=allow, stop_after="R1")
    with pytest.raises(AuthoringError, match="R1 must be approved"):
        run(H.REQUEST, out_root=tmp_path / "x", fixture_dir=H.FIXTURE_DIR, allowlist=allow, resume_from=r1.run_dir)
    _approve(r1.run_dir)
    res = run(H.REQUEST, out_root=tmp_path / "x", fixture_dir=H.FIXTURE_DIR, allowlist=allow, resume_from=r1.run_dir)
    assert res.run_dir == r1.run_dir and (r1.run_dir / "review" / "R2.json").is_file()
    assert not (r1.run_dir / "review" / "R2.approval.json").exists()          # R2 is never approved by code
    assert (r1.run_dir / "run.r1.json").is_file() and (r1.run_dir / "trace.r2.jsonl").is_file()
    assert json.loads((r1.run_dir / "run.json").read_text())["review"]["R1"]["status"] == "approved (owner)"
    assert res.report["status"] == "pass"
    # an edit after approval voids it
    (r1.run_dir / "outline.json").write_bytes((r1.run_dir / "outline.json").read_bytes() + b" ")
    with pytest.raises(AuthoringError, match="sha_mismatch"):
        run(H.REQUEST, out_root=tmp_path / "x", fixture_dir=H.FIXTURE_DIR, allowlist=allow, resume_from=r1.run_dir)
    shutil.rmtree(tmp_path / "x", ignore_errors=True)
