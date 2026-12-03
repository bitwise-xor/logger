"""AI providers behind one small interface, so the parser can move to another API or a local model."""
import base64
import contextvars
import functools
import json
import time
from dataclasses import dataclass
from typing import Protocol

# USD per million tokens: input, output, cache read, cache write (the 1-hour cache: twice the input price). Estimates for
# the cost log, not a bill.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 4.00),  # cache reads at 0.10 (0.20 until 22.11.2026 was Opus's)
    "claude-opus-5-5": (4.00, 20.00, 0.20, 8.00),
}


# Only the model read many times a day keeps its instructions cached (core item 39, 22.11.2026). An hour's cache write costs twice
# the input price and pays only when a second call comes within the hour: the small model's reads do (1.16 M tokens read from the
# cache against 0.73 M written in the 30 days to 22.11.2026), but the larger models are called about once a day (the second read,
# a label photo, a lab report, a coaching), so their cache was written and almost never read (Sonnet: 136 k tokens written, 21 k
# read, half of its cost). Without the cache they pay the plain input price.
CACHED_MODELS = {"claude-haiku-5-5"}


class ProviderError(Exception):
    """Any failed AI call: a refusal, a cut-off answer, or the API client's own error (a timeout, no connection, overloaded,
    a 5xx; core item 32, 21.11.2026). `kind` names what went wrong (the client's error class, e.g. APITimeoutError), so the
    kept message's last_error and the audit row still say which; callers catch this one class."""

    def __init__(self, message: str, kind: str = "ProviderError"):
        super().__init__(message)
        self.kind = kind


def kind(e: BaseException) -> str:
    """The kind of an error for a log line, last_error or an audit row (never its words): a ProviderError's own kind."""
    return e.kind if isinstance(e, ProviderError) else type(e).__name__


# A live read of a kept message (core item 5, 02.11.2026): someone waits for the reply, and the words are safe in
# private.incoming whatever happens, so each AI call gets 20 s and one retry (about 40 s at worst instead of about
# 3 minutes); then the message shows "not read yet" and cron reads it again with the full wait. Measured on the live
# app: a read takes about 2 s, a whole message at most 7.5 s. Set by logbook.read_held.
# Since core item 51 (03.12.2026) every call a person waits for is live, whichever door it came through: a save, an answer
# (a change command, a to-do's placing, a food look-up offer inside it), a food look-up and a label photo (the entry points in
# logbook.py and labelread.py carry @live). A lab report is LONG: its answer can be long (up to 16,000 tokens), so it keeps
# one try of the full 60 s and drops the two retries (1 minute at worst instead of 3; the front gives up at 60 s anyway).
# The background jobs keep the full wait: the default is False, cron's held.run reads with background=True, and the
# coaching runs in a thread of its own, which starts with the default.
LIVE = contextvars.ContextVar("live_read", default=False)
LIVE_TIMEOUT = 20.0
LIVE_RETRIES = 1
LONG = "long"  # LIVE's value for a live call with a long answer
LONG_RETRIES = 0


def live(long: bool = False):
    """Decorator: the function's AI calls are live (the short wait above), or LONG for a lab report; reset afterwards."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            token = LIVE.set(LONG if long else True)
            try:
                return fn(*args, **kwargs)
            finally:
                LIVE.reset(token)
        return inner
    return wrap


@dataclass
class Usage:
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    seconds: float = 0.0

    @property
    def usd(self) -> float:
        p = PRICES.get(self.model)
        if not p:
            return 0.0
        return (self.input_tokens * p[0] + self.output_tokens * p[1]
                + self.cache_read_tokens * p[2] + self.cache_write_tokens * p[3]) / 1e6


class Provider(Protocol):
    def json(self, system: str, user: str, schema: dict, model: str, max_tokens: int = 4000) -> tuple[dict, Usage]:
        """Return an object that matches the JSON schema, and what the call used."""
        ...

    def image_json(self, system: str, user: str, images: list[tuple[str, bytes]], schema: dict, model: str,
                   max_tokens: int = 2000) -> tuple[dict, Usage]:
        """json() with photos (media type, bytes) before the text: a food label (31.10.2026)."""
        ...


class AnthropicProvider:
    def __init__(self, api_key: str, effort: str = "low", timeout: float = 60.0, max_retries: int = 2):
        # Three tries of at most 60 s each, so a message waits about three minutes at worst when the AI is down (it was five
        # tries and five minutes); a long lab report may need most of one try, so the time of one try stays. A call a
        # person waits for is shorter (LIVE above).
        import anthropic
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=max_retries, timeout=timeout)
        self.effort = effort

    def json(self, system: str, user: str, schema: dict, model: str, max_tokens: int = 4000) -> tuple[dict, Usage]:
        import anthropic
        t0 = time.monotonic()
        mode = LIVE.get()
        client = (self.client.with_options(max_retries=LONG_RETRIES) if mode == LONG  # one try of the client's own 60 s
                  else self.client.with_options(timeout=LIVE_TIMEOUT, max_retries=LIVE_RETRIES) if mode else self.client)
        try:
            r = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                # The instructions stay cached for an hour (02.11.2026): messages mostly come more than 5 minutes apart, so the
                # default 5-minute cache was used by about 1 read in 20; a cached read is about 0.7 s faster. Only for the models in
                # CACHED_MODELS (22.11.2026): the others are called too seldom for a cache write to pay.
                system=[{"type": "text", "text": system,
                         **({"cache_control": {"type": "ephemeral", "ttl": "1h"}} if model in CACHED_MODELS else {})}],
                messages=[{"role": "user", "content": user}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
            )
        except anthropic.APIError as e:  # timeout, connection, overloaded, 5xx, ...: one class for the callers (core item 32)
            raise ProviderError(f"the AI service did not answer ({type(e).__name__})", kind=type(e).__name__) from e
        if r.stop_reason == "refusal":
            raise ProviderError("the model declined the request")
        if r.stop_reason == "max_tokens":
            raise ProviderError("the answer was cut off (max_tokens)")
        text = next((b.text for b in r.content if b.type == "text"), None)
        if text is None:
            raise ProviderError("no text in the answer")
        u = r.usage
        usage = Usage(model, u.input_tokens, u.output_tokens,
                      getattr(u, "cache_read_input_tokens", 0) or 0,
                      getattr(u, "cache_creation_input_tokens", 0) or 0,
                      time.monotonic() - t0)
        try:
            return json.loads(text), usage
        except ValueError as e:
            raise ProviderError("the answer was not JSON", kind=type(e).__name__) from e

    def image_json(self, system: str, user: str, images: list[tuple[str, bytes]], schema: dict, model: str,
                   max_tokens: int = 2000) -> tuple[dict, Usage]:
        content = [{"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(b).decode()}}
                   for mt, b in images]
        return self.json(system, content + [{"type": "text", "text": user}], schema, model, max_tokens)  # type: ignore[arg-type]
