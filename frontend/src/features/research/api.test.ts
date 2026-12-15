import { afterEach, expect, it, vi } from 'vitest'
import { ApiFailure } from '../../api'
import { apiError, fakeApi, reply } from '../../test/fakeApi'
import { researchApi } from './api'

afterEach(() => vi.unstubAllGlobals())

it('recusa capabilities inválida em vez de habilitar geração', async () => {
  fakeApi(() => reply(200, { enabled: 'true', provider: 'google', model: 'gemini-2.5-flash-lite', retention_days: 90, max_message_chars: 2000, user_daily_limit: 20 }))
  await expect(researchApi.capabilities()).rejects.toMatchObject({ code: 'invalid_response' })
})

it('recusa mensagem com papel fora do contrato', async () => {
  fakeApi(() => reply(200, { id: 'conversation-1', title: 'Pesquisa', created_at: '2026-10-26T00:00:00Z', updated_at: '2026-10-26T00:00:00Z', expires_at: '2027-01-24T00:00:00Z', messages: [{ id: 'm1', role: 'system', content: 'Texto', created_at: '2026-10-26T00:00:00Z' }] }))
  await expect(researchApi.conversation('conversation-1')).rejects.toMatchObject({ code: 'invalid_response' })
})

it('recusa análise de outra versão da comparação', async () => {
  fakeApi(() => reply(200, { id: 'comparison-1', title: 'Pesquisa', use_case: '', created_at: '2026-10-26T00:00:00Z', updated_at: '2026-10-26T00:00:00Z', expires_at: '2027-01-24T00:00:00Z', version: 2,
    products: [{ name: 'A', details: '', price: null, currency: 'BRL', url: null }, { name: 'B', details: '', price: null, currency: 'BRL', url: null }],
    analysis: { version: 1, content: 'Resultado antigo', created_at: '2026-10-26T00:00:00Z' } }))
  await expect(researchApi.comparison('comparison-1')).rejects.toMatchObject({ code: 'invalid_response' })
})

const at = '2026-11-04T12:00:00Z'
const searched = { status: 'searched', searched_at: at, sources: [{ title: 'Loja X', url: 'https://loja.example/produto' }], search_suggestions_html: '<div>Sugestões</div>' }
const unavailable = { status: 'unavailable', searched_at: at, sources: [], search_suggestions_html: null }
function conversationWith(assistant: Record<string, unknown>) {
  return { id: 'c1', title: 'Pesquisa', created_at: at, updated_at: at, expires_at: '2027-02-02T12:00:00Z',
    messages: [{ id: 'u1', role: 'user', content: 'Quanto custa?', created_at: at, grounding: null }, { id: 'a1', role: 'assistant', content: 'Cerca de R$ 100,00.', created_at: at, ...assistant }] }
}

it('aceita grounding pesquisado, indisponível e nulo no contrato da mensagem', async () => {
  fakeApi(() => reply(200, conversationWith({ grounding: searched })))
  expect((await researchApi.conversation('c1')).messages[1].grounding).toEqual(searched)
  fakeApi(() => reply(200, conversationWith({ grounding: unavailable })))
  expect((await researchApi.conversation('c1')).messages[1].grounding).toEqual(unavailable)
  fakeApi(() => reply(200, conversationWith({ grounding: null })))
  expect((await researchApi.conversation('c1')).messages[1].grounding).toBeNull()
})

it('trata ausência de grounding em respostas antigas como nulo', async () => {
  const old = conversationWith({})
  for (const item of old.messages) delete (item as Record<string, unknown>).grounding
  fakeApi(() => reply(200, old))
  const result = await researchApi.conversation('c1')
  expect(result.messages.map((item) => item.grounding)).toEqual([null, null])
})

it.each([
  ['fonte sem https', { ...searched, sources: [{ title: 'Loja', url: 'http://loja.example' }] }],
  ['fonte javascript', { ...searched, sources: [{ title: 'Loja', url: 'javascript:alert(1)' }] }],
  ['pesquisado sem fontes', { ...searched, sources: [] }],
  ['pesquisado sem sugestões', { ...searched, search_suggestions_html: null }],
  ['instante inválido', { ...searched, searched_at: '2026-11-04 12:00' }],
  ['indisponível com fontes', { ...unavailable, sources: searched.sources }],
  ['indisponível com sugestões', { ...unavailable, search_suggestions_html: '<div></div>' }],
  ['status desconhecido', { ...searched, status: 'cached' }],
])('recusa grounding fora do contrato: %s', async (_name, grounding) => {
  fakeApi(() => reply(200, conversationWith({ grounding })))
  await expect(researchApi.conversation('c1')).rejects.toMatchObject({ code: 'invalid_response' })
})

it('lê web_search das capabilities e assume falso quando ausente', async () => {
  const base = { enabled: true, provider: 'google', model: 'gemini-2.5-flash-lite', retention_days: 90, max_message_chars: 2000, user_daily_limit: 20 }
  fakeApi(() => reply(200, { ...base, web_search: true }))
  expect((await researchApi.capabilities()).web_search).toBe(true)
  fakeApi(() => reply(200, base))
  expect((await researchApi.capabilities()).web_search).toBe(false)
  fakeApi(() => reply(200, { ...base, web_search: 'sim' }))
  await expect(researchApi.capabilities()).rejects.toMatchObject({ code: 'invalid_response' })
})

// 0068 — POST /api/ai/chat/stream
const chatDone = {
  conversation_id: 'c1', request_id: 'r1', expires_at: '2027-02-02T12:00:00Z',
  user_message: { id: 'u1', role: 'user', content: 'Quanto custa?', created_at: at, grounding: null },
  assistant_message: { id: 'a1', role: 'assistant', content: 'Cerca de R$ 100,00.', created_at: at, grounding: unavailable },
}
function sse(raw: string, init: { status?: number; contentType?: string } = {}) {
  return new Response(raw, { status: init.status ?? 200, headers: { 'Content-Type': init.contentType ?? 'text/event-stream; charset=utf-8' } })
}
const block = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`
function handlers() {
  const seen: string[] = []
  return { seen, onDelta: (text: string) => seen.push(`delta:${text}`), onReset: () => seen.push('reset') }
}

it('envia o mesmo corpo do chat à rota de stream, repassa trechos e devolve o done validado', async () => {
  const fetch = fakeApi((url) => url === '/api/ai/chat/stream' ? sse(block('delta', { text: 'Cerca ' }) + block('reset', {}) + block('delta', { text: 'Cerca de ' }) + block('done', chatDone)) : undefined)
  const events = handlers()
  const result = await researchApi.chatStream('c1', 'r1', 'Quanto custa?', events)
  expect(result).toEqual(chatDone)
  expect(events.seen).toEqual(['delta:Cerca ', 'reset', 'delta:Cerca de '])
  const [url, init] = fetch.mock.calls[0]
  expect(url).toBe('/api/ai/chat/stream')
  expect(init).toMatchObject({ method: 'POST', credentials: 'same-origin' })
  expect(JSON.parse(String(init?.body))).toEqual({ conversation_id: 'c1', request_id: 'r1', message: 'Quanto custa?' })
})

it('trata erro HTTP antes do stream como os erros atuais da API', async () => {
  fakeApi((url) => url === '/api/ai/chat/stream' ? reply(429, apiError('ai_rate_limited', 'Limite diário atingido.', { retry_after_seconds: 60 })) : undefined)
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ status: 429, code: 'ai_rate_limited', message: 'Limite diário atingido.', retryAfterSeconds: 60 })
})

it('recusa 200 que não é text/event-stream', async () => {
  fakeApi((url) => url === '/api/ai/chat/stream' ? sse(JSON.stringify(chatDone), { contentType: 'application/json' }) : undefined)
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ code: 'invalid_response' })
})

// Depois do 200 o servidor pode ter concluído e salvo: falha de leitura usa status 0 para o reenvio manter o request_id.
it('recusa done fora do contrato do chat como falha depois de o stream abrir', async () => {
  fakeApi((url) => url === '/api/ai/chat/stream' ? sse(block('done', { ...chatDone, assistant_message: { ...chatDone.assistant_message, role: 'user' } })) : undefined)
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ status: 0, code: 'invalid_response' })
})

it('converte o evento error em falha com status, código, mensagem e espera', async () => {
  fakeApi((url) => url === '/api/ai/chat/stream' ? sse(block('delta', { text: 'Parcial' }) + block('error', { error: { status: 504, code: 'ai_timeout', message: 'A IA demorou para responder.', retry_after_seconds: null } })) : undefined)
  const failure = await researchApi.chatStream(null, 'r1', 'Oi', handlers()).catch((error: unknown) => error)
  expect(failure).toBeInstanceOf(ApiFailure)
  expect(failure).toMatchObject({ status: 504, code: 'ai_timeout', message: 'A IA demorou para responder.', retryAfterSeconds: null })
})

it('trata corpo encerrado sem evento final como falha de conexão', async () => {
  fakeApi((url) => url === '/api/ai/chat/stream' ? sse(block('delta', { text: 'Parcial' })) : undefined)
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ status: 0, code: 'network_error', message: 'Não foi possível conectar ao BestPrice. Tente novamente.' })
})

it('trata conexão interrompida no meio do stream como falha de conexão', async () => {
  const encoder = new TextEncoder()
  const body = new ReadableStream<Uint8Array>({
    pull(controller) { controller.enqueue(encoder.encode(block('delta', { text: 'Parcial' }))); controller.error(new TypeError('network error')) },
  })
  fakeApi((url) => url === '/api/ai/chat/stream' ? new Response(body, { headers: { 'Content-Type': 'text/event-stream' } }) : undefined)
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ status: 0, code: 'network_error' })
})

it('falha de rede antes da resposta segue a mensagem atual', async () => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ status: 0, code: 'network_error' })
})

it.each([
  ['progresso inválido', block('progress', { stage: 4 }) + block('done', chatDone)],
  ['identificador de envio divergente', block('done', { ...chatDone, request_id: 'outra' })],
  ['trecho com dados fora do contrato', block('delta', { text: 1 }) + block('done', chatDone)],
  ['evento com JSON inválido', 'event: delta\ndata: {texto\n\n'],
  ['error sem status HTTP válido', block('error', { error: { code: 'ai_timeout', message: 'Demorou.' } })],
])('recusa %s como falha depois de o stream abrir', async (_name, raw) => {
  fakeApi((url) => url === '/api/ai/chat/stream' ? sse(raw) : undefined)
  await expect(researchApi.chatStream(null, 'r1', 'Oi', handlers())).rejects.toMatchObject({ status: 0, code: 'invalid_response' })
})
