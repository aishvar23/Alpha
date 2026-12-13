"""Provider interface (PLAN-authoring §9): fixture (default) / recording / Anthropic (opt-in, A8).

``LLMProvider.complete(stage, prompt_id, prompt_version, model, messages, schema, max_output_tokens) -> Result``.
Fixtures are keyed by SHA-256 of (prompt id, prompt version, model, normalised messages, schema) and stored as
``<fixture_dir>/<key>.json``; in fixture mode a missing fixture is an error naming the key. Every call goes through
the budget guard and the trace. This is the ONLY authoring module allowed to touch the network (AST-checked), and
only ``AnthropicProvider`` does, behind ``ROBOTICS101_AUTHORING_LIVE=1`` + a key + an owner-approved budget.
"""

from __future__ import annotations

import copy
import json
import os
import re
import time
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from robotics101.authoring.schemas import canonical, errors as _schema_errors, sha256_bytes
from robotics101.authoring.trace import Budget, BudgetExceeded, Trace, estimate_tokens, price_call

LIVE_ENV = "ROBOTICS101_AUTHORING_LIVE"
LEDGER_ENV = "ROBOTICS101_AUTHORING_LEDGER"


class MissingFixture(LookupError):
    pass


class ProviderOutputError(ValueError):
    """Malformed / schema-violating model output."""


class LiveDisabled(RuntimeError):
    pass


class ProviderCallError(RuntimeError):
    """A provider call failed after part of it may have been billed (``usage`` carries what to charge)."""

    def __init__(self, message: str, usage: dict | None = None):
        super().__init__(message)
        self.usage = usage or {}


def default_ledger() -> Path:
    from robotics101.authoring import DATA
    return Path(os.environ.get(LEDGER_ENV) or DATA / "ledger.jsonl")


def ledger_month_spent(ledger: Path | None = None, now: datetime | None = None) -> float:
    """USD already recorded in the append-only spend ledger for the current calendar month (UTC)."""
    path = Path(ledger) if ledger else default_ledger()
    if not path.is_file():
        return 0.0
    month = (now or datetime.now(timezone.utc)).strftime("%Y-%m")
    total = 0.0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            if str(rec.get("ts", "")).startswith(month):
                total += float(rec.get("usd", 0.0))
    return round(total, 6)


def _norm_messages(messages: list[dict]) -> list[dict]:
    return [{"role": m["role"], "content": " ".join(str(m["content"]).split())} for m in messages]


def fixture_key(prompt_id: str, prompt_version: str, model: str, messages: list[dict], schema: dict | None,
                tools: list[dict] | None = None) -> str:
    doc = {"promptId": prompt_id, "promptVersion": prompt_version, "model": model,
           "messages": _norm_messages(messages), "schema": schema}
    if tools:                                   # only when used, so tool-less fixture keys never change
        doc["tools"] = tools
    return sha256_bytes(canonical(doc))


@dataclass
class Result:
    output: Any
    key: str
    input_tokens: int
    output_tokens: int
    searches: int
    usd: float
    cache_hit: bool
    pages: dict | None = None                   # url -> {"text", "retrievedAt", "title"} fetched by a server tool


class LLMProvider:
    name = "base"
    free = False                                # True: replayed / hand-written output, never priced ($0)
    repairs = True                              # a schema-invalid reply gets ONE repair retry (ScriptedProvider: no)

    def __init__(self, trace: Trace | None = None, budget: Budget | None = None, ledger: Path | None = None):
        self.trace = trace or Trace()
        self.budget = budget or Budget.from_config()
        self.ledger = Path(ledger) if ledger else None   # append-only spend ledger (live providers only)
        self.run_id: str | None = None

    def _raw(self, key: str, prompt_id: str, model: str, messages: list[dict], schema: dict | None,
             max_output_tokens: int, tools: list[dict] | None = None, effort: str | None = None) -> dict:
        raise NotImplementedError

    def reuses(self, key: str) -> bool:
        return False

    def _record(self, stage, prompt_id, prompt_version, model, key, in_tok, out_tok, searches, cache_hit, t0, error=None):
        """Charge the budget, append the trace record and (live) the ledger — BEFORE any output validation, so a
        billed reply that turns out malformed still counts against the cap."""
        usd = 0.0 if self.free else price_call(model, in_tok, out_tok, searches)
        self.budget.charge(stage, usd)
        rec = self.trace.add(stage=stage, provider=self.name, model=model, promptId=prompt_id,
                             promptVersion=prompt_version, fixtureKey=key, inputTokens=in_tok, outputTokens=out_tok,
                             searches=searches, usd=usd,
                             latencyMs=0.0 if self.free else round((time.monotonic() - t0) * 1000, 1),
                             cacheHit=cache_hit)
        if not self.free and self.ledger is not None:
            self.ledger.parent.mkdir(parents=True, exist_ok=True)
            row = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "runId": self.run_id,
                   "seq": rec["seq"], "stage": stage, "model": model, "promptId": prompt_id,
                   "inputTokens": in_tok, "outputTokens": out_tok, "searches": searches, "usd": usd}
            if error:
                row["error"] = error
            with self.ledger.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
        breach = self.budget.breach()
        if breach:                                # a call that overshoots (worst-case estimate was too low) aborts
            raise BudgetExceeded(f"{stage}: {breach} — run aborted after the call that crossed the cap")
        return usd

    def complete(self, stage: str, prompt_id: str, prompt_version: str, model: str, messages: list[dict],
                 schema: dict | None = None, max_output_tokens: int = 8000, *, tools: list[dict] | None = None,
                 effort: str | None = None, extra_input_tokens: int = 0, searches: int = 0) -> Result:
        """``extra_input_tokens`` / ``searches`` widen the pre-call worst case for server tools (search results and
        fetched pages enter the context, once per tool iteration)."""
        key = fixture_key(prompt_id, prompt_version, model, messages, schema, tools)
        in_tok = sum(estimate_tokens(m["content"]) for m in messages)
        if not self.reuses(key):                  # a call served from a recorded fixture costs nothing: no worst case
            self.budget.check(stage, price_call(model, in_tok + extra_input_tokens, max_output_tokens, searches))
        t0 = time.monotonic()
        try:
            raw = self._raw(key, prompt_id, model, messages, schema, max_output_tokens, tools, effort)
        except ProviderCallError as e:            # billed part of a multi-step call: record it, then fail
            u = e.usage or {}
            self._record(stage, prompt_id, prompt_version, model, key, int(u.get("inputTokens", 0)),
                         int(u.get("outputTokens", 0)), int(u.get("searches", 0)), False, t0, error="provider_error")
            raise
        u = raw.get("usage") or {}
        in_u, out_u, srch = int(u.get("inputTokens", in_tok)), int(u.get("outputTokens", 0)), int(u.get("searches", 0))
        usd = self._record(stage, prompt_id, prompt_version, model, key, in_u, out_u, srch,
                           bool(u.get("cacheHit", self.free)), t0)
        out = raw.get("output")
        if isinstance(out, str):
            out = parse_json_text(out, f"{stage}/{prompt_id}")
        if schema is not None:
            out = drop_null_extras(out, schema)
            errs = _schema_errors_for(schema, out)
            if errs:
                raise ProviderOutputError(f"{stage}/{prompt_id}: output violates its schema: {'; '.join(errs[:5])}")
        return Result(out, key, in_u, out_u, srch, usd, bool(u.get("cacheHit", self.free)), raw.get("pages"))


def drop_null_extras(doc: Any, schema: dict | None) -> Any:
    """Meaning-preserving clean-up before the schema check (A9): a key the schema does not declare whose value is null
    (e.g. a binder's "toBeatNote": null) carries no data, so it is dropped instead of failing the whole reply. Keys with
    a value are never touched (an invented field with content still fails the schema)."""
    if not isinstance(schema, dict):
        return doc
    if isinstance(doc, dict):
        props = schema.get("properties") or {}
        if schema.get("additionalProperties") is False:
            doc = {k: v for k, v in doc.items() if k in props or v is not None}
        return {k: drop_null_extras(v, props.get(k)) for k, v in doc.items()}
    if isinstance(doc, list) and isinstance(schema.get("items"), dict):
        return [drop_null_extras(x, schema["items"]) for x in doc]
    return doc


def parse_json_text(text: str, where: str):
    """Model text → JSON: tolerate a ```json fence or prose around ONE object; anything else is an output error."""
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        a, b = t.find("{"), t.rfind("}")
        if a != -1 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except json.JSONDecodeError as e:
                raise ProviderOutputError(f"{where}: output is not valid JSON ({e.msg} at {e.pos})") from e
        raise ProviderOutputError(f"{where}: output is not valid JSON (no JSON object found)") from None


def _schema_errors_for(schema: dict, doc: Any) -> list[str]:
    if isinstance(schema, dict) and set(schema) == {"contract"}:
        return _schema_errors(schema["contract"], doc)
    from jsonschema import Draft202012Validator
    return [e.message for e in Draft202012Validator(schema).iter_errors(doc)]


class FixtureProvider(LLMProvider):
    """Replays ``<dir>/<key>.json`` = ``{key, promptId, model, output, usage}``. No network, $0."""
    name = "fixture"
    free = True

    def __init__(self, fixture_dir: Path, **kw):
        super().__init__(**kw)
        self.dir = Path(fixture_dir)

    def _raw(self, key, prompt_id, model, messages, schema, max_output_tokens, tools=None, effort=None):
        p = self.dir / f"{key}.json"
        if not p.is_file():
            raise MissingFixture(f"fixture mode: no fixture for {prompt_id} ({model}) — key {key} "
                                 f"(expected {p}); record it in A8 or hand-write it")
        raw = json.loads(p.read_text(encoding="utf-8"))
        side = raw.get("pagesFile")                # page bodies live in a git-ignored sidecar (third-party text)
        if side:
            sp = self.dir / side
            if not sp.is_file():
                raise MissingFixture(f"fixture {key}: page sidecar {side} is missing (not committed; re-record)")
            raw["pages"] = json.loads(sp.read_text(encoding="utf-8"))
        return raw


class ScriptedProvider(LLMProvider):
    """Serves hand-written outputs in call order, ignoring the key: ``outputs`` maps ``(prompt_id, n)`` (the n-th
    call of that prompt, from 0) to an output. Used to (re)build hand-written fixtures and by the A7 malformed-output
    tests to swap one stage's output while the rest of the run replays. No network, $0."""
    name = "scripted"
    free = True
    repairs = False

    def __init__(self, outputs: dict, **kw):
        super().__init__(**kw)
        self.outputs, self.calls = dict(outputs), {}

    def _raw(self, key, prompt_id, model, messages, schema, max_output_tokens, tools=None, effort=None):
        n = self.calls.get(prompt_id, 0)
        self.calls[prompt_id] = n + 1
        if (prompt_id, n) not in self.outputs:
            raise MissingFixture(f"scripted provider: no output for {prompt_id} call #{n} ({model}) — key {key}")
        return {"output": copy.deepcopy(self.outputs[(prompt_id, n)]), "usage": {"inputTokens": 0, "outputTokens": 0}}


class RecordingProvider(LLMProvider):
    """Wraps a real provider and writes every response as a fixture (A8 `record` mode).

    ``reuse=True`` (what ``make_provider("record")`` sets) serves a call whose fixture key is already on disk from that
    fixture — byte-identical request, so no new paid call — and records it as a $0 cache hit. That lets a run resume
    after an abort without paying twice for stages that already completed (the ledger keeps the original spend)."""
    name = "recording"

    def __init__(self, inner: LLMProvider, fixture_dir: Path, reuse: bool = False, **kw):
        super().__init__(trace=inner.trace, budget=inner.budget)
        self.inner, self.dir, self.reuse = inner, Path(fixture_dir), reuse
        self.name = f"recording:{inner.name}"
        self.free = inner.free
        self.repairs = inner.repairs
        self.ledger = inner.ledger
        self.run_id = inner.run_id

    def reuses(self, key: str) -> bool:
        return self.reuse and (self.dir / f"{key}.json").is_file()

    def _raw(self, key, prompt_id, model, messages, schema, max_output_tokens, tools=None, effort=None):
        if self.reuse and (self.dir / f"{key}.json").is_file():
            raw = FixtureProvider(self.dir)._raw(key, prompt_id, model, messages, schema, max_output_tokens)
            raw["usage"] = {"inputTokens": 0, "outputTokens": 0, "searches": 0, "cacheHit": True}
            return raw
        raw = self.inner._raw(key, prompt_id, model, messages, schema, max_output_tokens, tools, effort)
        self.dir.mkdir(parents=True, exist_ok=True)
        doc = {"key": key, "promptId": prompt_id, "model": model, "output": raw.get("output"),
               "usage": raw.get("usage")}
        if raw.get("pages"):                       # third-party page text: sidecar, never committed (.gitignore)
            side = f"{key}.pages.json"
            (self.dir / side).write_bytes(canonical(raw["pages"]))
            doc["pagesFile"] = side
        (self.dir / f"{key}.json").write_bytes(canonical(doc))
        return raw


class AnthropicProvider(LLMProvider):
    """Opt-in paid provider (A8). Refuses unless ROBOTICS101_AUTHORING_LIVE=1 and a key is configured; the key is
    read from the environment or the gitignored .env via python-dotenv and never logged, stored or put in a fixture.

    Messages API notes (verified 2026-12-05, docs.anthropic.com models overview): Opus/Sonnet/Haiku 5.5 reject
    ``temperature``/``top_p``/``top_k`` and manual thinking budgets; thinking is adaptive and counts toward
    ``max_tokens`` — steer it with ``output_config.effort``. Server tools (web_search / web_fetch) run inside the
    request; a ``pause_turn`` stop is continued (bounded). Page text from ``web_fetch`` results is returned as
    ``pages`` so the run can store and verify it."""
    name = "anthropic"
    MAX_CONTINUATIONS = 3

    def __init__(self, client=None, **kw):
        if os.environ.get(LIVE_ENV) != "1":
            raise LiveDisabled(f"paid authoring calls are disabled (set {LIVE_ENV}=1 only after the owner's S1 yes)")
        super().__init__(**kw)
        if client is not None:                    # injected fake in tests (never a real client there)
            self._client = client
            return
        from dotenv import load_dotenv
        load_dotenv(os.environ.get("ROBOTICS101_DOTENV", ".env"))
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise LiveDisabled("ANTHROPIC_API_KEY is not configured")
        self._client = None

    def _raw(self, key, prompt_id, model, messages, schema, max_output_tokens, tools=None, effort=None):
        if self._client is None:                  # pragma: no cover - live only
            import anthropic                      # lazy: optional dependency (pyproject extra "authoring")
            self._client = anthropic.Anthropic(max_retries=0)       # no silent retries: every call is ledgered
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        convo = [{"role": m["role"], "content": m["content"]} for m in messages if m["role"] != "system"]
        kw = {"model": model, "max_tokens": max_output_tokens, "messages": convo}
        if system:
            kw["system"] = system
        if tools:
            kw["tools"] = tools
        if effort:
            kw["output_config"] = {"effort": effort}
        use = {"inputTokens": 0, "outputTokens": 0, "searches": 0, "fetches": 0}
        text, pages = [], {}
        for step in range(self.MAX_CONTINUATIONS + 1):
            try:
                with self._client.messages.stream(**kw) as stream:      # streaming: long writer calls outlive a plain request
                    r = stream.get_final_message()
            except Exception as e:                # noqa: BLE001 - SDK errors: nothing billed unless a step ran
                raise ProviderCallError(f"{type(e).__name__}: {str(e)[:300]}", dict(use)) from None
            u = r.usage
            use["inputTokens"] += (int(u.input_tokens or 0) + int(getattr(u, "cache_read_input_tokens", 0) or 0)
                                   + int(getattr(u, "cache_creation_input_tokens", 0) or 0))
            use["outputTokens"] += int(u.output_tokens or 0)
            stu = getattr(u, "server_tool_use", None)
            if stu is not None:
                use["searches"] += int(getattr(stu, "web_search_requests", 0) or 0)
                use["fetches"] += int(getattr(stu, "web_fetch_requests", 0) or 0)
            for blk in r.content:
                t = getattr(blk, "type", "")
                if t == "text":
                    text.append(blk.text)
                elif t == "web_fetch_tool_result":
                    page = _fetched_page(blk)
                    if page:
                        pages[page.pop("url")] = page
            if getattr(r, "stop_reason", None) == "pause_turn" and step < self.MAX_CONTINUATIONS:
                kw["messages"] = convo + [{"role": "assistant", "content": [b.model_dump(mode="json", exclude_none=True)
                                                                           for b in r.content]}]
                continue
            if getattr(r, "stop_reason", None) in ("max_tokens", "refusal"):
                raise ProviderCallError(f"model stopped with {r.stop_reason}", dict(use))
            break
        out = {"output": "".join(text), "usage": use}
        if pages:
            out["pages"] = pages
        return out


def _fetched_page(blk) -> dict | None:
    """``web_fetch_tool_result`` block -> {url, text, title, retrievedAt}; errors and PDFs/binary are skipped."""
    res = getattr(blk, "content", None)
    if res is None or getattr(res, "type", "") != "web_fetch_result":
        return None
    doc = getattr(res, "content", None)
    src = getattr(doc, "source", None)
    if src is None or getattr(src, "type", "") != "text":
        return None
    return {"url": res.url, "text": src.data, "title": getattr(doc, "title", None) or "",
            "retrievedAt": getattr(res, "retrieved_at", None) or ""}


def make_provider(mode: str, fixture_dir: Path, trace: Trace | None = None, budget: Budget | None = None,
                  ledger: Path | None = None) -> LLMProvider:
    if mode == "fixture":
        return FixtureProvider(fixture_dir, trace=trace, budget=budget)
    live = AnthropicProvider(trace=trace, budget=budget, ledger=ledger or default_ledger())
    return RecordingProvider(live, fixture_dir, reuse=True) if mode == "record" else live


def write_fixture(fixture_dir: Path, prompt_id: str, prompt_version: str, model: str, messages: list[dict],
                  schema: dict | None, output: Any, usage: dict | None = None) -> Path:
    """Hand-written fixture helper (A7)."""
    key = fixture_key(prompt_id, prompt_version, model, messages, schema)
    p = Path(fixture_dir) / f"{key}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(canonical({"key": key, "promptId": prompt_id, "model": model, "output": output,
                             "usage": usage or {"inputTokens": 0, "outputTokens": 0}}))
    return p


__all__ = ["AnthropicProvider", "FixtureProvider", "LIVE_ENV", "LLMProvider", "LiveDisabled", "MissingFixture",
           "ProviderCallError", "ProviderOutputError", "RecordingProvider", "Result", "ScriptedProvider", "default_ledger",
           "drop_null_extras", "fixture_key", "ledger_month_spent", "make_provider", "parse_json_text", "write_fixture"]


def plain_https_get(url: str, url_ok, *, max_bytes: int = 8_000_000, timeout: int = 60,
                    user_agent: str = "robotics101-authoring/0.1 (education project; plain fetch of a named public document)"):
    """The one plain (non-model) network read: https only, every redirect target must also pass ``url_ok``.
    Lives here with the other network code; used by ``fetch.fetch_one`` for named manufacturer documents."""
    import urllib.request

    class _Guard(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if not newurl.startswith("https://") or not url_ok(newurl):
                raise ProviderCallError(f"{url}: redirect to {newurl} refused (not https / not allowlisted)")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    if not url.startswith("https://") or not url_ok(url):
        raise ProviderCallError(f"{url}: https and allowlisted hosts only")
    with urllib.request.build_opener(_Guard).open(urllib.request.Request(url, headers={"User-Agent": user_agent}),
                                                   timeout=timeout) as r:
        data = r.read(max_bytes + 1)
        ctype = r.headers.get("Content-Type", "")
    if len(data) > max_bytes:
        raise ProviderCallError(f"{url}: larger than {max_bytes} bytes")
    return data, ctype
