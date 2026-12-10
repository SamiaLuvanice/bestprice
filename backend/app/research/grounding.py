"""Pure extraction of Google Search grounding from a Gemini candidate.

Web content is data: titles and URLs are only validated and bounded, never fetched.
The suggestions HTML is kept verbatim (Google terms forbid altering it) and is
isolated by the client; an oversized or missing snippet invalidates the response.
"""

import ipaddress
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlsplit

from app.research.settings import (
    MAX_GROUNDING_SOURCES,
    MAX_SOURCE_TITLE_CHARS,
    MAX_SOURCE_URL_CHARS,
    MAX_SUGGESTIONS_HTML_CHARS,
)


class InvalidGroundingError(ValueError):
    """The provider returned grounding we cannot show safely or completely."""


def extract_grounding(candidate: dict) -> dict | None:
    """Return the searched grounding, None when nothing was searched, or raise InvalidGroundingError."""
    metadata = candidate.get("groundingMetadata")
    if metadata is None:
        return None
    if not isinstance(metadata, dict):
        raise InvalidGroundingError("Invalid grounding metadata")
    chunks = metadata.get("groundingChunks") or []
    if not isinstance(chunks, list):
        raise InvalidGroundingError("Invalid grounding chunks")
    if not (chunks or metadata.get("webSearchQueries") or metadata.get("searchEntryPoint")):
        return None  # The model chose not to search.
    sources = unique_sources(chunks)
    if not sources:
        # It searched but nothing can be shown with suggestions: never present it as a plain answer.
        raise InvalidGroundingError("Searched without valid sources")
    return {"status": "searched", "sources": sources, "search_suggestions_html": suggestions_html(metadata)}


def unique_sources(chunks: list) -> list[dict[str, str]]:
    sources: dict[str, dict[str, str]] = {}
    for chunk in chunks:
        source = web_source(chunk)
        if source is not None and source["url"] not in sources:
            sources[source["url"]] = source
        if len(sources) == MAX_GROUNDING_SOURCES:
            break
    return list(sources.values())


def web_source(chunk) -> dict[str, str] | None:
    web = chunk.get("web") if isinstance(chunk, dict) else None
    if not isinstance(web, dict):
        return None
    host = https_host(web.get("uri"))
    if host is None:
        return None
    title = web.get("title")
    title = title.strip() if isinstance(title, str) else ""
    return {"title": (title or host)[:MAX_SOURCE_TITLE_CHARS], "url": web["uri"]}


def https_host(uri) -> str | None:
    if not isinstance(uri, str) or len(uri) > MAX_SOURCE_URL_CHARS:
        return None
    if "\\" in uri or any(c.isspace() or unicodedata.category(c) in {"Cc", "Cf"} for c in uri):
        return None
    try:
        parsed = urlsplit(uri)
        host = parsed.hostname
        if parsed.scheme != "https" or not host or parsed.username is not None or parsed.port == 0:
            return None
    except ValueError:
        return None
    return host if public_host(host) else None


def public_host(host: str) -> bool:
    if "%" in host:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        labels = host.removesuffix(".").lower().split(".")
        # Um sufixo numérico também pode ser interpretado como IPv4 abreviado pelo navegador.
        return (
            len(host) <= 253 and len(labels) > 1
            and labels[-1] not in {"local", "localhost", "internal", "lan", "home"}
            and not host.rstrip(".").endswith(".home.arpa")
            and not re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]*)", labels[-1])
            and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
        )
    return address.is_global and not address.is_multicast


class SuggestionMarkup(HTMLParser):
    """Valida o subconjunto de apresentação sem reescrever o HTML fornecido pelo Google."""

    tags = frozenset({"style", "div", "span", "a", "svg", "path", "g", "p", "strong", "b", "br"})
    attributes = frozenset({
        "class", "id", "title", "target", "rel", "role", "aria-label", "aria-hidden",
        "viewbox", "width", "height", "d", "xmlns", "focusable", "version", "transform",
        "fill-rule", "clip-rule", "stroke-width", "stroke-linecap", "stroke-linejoin",
    })
    in_style = False

    def handle_starttag(self, tag, attrs):
        if tag not in self.tags:
            raise InvalidGroundingError("Unsafe suggestion element")
        self.in_style = tag == "style"
        for name, value in attrs:
            if name == "href" and tag == "a" and https_host(value):
                continue
            if name in {"style", "fill", "stroke"} and value is not None:
                self.check_css(value)
            elif name not in self.attributes:
                raise InvalidGroundingError("Unsafe suggestion attribute")

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_style:
            self.check_css(data)

    @staticmethod
    def check_css(css):
        # CSS de apresentação não deve carregar recursos, inclusive por escapes ou funções de imagem.
        if re.search(r"\\|/\*|@(?!media\b)|\b(?:url|image|(?:-webkit-)?image-set|src)\s*\(", css, re.IGNORECASE):
            raise InvalidGroundingError("External resource in suggestion style")


def suggestions_html(metadata: dict) -> str:
    entry_point = metadata.get("searchEntryPoint")
    html = entry_point.get("renderedContent") if isinstance(entry_point, dict) else None
    if not isinstance(html, str) or not html.strip() or len(html) > MAX_SUGGESTIONS_HTML_CHARS:
        raise InvalidGroundingError("Invalid search suggestions")
    # O tratamento de declarações marcadas varia entre versões do HTMLParser.
    if "<![" in html:
        raise InvalidGroundingError("Unsupported suggestion declaration")
    parser = SuggestionMarkup()
    try:
        parser.feed(html)
        parser.close()
    except (AssertionError, ValueError) as exc:
        raise InvalidGroundingError("Invalid search suggestion markup") from exc
    return html
