import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { apiError, fakeApi, reply, sseReply, type Route } from '../../test/fakeApi'
import { sendChat } from './sendChat'

beforeEach(() => { vi.useFakeTimers() })
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

const at = '2026-12-03T12:00:00Z'
const done = {
  conversation_id: 'c1', request_id: 'r1', expires_at: '2027-02-02T12:00:00Z',
  user_message: { id: 'u1', role: 'user', content: 'Quanto custa?', created_at: at, grounding: null },
  assistant_message: { id: 'a1', role: 'assistant', content: 'Ainda não sei.', created_at: at, grounding: null },
}
const pending = { request_id: 'r1', state: 'processing', retry_after_seconds: 2 }
const advance = (ms: number) => vi.advanceTimersByTimeAsync(ms)
const drop = () => Promise.reject(new TypeError('Failed to fetch'))

function send(consult: Route, post: Route = drop) {
  const controller = new AbortController()
  const progress = vi.fn()
  const check = vi.fn(consult)
  const fetch = fakeApi((url, init) => {
    if (url === '/api/ai/chat/stream') return post(url, init)
    if (url === '/api/ai/chat/requests/r1') return check(url, init)
  })
  const result = sendChat('c1', 'r1', 'Quanto custa?', progress, controller.signal).catch((error: unknown) => error)
  return { controller, progress, check, fetch, result }
}

it('recupera por GET após falha antes dos cabeçalhos e respeita a espera mínima e o recuo progressivo', async () => {
  const times: number[] = []
  const { fetch, result, progress } = send(() => {
    times.push(performance.now())
    switch (times.length) {
      case 1: return reply(202, pending)
      case 2: return Response.json(apiError('recovery_unavailable', 'Aguarde.', { retry_after_seconds: 2 }), { status: 503, headers: { 'Retry-After': '6' } })
      case 3: return drop()
      case 4: return reply(202, pending)
      default: return reply(200, done)
    }
  })
  await advance(25_000)
  expect(times).toEqual([1000, 3000, 9000, 17000, 25000])
  expect(await result).toEqual(done)
  expect(progress.mock.calls).toEqual([['recovering']])
  expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1)
})

it.each([
  [202, { ...pending, request_id: 'r2' }],
  [202, { ...pending, retry_after_seconds: -1 }],
  [200, { ...done, conversation_id: 'c2' }],
  [200, { ...done, request_id: 'r2' }],
  [201, done],
])('recusa consulta incompatível %i sem repetir', async (status, body) => {
  const { check, result } = send(() => reply(status, body))
  await advance(90_000)
  expect(await result).toMatchObject({ status: 0, code: 'invalid_response' })
  expect(check).toHaveBeenCalledTimes(1)
})

it.each([[503, 'research_unavailable'], [401, 'unauthenticated'], [422, 'ai_guardrail_blocked'], [504, 'ai_timeout']] as const)(
  'preserva erro definitivo de consulta %i %s', async (status, code) => {
    const { check, result } = send(() => reply(status, apiError(code, 'Erro definitivo.')))
    await advance(90_000)
    expect(await result).toMatchObject({ status, code })
    expect(check).toHaveBeenCalledTimes(1)
  },
)

it('não consulta após erro terminal do servidor', async () => {
  const { check, result } = send(() => reply(200, done), () => sseReply(['error', { error: { status: 504, code: 'ai_timeout', message: 'Tempo esgotado.' } }]))
  await advance(90_000)
  expect(await result).toMatchObject({ status: 504, code: 'ai_timeout' })
  expect(check).not.toHaveBeenCalled()
})

const stalled = () => new Promise<Response>(() => {})

it('desiste dos cabeçalhos em 30 s e de cada consulta travada em 5 s sem sobreposição', async () => {
  const { check, fetch, result, progress } = send(stalled, stalled)
  await advance(29_999)
  expect(progress).not.toHaveBeenCalled()
  await advance(1)
  expect(progress).toHaveBeenCalledWith('recovering')
  expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true)
  await advance(5999)
  expect(check).toHaveBeenCalledTimes(1)
  expect(check.mock.calls[0][1]?.signal?.aborted).toBe(false)
  await advance(1)
  expect(check.mock.calls[0][1]?.signal?.aborted).toBe(true)
  await advance(2000)
  expect(check).toHaveBeenCalledTimes(2)
  await advance(52_000)
  expect(await result).toMatchObject({ status: 0, code: 'unconfirmed' })
  expect(vi.getTimerCount()).toBe(0)
})

it('considera ping atividade e cancela apenas após 30 s de silêncio', async () => {
  let source!: ReadableStreamDefaultController<Uint8Array>
  const body = new ReadableStream<Uint8Array>({ start(c) { source = c } })
  const { progress, result } = send(() => reply(200, done), () => new Response(body, { headers: { 'Content-Type': 'text/event-stream' } }))
  await advance(15_000)
  source.enqueue(new TextEncoder().encode(': ping\n\n'))
  await advance(29_999)
  expect(progress).not.toHaveBeenCalled()
  await advance(1)
  expect(progress).toHaveBeenCalledWith('recovering')
  await advance(1000)
  expect(await result).toEqual(done)
  expect(vi.getTimerCount()).toBe(0)
})

it('encerra aos 90 s mesmo com a conexão ativa e descarta o sucesso tardio', async () => {
  let source!: ReadableStreamDefaultController<Uint8Array>
  const body = new ReadableStream<Uint8Array>({ start(c) { source = c } })
  const { check, fetch, result } = send(() => reply(200, done), () => new Response(body, { headers: { 'Content-Type': 'text/event-stream' } }))
  for (let i = 0; i < 5; i++) {
    await advance(15_000)
    source.enqueue(new TextEncoder().encode(': ping\n\n'))
  }
  await advance(15_000)
  expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true)
  expect(await result).toMatchObject({ code: 'unconfirmed' })
  expect(check).not.toHaveBeenCalled()
  expect(vi.getTimerCount()).toBe(0)
})

it('não inicia consulta além do limite para cumprir uma espera longa', async () => {
  const { check, result } = send(() => reply(202, { ...pending, retry_after_seconds: 100 }))
  await advance(90_000)
  expect(check).toHaveBeenCalledTimes(1)
  expect(vi.getTimerCount()).toBe(0)
  expect(await result).toMatchObject({ code: 'unconfirmed' })
})

it('não antecipa uma consulta se o prazo restante for fracionário e menor que Retry-After', async () => {
  const now = performance.now.bind(performance)
  let fraction = 0
  const clock = vi.spyOn(performance, 'now').mockImplementation(() => now() + fraction)
  try {
    const { check, result } = send(() => {
      fraction = 0.75
      return reply(202, { ...pending, retry_after_seconds: 100 })
    })
    await advance(90_000)
    expect(check).toHaveBeenCalledTimes(1)
    expect(await result).toMatchObject({ code: 'unconfirmed' })
  } finally {
    clock.mockRestore()
  }
})

it.each([500, 1500])('cancela o envio durante a recuperação após %i ms', async (elapsed) => {
  const { controller, check, result } = send(stalled)
  await advance(elapsed)
  controller.abort()
  await advance(100_000)
  expect(check).toHaveBeenCalledTimes(elapsed < 1000 ? 0 : 1)
  expect(vi.getTimerCount()).toBe(0)
  await result
})
