"""Server-Sent Events for the assistant chat (spec 0068).

Two directions live here, both pure and free of I/O:
- reading the Gemini `streamGenerateContent?alt=sse` body into text deltas and one validated result;
- formatting the events this API sends to the browser.
"""

import codecs
import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Literal

from app.errors import ApiError
from app.research.grounding import extract_grounding
from app.research.settings import MAX_RESPONSE_CHARS

# Same ceiling the non-streaming parser applies to the whole body.
MAX_STREAM_BYTES = 160000
PING = b": ping\n\n"


@dataclass(frozen=True)
class Progress:
    stage: Literal["generating", "retrying_without_search", "verifying"]


@dataclass(frozen=True)
class Delta:
    text: str


@dataclass(frozen=True)
class Reset:
    pass


@dataclass(frozen=True)
class Generation:
    text: str
    # Grounding without searched_at: the service stamps it with the injected clock.
    grounding: dict | None


class InvalidStreamError(ValueError):
    """The provider stream cannot be shown: malformed, oversized or incomplete."""


BLOCKED_FINISH_REASONS = {
    "SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII",
    "IMAGE_SAFETY", "IMAGE_PROHIBITED_CONTENT", "IMAGE_RECITATION",
}


def blocked_rating(section: dict) -> bool:
    return any(rating.get("blocked") for rating in section.get("safetyRatings", []))


def check_provider_safety(body: dict) -> None:
    feedback = body.get("promptFeedback") or {}
    prompt_block = feedback.get("blockReason") not in (None, "BLOCK_REASON_UNSPECIFIED")
    if prompt_block or blocked_rating(feedback) or any(
        candidate.get("finishReason") in BLOCKED_FINISH_REASONS or blocked_rating(candidate)
        for candidate in body.get("candidates", [])
    ):
        raise ApiError(422, "ai_guardrail_blocked", "Por segurança, o assistente não pode responder a esta solicitação.")


def sse_data(chunks: Iterable[bytes], on_bytes: Callable[[], None] = lambda: None) -> Iterator[str]:
    """Yield the `data` payload of each SSE event, enforcing the byte ceiling as bytes arrive.

    `on_bytes` runs for every raw piece received, before any event is complete (e.g. a deadline check).
    """
    decoder = codecs.getincrementaldecoder("utf-8")()
    received = 0
    buffer = ""
    data: list[str] = []
    for chunk in chunks:
        on_bytes()
        received += len(chunk)
        if received > MAX_STREAM_BYTES:
            raise InvalidStreamError("Oversized stream")
        buffer += decoder.decode(chunk)
        *lines, buffer = buffer.split("\n")
        for line in lines:
            line = line.removesuffix("\r")
            if line:
                if line.startswith("data:"):
                    data.append(line[5:].removeprefix(" "))
            elif data:
                yield "\n".join(data)
                data = []
    buffer += decoder.decode(b"", final=True)
    if buffer.removesuffix("\r").startswith("data:"):
        data.append(buffer.removesuffix("\r")[5:].removeprefix(" "))
    if data:
        yield "\n".join(data)


class GeminiStream:
    """Accumulates partial GenerateContentResponse objects and validates the final answer."""

    def __init__(self) -> None:
        self.text: list[str] = []
        self.size = 0
        self.finish_reason: str | None = None
        self.metadata: dict | None = None

    def feed(self, payload: str) -> str:
        """Return the new visible text of one chunk ("" when there is none)."""
        try:
            body = json.loads(payload)
            check_provider_safety(body)
            candidates = body.get("candidates")
            if candidates is None:
                return ""  # e.g. a usage-only chunk.
            candidate = candidates[0]
            self.merge_metadata(candidate.get("groundingMetadata"))
            self.finish_reason = candidate.get("finishReason") or self.finish_reason
            text = visible_text(candidate)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise InvalidStreamError("Malformed chunk") from exc
        self.size += len(text)
        if self.size > MAX_RESPONSE_CHARS:
            raise InvalidStreamError("Oversized text")
        self.text.append(text)
        return text

    def merge_metadata(self, metadata) -> None:
        # When streaming, each chunk only brings grounding chunks not sent before (Gemini API reference).
        if metadata is None:
            return
        if not isinstance(metadata, dict):
            raise InvalidStreamError("Invalid grounding metadata")
        if self.metadata is None:
            self.metadata = {"groundingChunks": [], "webSearchQueries": []}
        for key in ("groundingChunks", "webSearchQueries"):
            values = metadata.get(key) or []
            if not isinstance(values, list):
                raise InvalidStreamError("Invalid grounding list")
            self.metadata[key].extend(values)
        if metadata.get("searchEntryPoint") is not None:
            self.metadata["searchEntryPoint"] = metadata["searchEntryPoint"]

    def result(self) -> Generation:
        """Same rules as the non-streaming parser, applied to the whole text."""
        if self.finish_reason != "STOP":
            raise InvalidStreamError("Incomplete response")
        value = "".join(self.text).strip()
        if not value:
            raise InvalidStreamError("Empty response")
        candidate = {} if self.metadata is None else {"groundingMetadata": self.metadata}
        return Generation(value, extract_grounding(candidate))


def visible_text(candidate: dict) -> str:
    """Text parts of one chunk, without model thoughts (non-string text raises TypeError)."""
    parts = (candidate.get("content") or {}).get("parts") or []
    return "".join(part["text"] for part in parts if "text" in part and not part.get("thought", False))


def sse_event(name: str, data: dict) -> bytes:
    """One outgoing event: JSON on a single `data:` line (json.dumps never emits raw newlines)."""
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {name}\ndata: {encoded}\n\n".encode()
