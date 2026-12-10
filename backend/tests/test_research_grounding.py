import pytest

from app.research.grounding import InvalidGroundingError, extract_grounding

HTML = "<style>.x{}</style><div class=\"x\">Sugestões</div>"


def chunk(uri, title="Loja"):
    return {"web": {"uri": uri, "title": title}}


def candidate(chunks, html=HTML):
    metadata = {"groundingChunks": chunks, "webSearchQueries": ["preço notebook"]}
    if html is not None:
        metadata["searchEntryPoint"] = {"renderedContent": html}
    return {"groundingMetadata": metadata}


def test_searched_grounding_keeps_https_sources_and_suggestions() -> None:
    result = extract_grounding(candidate([chunk("https://loja.example/p/1", "Loja X")]))
    assert result == {
        "status": "searched",
        "sources": [{"title": "Loja X", "url": "https://loja.example/p/1"}],
        "search_suggestions_html": HTML,
    }
    assert "webSearchQueries" not in str(result)


@pytest.mark.parametrize("value", [{}, {"groundingMetadata": {}}, {"groundingMetadata": {"groundingChunks": [], "webSearchQueries": []}}])
def test_without_search_evidence_there_is_no_grounding(value) -> None:
    # The model chose not to search: a plain answer, no grounding block.
    assert extract_grounding(value) is None


@pytest.mark.parametrize("value", [candidate([]), candidate([], html=None), candidate([chunk("http://loja.example/p")], html=None)])
def test_searched_without_valid_sources_is_invalid(value) -> None:
    # A search happened (queries or suggestions present) but nothing can be shown as searched.
    with pytest.raises(InvalidGroundingError):
        extract_grounding(value)


@pytest.mark.parametrize("uri", [
    "http://loja.example/p", "javascript:alert(1)", "https:///sem-host", "ftp://loja.example",
    "https://loja.example/" + "a" * 2048, 42, None,
])
def test_unsafe_or_oversized_uris_are_discarded(uri) -> None:
    result = extract_grounding(candidate([chunk(uri), "texto", {"web": "x"}, chunk("https://ok.example/p")]))
    assert result["sources"] == [{"title": "Loja", "url": "https://ok.example/p"}]
    with pytest.raises(InvalidGroundingError):
        extract_grounding(candidate([chunk(uri), "texto", {"web": "x"}]))


def test_sources_are_unique_limited_and_titles_truncated() -> None:
    chunks = [chunk("https://loja.example/1", "A" * 300), chunk("https://loja.example/1", "Duplicada")]
    chunks += [chunk(f"https://loja{index}.example/") for index in range(15)]
    chunks.append(chunk("https://sem-titulo.example/p", "  "))
    sources = extract_grounding(candidate(chunks))["sources"]
    assert len(sources) == 10
    assert sources[0] == {"title": "A" * 200, "url": "https://loja.example/1"}
    assert len({source["url"] for source in sources}) == 10


def test_missing_title_falls_back_to_host() -> None:
    sources = extract_grounding(candidate([chunk("https://sem-titulo.example/p", None)]))["sources"]
    assert sources == [{"title": "sem-titulo.example", "url": "https://sem-titulo.example/p"}]


@pytest.mark.parametrize("html", [None, "", "   ", 7, "x" * 32001])
def test_sources_without_valid_suggestions_are_invalid(html) -> None:
    with pytest.raises(InvalidGroundingError):
        extract_grounding(candidate([chunk("https://loja.example/p")], html=html))


def test_suggestions_at_the_limit_are_accepted() -> None:
    html = "x" * 32000
    assert extract_grounding(candidate([chunk("https://loja.example/p")], html=html))["search_suggestions_html"] == html


@pytest.mark.parametrize("metadata", ["texto", [], {"groundingChunks": "x"}, {"groundingChunks": [chunk("https://a.example")], "searchEntryPoint": "x"}])
def test_malformed_metadata_is_invalid(metadata) -> None:
    with pytest.raises(InvalidGroundingError):
        extract_grounding({"groundingMetadata": metadata})

@pytest.mark.parametrize("url", [
    "https://127.0.0.1/x", "https://[::1]/", "https://localhost/", "https://loja.local/",
    "https://usuario@loja.example/", "https://10.1/", "https://0x7f000001/",
    "https://invalido_.example/", "https://loja.example:abc/", "https://loja.example\\outra.example/",
])
def test_only_public_https_addresses_are_returned(url):
    result = extract_grounding(candidate([chunk(url), chunk("https://loja.example/item")]))
    assert [s["url"] for s in result["sources"]] == ["https://loja.example/item"]


@pytest.mark.parametrize("html", [
    '<a href="http://loja.example/">Ver</a>', '<a href="https://[::1]/">Ver</a>',
    '<script>texto</script>', '<form action="https://loja.example/"></form>',
    '<div onclick="texto">Pesquisa</div>', '<style>.chip{background:url(/interno)}</style>',
])
def test_unsafe_suggestion_document_is_rejected(html):
    with pytest.raises(InvalidGroundingError):
        extract_grounding(candidate([chunk("https://loja.example/")], html=html))


def test_legitimate_google_suggestion_is_returned_verbatim():
    html = '<style>.chip{color:#111}</style><a class="chip" href="https://www.google.com/search?q=fone">Fones</a>'
    assert extract_grounding(candidate([chunk("https://loja.example/")], html))["search_suggestions_html"] == html

def test_malformed_suggestion_declaration_is_a_safe_provider_error():
    with pytest.raises(InvalidGroundingError):
        extract_grounding(candidate([chunk("https://loja.example/")], html="<![INVALID texto]>"))
