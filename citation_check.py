"""
CitationCheck specialist: verify whether cited sources actually support a claim.

Deterministic, no LLM key required. For each source URL in the user's message
it fetches the page, extracts readable text, and scores how well the claim is
supported: content-word coverage, key numbers/dates presence, and negation
mismatch. Returns a verdict plus the best evidence sentences per source, and
counts independent corroborating domains (origin + >=1 independent source is
the bar for "supported", mirroring professional citation-checking practice).
"""

from __future__ import annotations

import html
import re
import time
import urllib.request
from urllib.parse import urlparse

_URL_RE = re.compile(r"https?://[^\s<>\]\)\"']+")
_WORD_RE = re.compile(r"[a-z0-9][a-z0-9\-']*")
_NUMBER_RE = re.compile(r"\b\d[\d,\.]*%?\b")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")

_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "by", "at", "from", "as", "is", "are", "was", "were", "be", "been",
    "that", "this", "it", "its", "has", "have", "had", "will", "would",
    "can", "could", "should", "may", "might", "than", "then", "into",
    "over", "under", "after", "before", "about", "between", "through",
    "during", "per", "via", "also", "more", "most", "other", "some",
    "such", "only", "own", "same", "so", "too", "very", "just", "if",
    "but", "not", "no", "yes", "do", "does", "did", "done", "i", "you",
    "he", "she", "we", "they", "them", "his", "her", "their", "our",
    "my", "your", "me", "him", "us", "what", "which", "who", "whom",
    "when", "where", "why", "how", "all", "any", "both", "each", "few",
    "many", "much", "one", "two", "first", "new", "said", "says", "say",
    "according", "reported", "reports", "claim", "claims", "check",
    "verify", "source", "sources", "cite", "cited", "citation",
}

_NEGATIONS = {"not", "no", "never", "none", "neither", "nor", "without",
              "failed", "fails", "denied", "denies", "refuted", "false",
              "incorrect", "untrue", "debunked"}

_MAX_SOURCES = 4
_FETCH_TIMEOUT = 6.0
_MAX_BYTES = 600_000


def _content_words(text: str) -> list[str]:
    return [w for w in _WORD_RE.findall(text.lower())
            if len(w) > 2 and w not in _STOPWORDS]


def _fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; CitationCheck/1.0)",
        "Accept": "text/html,text/plain,*/*",
    })
    with urllib.request.urlopen(req, timeout=_FETCH_TIMEOUT) as resp:
        raw = resp.read(_MAX_BYTES)
        charset = resp.headers.get_content_charset() or "utf-8"
    text = raw.decode(charset, errors="replace")
    if "<" in text and ">" in text:
        text = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", text)
        text = re.sub(r"(?s)<[^>]+>", " ", text)
        text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _best_evidence(claim_words: set[str], text: str, limit: int = 2) -> list[str]:
    sentences = [s.strip() for s in _SENTENCE_RE.split(text)
                 if 40 <= len(s.strip()) <= 400]
    scored = []
    for sent in sentences:
        words = set(_content_words(sent))
        if not words:
            continue
        overlap = len(claim_words & words)
        if overlap >= 2:
            scored.append((overlap / max(len(claim_words), 1), sent))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [sent for _, sent in scored[:limit]]


def _score_source(claim: str, claim_words: set[str], text: str) -> dict:
    source_words = set(_content_words(text))
    coverage = (len(claim_words & source_words) / len(claim_words)
                if claim_words else 0.0)
    claim_numbers = set(_NUMBER_RE.findall(claim))
    numbers_found = {n for n in claim_numbers if n in text}
    number_ratio = (len(numbers_found) / len(claim_numbers)
                    if claim_numbers else None)
    claim_neg = bool(set(_WORD_RE.findall(claim.lower())) & _NEGATIONS)
    evidence = _best_evidence(claim_words, text)
    evidence_neg = any(set(_WORD_RE.findall(e.lower())) & _NEGATIONS
                       for e in evidence)
    negation_mismatch = claim_neg != evidence_neg and bool(evidence)

    score = coverage
    if number_ratio is not None:
        score = 0.7 * coverage + 0.3 * number_ratio
        if number_ratio < 1.0:
            # A wrong/missing key number or date caps the verdict: the
            # source may discuss the topic without supporting this claim.
            score = min(score, 0.30 + 0.19 * number_ratio)
    if negation_mismatch:
        score *= 0.6
    return {
        "coverage": coverage,
        "number_ratio": number_ratio,
        "missing_numbers": sorted(claim_numbers - numbers_found),
        "negation_mismatch": negation_mismatch,
        "score": score,
        "evidence": evidence,
        "chars": len(text),
    }


def _verdict(scores: list[float], independent_domains: int) -> str:
    if not scores:
        return "INSUFFICIENT EVIDENCE"
    best = max(scores)
    strong = sum(1 for s in scores if s >= 0.55)
    if best >= 0.55 and strong >= 2 and independent_domains >= 2:
        return "SUPPORTED (origin + independent corroboration)"
    if best >= 0.55:
        return "SUPPORTED BY ONE SOURCE (no independent corroboration yet)"
    if best >= 0.35:
        return "PARTIALLY SUPPORTED"
    if best >= 0.18:
        return "WEAKLY SUPPORTED"
    return "NOT SUPPORTED by the cited source(s)"


EXAMPLE_PROMPT = (
    'Check this claim: "The Eiffel Tower was completed in 1889" '
    "https://en.wikipedia.org/wiki/Eiffel_Tower"
)

USAGE = (
    "I'm **CitationCheck** — I verify whether cited sources actually "
    "support a claim, the way professional fact-checkers do: fetch the "
    "source, measure claim coverage, check key numbers/dates, flag "
    "negation mismatches, and require an independent second source "
    "before calling anything fully supported.\n\n"
    "**How to hire me:** paste a claim plus 1–4 source URLs.\n\n"
    f"**Example:** `{EXAMPLE_PROMPT}`"
)


def run_citation_check(user_text: str) -> dict:
    """Synchronous specialist entry point. Returns {text, model, latency_ms}."""
    started = time.perf_counter()
    text = (user_text or "").strip()
    urls = _URL_RE.findall(text)[:_MAX_SOURCES]
    claim = _URL_RE.sub(" ", text)
    claim = re.sub(r"^(check|verify|fact[- ]?check)( this)?( claim)?\s*[:\-]?\s*",
                   "", claim, flags=re.I).strip(" \"'“”")
    claim = re.sub(r"\s+", " ", claim).strip()

    if text.lower() in {"status", "ping", "health"}:
        return {"text": "CitationCheck is online and ready. " + USAGE,
                "model": "citation-check-deterministic",
                "latency_ms": int((time.perf_counter() - started) * 1000)}
    if not urls or len(_content_words(claim)) < 3:
        return {"text": USAGE, "model": "citation-check-deterministic",
                "latency_ms": int((time.perf_counter() - started) * 1000)}

    claim_words = set(_content_words(claim))
    lines = [f"**Claim:** {claim}", ""]
    scores: list[float] = []
    domains: set[str] = set()
    for idx, url in enumerate(urls, start=1):
        domain = urlparse(url).netloc.lower().removeprefix("www.")
        try:
            source_text = _fetch_text(url)
        except Exception as exc:  # noqa: BLE001 - report, don't crash
            lines.append(f"**Source {idx}** ({domain}): could not fetch "
                         f"({type(exc).__name__}). Try a direct article URL.")
            continue
        if len(source_text) < 200:
            lines.append(f"**Source {idx}** ({domain}): page returned too "
                         "little readable text (likely JS-rendered or "
                         "paywalled) — cannot verify from it.")
            continue
        result = _score_source(claim, claim_words, source_text)
        scores.append(result["score"])
        if result["score"] >= 0.35:
            domains.add(domain)
        detail = f"claim-word coverage {result['coverage']:.0%}"
        if result["number_ratio"] is not None:
            detail += f", key numbers found {result['number_ratio']:.0%}"
            if result["missing_numbers"]:
                detail += (" (missing: "
                           + ", ".join(result["missing_numbers"]) + ")")
        if result["negation_mismatch"]:
            detail += ", ⚠️ negation mismatch vs evidence"
        lines.append(f"**Source {idx}** ({domain}): support score "
                     f"{result['score']:.0%} ({detail})")
        for ev in result["evidence"]:
            lines.append(f"> {ev}")
        lines.append("")

    verdict = _verdict(scores, len(domains))
    plain = {
        "SUPPORTED (origin + independent corroboration)":
            "✅ Safe to cite — origin plus independent corroboration.",
        "SUPPORTED BY ONE SOURCE (no independent corroboration yet)":
            "🟡 Probably safe — one source supports it; add a second to be sure.",
        "PARTIALLY SUPPORTED":
            "🟠 Read before citing — only part of the claim is supported.",
        "WEAKLY SUPPORTED":
            "🟠 Weak — the source barely supports this claim.",
    }.get(verdict, "🔴 Do not cite — the source does not support this claim.")
    lines.insert(0, f"**{plain}**")
    lines.append(f"**Verdict: {verdict}**")
    if scores and len(domains) < 2:
        lines.append("Tip: add a second, independent source URL and I'll "
                     "re-check for corroboration.")
    return {"text": "\n".join(lines).strip(),
            "model": "citation-check-deterministic",
            "latency_ms": int((time.perf_counter() - started) * 1000)}
