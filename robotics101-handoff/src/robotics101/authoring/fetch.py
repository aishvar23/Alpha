"""Plain, free page fetch for a handful of NAMED urls (A8c): https only, allowlisted hosts only, size-capped, no search.

Used to add specific manufacturer documents (an app note, a datasheet) to a run without a paid web-search loop.
HTML becomes text via the stdlib parser; PDFs go through ``pdftotext``. Output is a local ``extra_pages.json``
(url -> {text, title, retrievedAt}) beside the fixtures — third-party text, git-ignored, never committed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from robotics101.authoring import independence as I

UA = "robotics101-authoring/0.1 (education project; plain fetch of a named public document)"
MAX_BYTES = 8_000_000
MAX_CHARS = 40_000                       # ~10k tokens per document keeps the model passes cheap


class FetchError(RuntimeError):
    pass


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form"}

    def __init__(self):
        super().__init__()
        self.out, self.skip, self.title, self._in_title = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.out.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    p = _Text()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.out))
    return re.sub(r"\n\s*\n+", "\n", text).strip(), p.title.strip()


def fetch_one(url: str, allow: dict | None = None, max_chars: int = MAX_CHARS) -> dict:
    allow = allow or I.allowlist()
    if not url.startswith("https://"):
        raise FetchError(f"{url}: https only")
    if I.domain_info(url, allow) is None:
        raise FetchError(f"{url}: host is blocked or not on the source allowlist")

    class _Guard(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if not newurl.startswith("https://") or I.domain_info(newurl, allow) is None:
                raise FetchError(f"{url}: redirect to {newurl} refused (not https / not allowlisted)")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(_Guard)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
        ctype = r.headers.get("Content-Type", "")
    if len(data) > MAX_BYTES:
        raise FetchError(f"{url}: larger than {MAX_BYTES} bytes")
    if data[:5] == b"%PDF-" or "pdf" in ctype:
        if not shutil.which("pdftotext"):
            raise FetchError("pdftotext (poppler-utils) is required for PDFs")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "d.pdf").write_bytes(data)
            res = subprocess.run(["pdftotext", str(Path(td) / "d.pdf"), "-"], capture_output=True, text=True)
        text, title = res.stdout, url.rsplit("/", 1)[-1]
        title = (re.search(r"^(.{8,120})$", text, re.M) or [None, title])[1].strip() if text.strip() else title
    else:
        text, title = html_to_text(data.decode("utf-8", "replace"))
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = text.strip()
    if len(text) < 500:
        raise FetchError(f"{url}: no usable text (image-only PDF or script-rendered page): {len(text)} chars")
    return {"text": text[:max_chars], "title": title or url, "retrievedAt":
            datetime.now(timezone.utc).isoformat(timespec="seconds"), "truncated": len(text) > max_chars,
            "chars": len(text)}


def fetch_extra(urls: list[str], out: Path, allow: dict | None = None) -> dict:
    out = Path(out)
    got = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    for u in urls:
        got[u] = fetch_one(u, allow)
    out.write_text(json.dumps(got, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return got


__all__ = ["FetchError", "fetch_extra", "fetch_one", "html_to_text"]
