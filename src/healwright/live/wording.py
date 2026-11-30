"""Caption wording for the live commentary: template sentences, optionally polished by Groq.

Each caption has a TEMPLATE built only from real values of the run. Groq polish is
optional and never required:

- Groq gets ONLY the stage's facts (stage name, real values) and the template, and is
  asked for one friendly sentence of at most 25 words for someone who has never
  written code, with no new facts;
- the reply is checked: no number and no name (capitalised word, quoted text) that is
  not in the facts or the template, at most 25 words; otherwise the template is used;
- replies are cached in a JSON file next to the flow (keyed by a hash of stage, facts
  and template), so a demo run with the cache needs no live call;
- live calls only with ``allow_live=True``; timeout 3 s, then the template;
- the key is read from the settings (``SecretStr``) and never printed or logged.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger("healwright.live")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
TIMEOUT_S = 3.0
MAX_WORDS = 25
QUOTED = "['\"\u2018\u201c]([^'\"\u2019\u201d]{2,})['\"\u2019\u201d]"
ALWAYS_ALLOWED = frozenset({"healwright", "ai", "a", "an", "the", "it", "its", "i"})
SENTENCE_STARTERS = frozenset(
    {"this", "that", "now", "before", "after", "normally", "instead", "so", "because", "here",
     "next", "first", "then", "as", "when", "with", "once", "since", "its", "even", "every"}
)  # fmt: skip

SYSTEM = (
    "You narrate, in real time, what a software testing engine is doing right now. The "
    "audience: evaluators and managers with no technical background, and engineers. Tone: "
    "calm, precise, professional plain business English, like a good product walkthrough. "
    "Write ONE sentence of at most 25 words from the facts given (the template shows one "
    "correct way to say it). Use only the facts: no new numbers, names or claims. No "
    "exclamation marks, no emojis, no jargon such as selector, DOM, locator, tier, baseline, "
    "contract, assertion, mutation or candidate. Reply with the sentence only."
)
BANNED = frozenset(
    {"selector", "dom", "locator", "heuristic", "tier", "baseline", "contract", "artifact",
     "assertion", "regression", "mutation", "candidate", "xpath", "css"}
)  # fmt: skip


def cache_key(stage: str, facts: Mapping[str, Any], template: str) -> str:
    blob = json.dumps({"stage": stage, "facts": dict(facts), "template": template}, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", text)


def valid(reply: str, facts: Mapping[str, Any], template: str) -> bool:
    """No new numbers or names, at most ``MAX_WORDS`` words, one non-empty line."""
    text = reply.strip()
    if not text or "\n" in text or len(text.split()) > MAX_WORDS:
        return False
    if "!" in text or BANNED & {w.lower() for w in _words(text)}:
        return False
    source = template + " " + json.dumps(dict(facts))
    source_l = source.lower()
    if not set(re.findall(r"\d+(?:\.\d+)?", text)) <= set(re.findall(r"\d+(?:\.\d+)?", source)):
        return False
    for quoted in re.findall(QUOTED, text):
        if quoted.lower() not in source_l:
            return False
    words = _words(text)
    source_words = {w.lower() for w in _words(source)}
    allowed = source_words | ALWAYS_ALLOWED
    for i, w in enumerate(words):
        if not w[0].isupper() or w.lower() in allowed:
            continue
        if i == 0 and w.lower() in SENTENCE_STARTERS:
            continue
        return False  # a capitalised word (a name) that is not in the facts
    return True


def _clean(reply: str) -> str:
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.S).strip()
    return reply.strip().strip('"').strip()


class Wording:
    def __init__(self, cache_file: Path | None, *, allow_live: bool = False) -> None:
        self.cache_file = cache_file
        self.allow_live = allow_live
        self.cache: dict[str, str] = {}
        self.live_calls = 0
        if cache_file is not None and cache_file.is_file():
            try:
                loaded = json.loads(cache_file.read_text(encoding="utf-8"))
                self.cache = {str(k): str(v) for k, v in loaded.items()}
            except (OSError, ValueError):
                log.warning("healwright: caption cache %s unreadable; using templates", cache_file)

    def say(self, stage: str, facts: Mapping[str, Any], template: str) -> str:
        key = cache_key(stage, facts, template)
        cached = self.cache.get(key)
        if cached is not None and valid(cached, facts, template):
            return cached
        if not self.allow_live:
            return template
        reply = self._ask(stage, facts, template)
        if reply is None or not valid(reply, facts, template):
            return template
        self.cache[key] = reply
        self._save()
        return reply

    def _ask(self, stage: str, facts: Mapping[str, Any], template: str) -> str | None:
        try:
            from healwright.config import load_settings

            settings = load_settings()
            if settings.groq_api_key is None:
                return None
            body = {
                "model": settings.groq_model,
                "temperature": 0.3,
                "max_tokens": 120,
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {
                        "role": "user",
                        "content": json.dumps(
                            {"stage": stage, "facts": dict(facts), "template": template}
                        ),
                    },
                ],
            }
            headers = {"Authorization": f"Bearer {settings.groq_api_key.get_secret_value()}"}
            self.live_calls += 1
            resp = httpx.post(GROQ_URL, json=body, headers=headers, timeout=TIMEOUT_S)
            if resp.status_code != 200:
                log.info("healwright: caption polish skipped (Groq HTTP %s)", resp.status_code)
                return None
            content = resp.json()["choices"][0]["message"]["content"]
            return _clean(str(content))
        except Exception as exc:  # noqa: BLE001 - timeout, network, parsing: template used
            log.info("healwright: caption polish skipped (%s)", type(exc).__name__)
            return None

    def _save(self) -> None:
        if self.cache_file is None:
            return
        try:
            self.cache_file.write_text(
                json.dumps(dict(sorted(self.cache.items())), indent=2) + "\n", encoding="utf-8"
            )
        except OSError:
            log.warning("healwright: could not save caption cache %s", self.cache_file)


__all__ = ["MAX_WORDS", "Wording", "cache_key", "valid"]
