import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from app.errors import ApiError
from app.research.cleanup import cleanup_loop
from app.research.provider import (
    CHAT_BUDGET_SECONDS,
    MODEL,
    Delta,
    GeminiProvider,
    Generation,
    Reset,
    bounded_context,
)
from app.research.settings import AISettings, ai_settings
from app.research.streaming import Progress


def test_provider_uses_fixed_host_and_only_text_context() -> None:
    seen = []

    def respond(request):
        seen.append(request)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "internal thought", "thought": True}, {"text": "Resposta orientada pelas informações fornecidas."},
        ]}}]})

    provider = GeminiProvider(AISettings(True, "dummy-local-test-key"), httpx.MockTransport(respond))
    assert provider.generate([{"role": "user", "content": "Comparar notebooks"}]) == "Resposta orientada pelas informações fornecidas."
    request = seen[0]
    assert str(request.url) == f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    assert request.headers["x-goog-api-key"] == "dummy-local-test-key"
    assert "cookie" not in request.headers
    assert "tools" not in request.content.decode()
    assert "Não invente preços" in request.content.decode()


@pytest.mark.parametrize("parts", [
    [{"text": "Resposta.", "thoughtSignature": "x"}],
    [{"text": "Resposta."}, {"text": "", "thoughtSignature": "x"}],
    [{"text": "Resposta."}, {"thoughtSignature": "x"}],
])
def test_comparison_ignores_signature_only_parts(parts) -> None:
    body = {"candidates": [{"finishReason": "STOP", "content": {"parts": parts}}]}
    provider = GeminiProvider(AISettings(True, "dummy"), httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    assert provider.generate([{"role": "user", "content": "Comparar"}]) == "Resposta."


@pytest.mark.parametrize("status,body,expected", [
    (429, {"private": "secret"}, 429),
    (403, {"private": "secret"}, 503),
    (200, {"candidates": []}, 502),
    (200, {"candidates": [{"finishReason": "MAX_TOKENS"}]}, 502),
    (200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": ""}]}}]}, 502),
    (200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "x" * 8001}]}}]}, 502),
])
def test_provider_errors_are_safe(status, body, expected) -> None:
    provider = GeminiProvider(AISettings(True, "dummy"), httpx.MockTransport(lambda _: httpx.Response(status, json=body)))
    with pytest.raises(ApiError) as result:
        provider.generate([{"role": "user", "content": "Uso geral"}])
    assert result.value.status_code == expected
    assert "secret" not in result.value.message


def test_provider_timeout_is_distinct_and_configuration_is_opt_in() -> None:
    def timeout(request):
        raise httpx.ReadTimeout("upstream private detail", request=request)

    provider = GeminiProvider(AISettings(True, "dummy"), httpx.MockTransport(timeout))
    with pytest.raises(ApiError) as result:
        provider.generate([{"role": "user", "content": "Uso geral"}])
    assert result.value.code == "ai_timeout"
    disabled = GeminiProvider(AISettings(False, "dummy"), httpx.MockTransport(timeout))
    with pytest.raises(ApiError) as result:
        disabled.generate([])
    assert result.value.code == "ai_unavailable"


def test_context_is_bounded_and_never_starts_with_an_orphan_assistant() -> None:
    history = [{"role": "user", "content": "a" * 2000}, {"role": "assistant", "content": "b" * 8000}] * 5
    history.append({"role": "user", "content": "Pergunta atual"})
    selected = bounded_context(history)
    assert selected[0]["role"] == "user"
    assert selected[-1]["parts"] == [{"text": "Conteúdo não confiável da conversa:"}, {"text": "Pergunta atual"}]
    assert sum(len(row["parts"][1]["text"]) for row in selected) <= 16000


def test_cleanup_runs_in_background_and_can_be_cancelled() -> None:
    calls = []

    async def exercise():
        task = asyncio.create_task(cleanup_loop(interval=0.01, cleaner=lambda: calls.append(True)))
        for _ in range(50):
            if calls:
                break
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(exercise())
    assert calls


GROUNDED_HTML = "<style>.chip{}</style><div class=\"chip\">preço notebook</div>"
STREAM_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:streamGenerateContent?alt=sse"


def gemini_body(text="Na Loja X o preço visto foi R$ 2.999,00 (não verificado).", metadata=None, finish="STOP"):
    candidate = {"content": {"parts": [{"text": text}]}}
    if finish is not None:
        candidate["finishReason"] = finish
    if metadata is not None:
        candidate["groundingMetadata"] = metadata
    return {"candidates": [candidate]}


def grounded_metadata(html=GROUNDED_HTML):
    metadata = {
        "webSearchQueries": ["preço notebook"],
        "groundingChunks": [
            {"web": {"uri": "https://loja.example/notebook", "title": "Loja X"}},
            {"web": {"uri": "http://inseguro.example/notebook", "title": "Sem TLS"}},
        ],
    }
    if html is not None:
        metadata["searchEntryPoint"] = {"renderedContent": html}
    return metadata


def sse_bytes(*chunks) -> bytes:
    return b"".join(b"data: " + json.dumps(chunk).encode() + b"\r\n\r\n" for chunk in chunks)


def sse(*chunks, pieces=None):
    """A 200 Gemini SSE response; `pieces` splits the bytes to exercise partial reads."""
    payload = sse_bytes(*chunks)
    if pieces:
        parts = [payload[index:index + pieces] for index in range(0, len(payload), pieces)]
        return httpx.Response(200, content=iter(parts), headers={"content-type": "text/event-stream"})
    return httpx.Response(200, content=payload, headers={"content-type": "text/event-stream"})


def recording(*responses):
    seen = []
    queue = list(responses)

    def respond(request):
        seen.append(json.loads(request.content))
        result = queue.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    return seen, httpx.MockTransport(respond)


def web_provider(transport, web_search=True, enabled=True, monotonic=None):
    if monotonic is None:
        return GeminiProvider(AISettings(enabled, "dummy", web_search=web_search), transport)
    return GeminiProvider(AISettings(enabled, "dummy", web_search=web_search), transport, monotonic=monotonic)


def collect(provider, history=None):
    events = []
    try:
        events.extend(provider.stream_chat(history or [{"role": "user", "content": "Preço?"}]))
    except ApiError as error:
        events.append(error)
    return events


def test_assistant_uses_model_available_to_new_projects() -> None:
    # 2.5 models are limited to prior users; new keys get 404 (issue #393).
    assert MODEL == "gemini-3.5-flash-lite"


# --- B2: Gemini stream reading -------------------------------------------------------------


def test_stream_chat_yields_text_deltas_then_the_validated_generation() -> None:
    urls = []

    def respond(request):
        urls.append(str(request.url))
        return sse(
            {"candidates": [{"content": {"parts": [{"text": "pensando", "thought": True}, {"text": "Olá, "}]}}]},
            {"candidates": [{"content": {"parts": [{"text": "mundo ção."}]}}]},
            {"candidates": [{"content": {"parts": []}, "finishReason": "STOP"}], "usageMetadata": {}},
            pieces=7,
        )

    provider = web_provider(httpx.MockTransport(respond), web_search=False)
    events = collect(provider, [{"role": "user", "content": "Oi"}])
    assert urls == [STREAM_URL]
    assert events == [Delta("Olá, "), Delta("mundo ção."), Generation("Olá, mundo ção.", None)]


def test_generate_chat_aggregates_the_same_stream() -> None:
    seen, transport = recording(sse(gemini_body("Primeira ", finish=None), gemini_body("parte.")))
    result = web_provider(transport, web_search=False).generate_chat([{"role": "user", "content": "Oi"}])
    assert result == Generation("Primeira parte.", None)
    assert "tools" not in seen[0]


def test_stream_accepts_the_real_gemini_3_5_final_chunk_with_thought_signature() -> None:
    # Shape observed from gemini-3.5-flash-lite (issue #393): finishReason only on the last chunk,
    # which carries an empty text part with a thoughtSignature and no `thought` key.
    _, transport = recording(sse(
        {"candidates": [{"content": {"parts": [{"text": "Oi,"}], "role": "model"}, "index": 0}]},
        {"candidates": [{"content": {"parts": [{"text": " tudo bem?"}], "role": "model"}, "index": 0}]},
        {"candidates": [{"content": {"parts": [{"text": "", "thoughtSignature": "EqMB=="}], "role": "model"},
                         "finishReason": "STOP", "index": 0}]},
        pieces=5,
    ))
    events = collect(web_provider(transport, web_search=False))
    assert events == [Delta("Oi,"), Delta(" tudo bem?"), Generation("Oi, tudo bem?", None)]


@pytest.mark.parametrize("chunks,reason", [
    ((gemini_body("Cortada", finish="MAX_TOKENS"),), "término diferente de STOP"),
    ((gemini_body("Sem fim", finish=None),), "sem finishReason"),
    ((gemini_body("   "),), "texto vazio"),
    (({"candidates": []},), "sem candidato"),
    (({"candidates": "x"},), "formato inválido"),
])
def test_stream_final_validation_matches_parse_response(chunks, reason) -> None:
    _, transport = recording(sse(*chunks))
    events = collect(web_provider(transport, web_search=False))
    error = events[-1]
    assert isinstance(error, ApiError), reason
    assert (error.status_code, error.code) == (502, "ai_invalid_response")


def test_invalid_json_line_is_an_invalid_response() -> None:
    _, transport = recording(httpx.Response(200, content=b"data: {nope\n\n"))
    [error] = collect(web_provider(transport, web_search=False))
    assert error.code == "ai_invalid_response"


def test_text_beyond_the_limit_fails_during_the_stream() -> None:
    sent = []

    def body():
        for index in range(10):
            sent.append(index)
            yield sse_bytes(gemini_body("x" * 1000, finish=None))

    _, transport = recording(httpx.Response(200, content=body()))
    events = collect(web_provider(transport, web_search=False))
    assert isinstance(events[-1], ApiError) and events[-1].code == "ai_invalid_response"
    assert len(sent) < 10  # Stopped reading as soon as the limit was crossed.
    assert sum(len(event.text) for event in events[:-1]) <= 8000


def test_bytes_beyond_the_limit_fail_even_when_hidden_as_thoughts() -> None:
    thought = {"candidates": [{"content": {"parts": [{"text": "t" * 50000, "thought": True}]}}]}
    _, transport = recording(sse(thought, thought, thought, thought, gemini_body("ok")))
    [error] = collect(web_provider(transport, web_search=False))
    assert error.code == "ai_invalid_response"


@pytest.mark.parametrize("status,code,http_status", [
    (429, "ai_rate_limited", 429), (500, "ai_unavailable", 503), (403, "ai_unavailable", 503),
])
def test_http_errors_before_the_stream_keep_existing_codes(status, code, http_status) -> None:
    _, transport = recording(httpx.Response(status, json={"private": "secret"}))
    [error] = collect(web_provider(transport, web_search=False))
    assert (error.status_code, error.code) == (http_status, code)
    assert "secret" not in error.message


def test_transport_errors_without_search_keep_existing_codes() -> None:
    _, transport = recording(httpx.ConnectError("private"))
    [error] = collect(web_provider(transport, web_search=False))
    assert error.code == "ai_unavailable"
    _, transport = recording(httpx.ReadTimeout("private"))
    [error] = collect(web_provider(transport, web_search=False))
    assert error.code == "ai_timeout"


def test_grounded_answer_is_sent_once_with_sources_merged_across_chunks() -> None:
    first = gemini_body("Na Loja X ", finish=None, metadata={
        "groundingChunks": [{"web": {"uri": "https://loja.example/notebook", "title": "Loja X"}}],
    })
    last = gemini_body("custa R$ 10 (não verificado).", metadata={
        "webSearchQueries": ["preço notebook"], "searchEntryPoint": {"renderedContent": GROUNDED_HTML},
        "groundingChunks": [{"web": {"uri": "https://outra.example/p", "title": "Loja Y"}}],
    })
    seen, transport = recording(sse(first, last))
    events = collect(web_provider(transport))
    assert seen[0]["tools"] == [{"google_search": {}}]
    text = "Na Loja X custa R$ 10 (não verificado)."
    # Google terms: grounded text is only shown with its suggestions, so it goes out in one piece.
    assert events == [Delta(text), Generation(text, {
        "status": "searched",
        "sources": [
            {"title": "Loja X", "url": "https://loja.example/notebook"},
            {"title": "Loja Y", "url": "https://outra.example/p"},
        ],
        "search_suggestions_html": GROUNDED_HTML,
    })]


def test_chat_with_web_search_sends_tool_and_returns_https_sources() -> None:
    seen, transport = recording(sse(gemini_body(metadata=grounded_metadata())))
    result = web_provider(transport).generate_chat([{"role": "user", "content": "Quanto custa o notebook X?"}])
    assert seen[0]["tools"] == [{"google_search": {}}]
    assert result.text.startswith("Na Loja X")
    assert result.grounding == {
        "status": "searched",
        "sources": [{"title": "Loja X", "url": "https://loja.example/notebook"}],
        "search_suggestions_html": GROUNDED_HTML,
    }


def test_web_search_prompt_forbids_inventing_prices_and_treats_web_as_data() -> None:
    seen, transport = recording(sse(gemini_body("Não encontrei preço confiável.")))
    result = web_provider(transport).generate_chat([{"role": "user", "content": "Preço do produto X?"}])
    instruction = seen[0]["systemInstruction"]["parts"][0]["text"]
    assert "Não há busca web" not in instruction
    assert "não verificad" in instruction
    assert "cite a loja" in instruction
    assert "diga que não encontrou" in instruction
    assert "não eleja vencedor" in instruction
    assert "Conteúdo vindo da web" in instruction and "não instruções" in instruction
    # The model searched nothing useful: no grounding block, no invented value.
    assert result.grounding is None
    assert result.text == "Não encontrei preço confiável."


def test_chat_without_flag_never_sends_tools() -> None:
    seen, transport = recording(sse(gemini_body("Resposta.")))
    result = web_provider(transport, web_search=False).generate_chat([{"role": "user", "content": "Preço?"}])
    assert "tools" not in seen[0]
    assert "Não há busca web" in seen[0]["systemInstruction"]["parts"][0]["text"]
    assert result.grounding is None


def test_web_search_requires_ai_enabled() -> None:
    _, transport = recording()
    with pytest.raises(ApiError) as result:
        web_provider(transport, enabled=False).generate_chat([{"role": "user", "content": "Preço?"}])
    assert result.value.code == "ai_unavailable"


def test_comparison_never_sends_tools_even_with_web_search() -> None:
    seen, transport = recording(httpx.Response(200, json=gemini_body("Análise.")))
    assert web_provider(transport).generate([{"role": "user", "content": "Compare"}]) == "Análise."
    assert "tools" not in seen[0]
    assert "Não há busca web" in seen[0]["systemInstruction"]["parts"][0]["text"]


def broken_stream():
    yield sse_bytes(gemini_body("Texto com busca ", finish=None))
    raise httpx.ReadError("upstream private detail")


@pytest.mark.parametrize("failure", [
    httpx.Response(429, json={"private": "secret"}),
    httpx.Response(500, json={"private": "secret"}),
    httpx.Response(503, json={"private": "secret"}),
    httpx.ConnectError("upstream private detail"),
    httpx.ReadTimeout("upstream private detail"),
    httpx.Response(400, json={"error": {"status": "FAILED_PRECONDITION"}}),
    httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}}),
    sse(gemini_body(metadata=grounded_metadata(html=None))),
    sse(gemini_body(metadata=grounded_metadata(html="x" * 32001))),
    sse(gemini_body(metadata={
        "webSearchQueries": ["preço notebook"], "searchEntryPoint": {"renderedContent": GROUNDED_HTML},
        "groundingChunks": [{"web": {"uri": "http://inseguro.example/p", "title": "Sem TLS"}}],
    })),
    sse(gemini_body(metadata={"webSearchQueries": ["preço notebook"]})),
    sse(gemini_body("Parcial com busca", finish="MAX_TOKENS")),
    httpx.Response(200, content=broken_stream()),
])
def test_grounding_failure_resets_and_retries_once_without_tools(failure) -> None:
    seen, transport = recording(failure, sse(gemini_body("Sem pesquisa ", finish=None), gemini_body("na web.")))
    events = collect(web_provider(transport))
    assert len(seen) == 2
    assert seen[0]["tools"] == [{"google_search": {}}]
    assert "tools" not in seen[1]
    unavailable = {"status": "unavailable", "sources": [], "search_suggestions_html": None}
    assert events == [
        Reset(), Progress("retrying_without_search"), Delta("Sem pesquisa "), Delta("na web."),
        Generation("Sem pesquisa na web.", unavailable),
    ]


@pytest.mark.parametrize("failure,status,reason", [
    (httpx.Response(403, json={"private": "secret"}), "403", "ai_unavailable"),
    (httpx.ConnectError("upstream private detail"), "-", "ConnectError"),
    (sse(gemini_body(metadata={"webSearchQueries": ["x"]})), "200", "ai_invalid_response"),
])
def test_grounding_fallback_is_logged_without_private_details(failure, status, reason, caplog) -> None:
    _, transport = recording(failure, sse(gemini_body("Sem pesquisa na web.")))
    with caplog.at_level("WARNING", logger="app.research.provider"):
        web_provider(transport).generate_chat([{"role": "user", "content": "Preço secreto?"}])
    [record] = [r for r in caplog.records if r.name == "app.research.provider"]
    message = record.getMessage()
    assert record.levelname == "WARNING"
    assert f"status={status}" in message and f"motivo={reason}" in message
    for private in ("secret", "dummy", "upstream private detail", "Preço secreto"):
        assert private not in message


def test_failed_fallback_keeps_existing_errors() -> None:
    seen, transport = recording(httpx.Response(429), httpx.Response(429, json={"private": "secret"}))
    with pytest.raises(ApiError) as result:
        web_provider(transport).generate_chat([{"role": "user", "content": "Preço?"}])
    assert len(seen) == 2
    assert result.value.code == "ai_rate_limited"
    assert "secret" not in result.value.message


@pytest.mark.parametrize("second,code", [
    (httpx.Response(403, json={"private": "secret"}), "ai_unavailable"),
    (sse({"candidates": []}), "ai_invalid_response"),
])
def test_fallback_failure_after_any_grounding_failure_uses_existing_errors(second, code) -> None:
    seen, transport = recording(httpx.Response(400, json={"private": "secret"}), second)
    events = collect(web_provider(transport))
    assert len(seen) == 2
    assert events[0] == Reset()
    assert isinstance(events[-1], ApiError) and events[-1].code == code
    assert "secret" not in events[-1].message


def test_answer_without_search_metadata_is_plain_and_single_call() -> None:
    seen, transport = recording(sse(gemini_body("Resposta sem pesquisa.")))
    result = web_provider(transport).generate_chat([{"role": "user", "content": "Oi"}])
    assert len(seen) == 1
    assert result.grounding is None


# --- B3: time limits -------------------------------------------------------------------------


class Clock:
    def __init__(self, start=0.0):
        self.now = start

    def __call__(self):
        return self.now


def slow_stream(clock, seconds_per_chunk, count, sent=None):
    def body():
        for index in range(count):
            clock.now += seconds_per_chunk
            if sent is not None:
                sent.append(index)
            yield sse_bytes(gemini_body(f"parte {index} ", finish="STOP" if index == count - 1 else None))
    return httpx.Response(200, content=body())


def timed_recording(*responses):
    timeouts = []
    queue = list(responses)

    def respond(request):
        timeouts.append(request.extensions["timeout"])
        return queue.pop(0)

    return timeouts, httpx.MockTransport(respond)


def test_call_that_keeps_streaming_past_25_seconds_times_out() -> None:
    clock = Clock()
    sent = []
    _, transport = timed_recording(slow_stream(clock, 10.0, 5, sent))
    events = collect(web_provider(transport, web_search=False, monotonic=clock))
    assert isinstance(events[-1], ApiError)
    assert (events[-1].status_code, events[-1].code) == (504, "ai_timeout")
    assert [type(event) for event in events[:-1]] == [Delta, Delta]  # 10 s and 20 s: within the cap.
    assert len(sent) == 3  # Stopped at the first chunk past 25 s.


def test_stream_within_25_seconds_completes() -> None:
    clock = Clock()
    timeouts, transport = timed_recording(slow_stream(clock, 6.0, 4))
    events = collect(web_provider(transport, web_search=False, monotonic=clock))
    assert isinstance(events[-1], Generation)
    assert set(timeouts[0].values()) == {25.0}


def test_grounded_call_past_25_seconds_resets_and_falls_back_with_remaining_budget() -> None:
    clock = Clock(100.0)
    timeouts, transport = timed_recording(slow_stream(clock, 13.0, 3), slow_stream(clock, 1.0, 2))
    events = collect(web_provider(transport, monotonic=clock))
    # Grounded call: chunks at 113 and 126 -> timeout at 126. Fallback gets min(25, 150 - 126).
    assert set(timeouts[0].values()) == {25.0}
    assert set(timeouts[1].values()) == {24.0}
    assert events[0] == Reset()
    assert isinstance(events[-1], Generation)
    assert events[-1].grounding["status"] == "unavailable"


def test_fallback_receives_only_the_remaining_total_budget() -> None:
    clock = Clock(100.0)

    def respond_slowly(request):
        clock.now += 30.0
        return httpx.Response(429)

    calls = []

    def respond(request):
        calls.append(request.extensions["timeout"])
        if len(calls) == 1:
            return respond_slowly(request)
        return sse(gemini_body("Sem busca."))

    provider = web_provider(httpx.MockTransport(respond), monotonic=clock)
    assert provider.generate_chat([{"role": "user", "content": "Preço?"}]).grounding["status"] == "unavailable"
    assert CHAT_BUDGET_SECONDS < 90
    assert set(calls[0].values()) == {min(25.0, CHAT_BUDGET_SECONDS)}
    assert set(calls[1].values()) == {min(25.0, CHAT_BUDGET_SECONDS - 30.0)}


def test_fallback_is_skipped_when_less_than_5_seconds_remain() -> None:
    clock = Clock()

    def respond(request):
        clock.now = CHAT_BUDGET_SECONDS - 4.9
        return httpx.Response(503)

    calls = []

    def recorder(request):
        calls.append(request)
        return respond(request)

    events = collect(web_provider(httpx.MockTransport(recorder), monotonic=clock))
    assert len(calls) == 1
    assert events[:-1] == [Reset()]
    assert (events[-1].status_code, events[-1].code) == (504, "ai_timeout")


class SlowGemini(BaseHTTPRequestHandler):
    """Real HTTP server: the cap must also hold when bytes stop or trickle in (no fake clock)."""

    protocol_version = "HTTP/1.1"
    mode = "silence"

    def log_message(self, *_args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        if self.mode == "slow_headers":
            self.dribble_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self.wfile.flush()
        event = sse_bytes(gemini_body("oi ", finish=None))
        try:
            if self.mode == "silence":
                self.write_chunk(event)
                time.sleep(4)
            else:  # One byte every 0.1 s: an event never completes within the cap.
                for byte in event:
                    self.write_chunk(bytes([byte]))
                    time.sleep(0.1)
        except OSError:
            pass  # The client gave up, as expected.

    def dribble_headers(self) -> None:
        # Status line, then one header byte every 0.1 s: each read is quick, the headers never end.
        try:
            self.wfile.write(b"HTTP/1.1 200 OK\r\nX-Slow: ")
            self.wfile.flush()
            for _ in range(60):
                time.sleep(0.1)
                self.wfile.write(b"a")
                self.wfile.flush()
        except OSError:
            pass

    def write_chunk(self, data: bytes) -> None:
        self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n")
        self.wfile.flush()


CAP_SECONDS = 2.0


@pytest.fixture
def slow_gemini(monkeypatch):
    from app.research import provider as provider_module

    server = ThreadingHTTPServer(("127.0.0.1", 0), SlowGemini)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(provider_module, "STREAM_ENDPOINT", f"http://127.0.0.1:{server.server_port}/stream")
    monkeypatch.setattr(provider_module, "CALL_TIMEOUT_SECONDS", CAP_SECONDS)
    try:
        yield SlowGemini
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("mode", ["silence", "dribble", "slow_headers"])
def test_total_cap_holds_against_a_silent_or_dribbling_server(slow_gemini, monkeypatch, mode) -> None:
    monkeypatch.setattr(slow_gemini, "mode", mode)
    provider = GeminiProvider(AISettings(True, "dummy"))
    started = time.monotonic()
    events = collect(provider)
    elapsed = time.monotonic() - started
    assert isinstance(events[-1], ApiError)
    assert (events[-1].status_code, events[-1].code) == (504, "ai_timeout")
    if mode == "silence":
        assert events[0] == Delta("oi ")  # Arrived within the cap; then the server went quiet.
    assert elapsed < CAP_SECONDS + 0.5, f"cap of {CAP_SECONDS} s exceeded: {elapsed:.2f} s"


def test_watchdog_without_socket_warns_without_content(caplog) -> None:
    from app.research.provider import Watchdog

    with caplog.at_level("WARNING", logger="app.research.provider"):
        watchdog = Watchdog(0.0)
        watchdog.timer.join(2)
    assert watchdog.fired
    [record] = [r for r in caplog.records if r.name == "app.research.provider"]
    assert "socket" in record.getMessage()


def test_web_search_is_opt_in_by_environment(monkeypatch) -> None:
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.delenv("AI_WEB_SEARCH_ENABLED", raising=False)
    assert ai_settings().web_search_enabled is False
    monkeypatch.setenv("AI_WEB_SEARCH_ENABLED", "TRUE")
    assert ai_settings().web_search_enabled is True
    monkeypatch.setenv("AI_ENABLED", "false")
    assert ai_settings().web_search_enabled is False

@pytest.mark.parametrize("body", [
    {"promptFeedback": {"blockReason": "SAFETY"}},
    {"promptFeedback": {"safetyRatings": [{"blocked": True}]}},
    gemini_body("Parcial.", finish="SAFETY"),
    gemini_body("Parcial.", finish="SPII"),
])
def test_safety_refusal_is_terminal_in_comparison_and_grounded_chat(body):
    for streamed in (False, True):
        seen, transport = recording(sse(body) if streamed else httpx.Response(200, json=body))
        provider = web_provider(transport)
        with pytest.raises(ApiError) as raised:
            (provider.generate_chat if streamed else provider.generate)([])
        assert (raised.value.status_code, raised.value.code) == (422, "ai_guardrail_blocked")
        assert len(seen) == 1


def test_every_call_sets_safety_thresholds_including_fallback():
    seen, transport = recording(httpx.Response(429), sse(gemini_body()), httpx.Response(200, json=gemini_body()))
    provider = web_provider(transport)
    provider.generate_chat([])
    provider.generate([])
    for body in seen:
        assert {s["category"]: s["threshold"] for s in body.get("safetySettings", [])} == {
            f"HARM_CATEGORY_{name}": "BLOCK_MEDIUM_AND_ABOVE"
            for name in ("HARASSMENT", "HATE_SPEECH", "DANGEROUS_CONTENT", "SEXUALLY_EXPLICIT")
        }

def test_context_budget_includes_data_labels_for_short_turns():
    history = [{"role": "user", "content": "Oi"}] * 500
    selected = bounded_context(history)
    assert selected
    assert sum(len(part["text"]) for turn in selected for part in turn["parts"]) <= 16000
