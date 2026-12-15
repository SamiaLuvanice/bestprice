import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from '../../App'
import { apiError, fakeApi, reply, sseStream, type Route } from '../../test/fakeApi'

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers() })

const at = '2026-12-03T12:00:00Z'
const capabilities = { enabled: true, provider: 'google', model: 'gemini-2.5-flash-lite', retention_days: 90, max_message_chars: 2000, user_daily_limit: 20, web_search: true }
const summary = (id: string) => ({ id, title: `Conversa ${id}`, kind: 'conversation', created_at: at, updated_at: at, expires_at: '2027-03-03T12:00:00Z' })
const unavailable = { status: 'unavailable', searched_at: at, sources: [], search_suggestions_html: null }
const done = (requestId: string, content: string, conversationId = 'c1') => ({
  conversation_id: conversationId, request_id: requestId, expires_at: '2027-03-03T12:00:00Z',
  user_message: { id: 'u1', role: 'user', content: 'Notebook até R$ 3.500', created_at: at, grounding: null },
  assistant_message: { id: 'a1', role: 'assistant', content, created_at: at, grounding: unavailable },
})

type Stream = ReturnType<typeof sseStream>

/** Assistente na conversa informada; cada envio abre um stream controlado pelo teste. */
function setup(path = '/app/assistant/c1', recovery?: Route, post?: Route) {
  const streams: Stream[] = []
  const fetch = fakeApi((url, init) => {
    if (url === '/api/auth/logout') return reply(204, null)
    if (url === '/api/ai/capabilities') return reply(200, capabilities)
    if (url.startsWith('/api/research?')) return reply(200, { items: [summary('c1'), summary('c2')], next_offset: null })
    if (url.startsWith('/api/ai/conversations/')) return reply(200, { ...summary(url.split('/').pop()!), messages: [] })
    if (url === '/api/ai/chat/stream') {
      if (post) return post(url, init)
      const stream = sseStream(init)
      streams.push(stream)
      return stream.response
    }
    if (url.startsWith('/api/ai/chat/requests/')) return recovery?.(url, init)
    return undefined
  })
  window.history.replaceState({}, '', path)
  render(<App />)
  return { fetch, streams }
}

async function sendMessage(text = 'Notebook até R$ 3.500') {
  await waitFor(() => expect(screen.getByRole('button', { name: 'Enviar mensagem' })).toBeEnabled())
  fireEvent.change(screen.getByLabelText('Sua mensagem'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
}

const announcer = () => document.getElementById('assistant-announcer')
const streamBodies = (fetch: ReturnType<typeof fakeApi>) =>
  fetch.mock.calls.filter(([url]) => url === '/api/ai/chat/stream').map(([, init]) => JSON.parse(String(init?.body)))

it('mostra etapas reais fora da região anunciada e só exibe a mensagem confirmada', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(announcer()).toHaveTextContent('Preparando uma resposta…'), { timeout: 2500 })
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('progress', { stage: 'generating' }))
  expect((await screen.findByText('Gerando resposta…')).closest('[aria-live]')).toBeNull()
  await act(async () => {
    streams[0].send('progress', { stage: 'verifying' })
    streams[0].send('delta', { text: 'Para estudar, prefira 16 GB.' })
  })
  expect(screen.getByText('Verificando resposta…')).toBeInTheDocument()
  expect(announcer()).toHaveTextContent('Preparando uma resposta…')
  expect(screen.queryByText(/Para estudar/)).not.toBeInTheDocument()
  act(() => { streams[0].send('done', done(streams[0].requestId, 'Para estudar, prefira 16 GB de memória.')); streams[0].close() })
  const messages = await screen.findByRole('region', { name: 'Mensagens da conversa' })
  expect(messages).not.toHaveAttribute('aria-live')
  expect(await within(messages).findByText('Para estudar, prefira 16 GB de memória.')).toBeInTheDocument()
  expect(announcer()).toHaveTextContent('Resposta de BestPrice IA: Para estudar, prefira 16 GB de memória.')
  expect(document.querySelector('[aria-busy="true"]')).not.toBeInTheDocument()
  expect(within(messages).getAllByText(/Para estudar/)).toHaveLength(1)
  expect(screen.getByLabelText('Sua mensagem')).toHaveValue('')
})

it('informa o recomeço sem busca somente após a confirmação da nova geração', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  await act(async () => {
    streams[0].send('progress', { stage: 'generating' })
    streams[0].send('reset', {})
    streams[0].send('progress', { stage: 'unknown' })
  })
  expect(screen.getByText('Gerando resposta…')).toBeInTheDocument()
  act(() => streams[0].send('progress', { stage: 'retrying_without_search' }))
  expect(await screen.findByText('Continuando sem pesquisa na web…')).toBeInTheDocument()
  act(() => { streams[0].send('done', done(streams[0].requestId, 'Sem busca, a resposta completa.')); streams[0].close() })
  expect(await screen.findByText('Sem busca, a resposta completa.')).toBeInTheDocument()
  expect(screen.getByRole('note')).toHaveTextContent('A pesquisa na web está indisponível agora; esta resposta não usou a web.')
})

it('oculta o texto parcial e mostra o erro do stream, conservando a mensagem', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  await act(async () => streams[0].send('delta', { text: 'Resposta incompleta' }))
  expect(screen.queryByText('Resposta incompleta')).not.toBeInTheDocument()
  act(() => { streams[0].send('error', { error: { status: 504, code: 'ai_timeout', message: 'A IA demorou para responder.', retry_after_seconds: null } }); streams[0].close() })
  expect(await screen.findByRole('alert')).toHaveTextContent('A IA demorou para responder.')
  expect(screen.queryByText('Resposta incompleta')).not.toBeInTheDocument()
  expect(screen.getByLabelText('Sua mensagem')).toHaveValue('Notebook até R$ 3.500')
})

it('recupera a mesma tentativa depois da queda com um único anúncio, sem reenviar', async () => {
  const result = vi.fn((url: string) => reply(200, done(url.split('/').pop()!, 'Resposta recuperada.')))
  const { fetch, streams } = setup(undefined, result)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Enviar mensagem' })).toBeEnabled())
  vi.useFakeTimers()
  fireEvent.change(screen.getByLabelText('Sua mensagem'), { target: { value: 'Notebook' } })
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  await act(async () => streams[0].close())
  expect(announcer()).toHaveTextContent(/^$/)
  expect(screen.getByLabelText('Sua mensagem')).toHaveAttribute('readonly')
  await act(() => vi.advanceTimersByTimeAsync(1000))
  expect(result).toHaveBeenCalledWith('/api/ai/chat/requests/' + streams[0].requestId, expect.objectContaining({ credentials: 'same-origin' }))
  expect(screen.getByText('Resposta recuperada.')).toBeInTheDocument()
  await act(() => vi.advanceTimersByTimeAsync(500))
  expect(announcer()).toHaveTextContent('Preparando uma resposta… Recuperando resposta… Resposta de BestPrice IA: Resposta recuperada.')
  expect(streamBodies(fetch)).toHaveLength(1)
})

it('conserva a chave no reenvio se a consulta de recuperação não encontrou a tentativa', async () => {
  const { fetch, streams } = setup(undefined, () => reply(404, apiError('research_not_found', 'Pesquisa não encontrada.')))
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  await act(async () => streams[0].send('delta', { text: 'Começo da resposta' }))
  expect(screen.queryByText('Começo da resposta')).not.toBeInTheDocument()
  vi.useFakeTimers()
  await act(async () => streams[0].close())
  await act(() => vi.advanceTimersByTimeAsync(1000))
  vi.useRealTimers()
  expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível confirmar a resposta. Tente novamente.')
  expect(screen.queryByText('Começo da resposta')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  await waitFor(() => expect(streams).toHaveLength(2))
  act(() => { streams[1].send('done', done(streams[1].requestId, 'Resposta salva.')); streams[1].close() })
  expect(await screen.findByText('Resposta salva.')).toBeInTheDocument()
  const bodies = streamBodies(fetch)
  expect(bodies).toHaveLength(2)
  expect(bodies[1].request_id).toBe(bodies[0].request_id)
})

it('mantém o request_id no reenvio quando o stream aberto traz dados inválidos', async () => {
  const { fetch, streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  await act(async () => streams[0].send('delta', { text: 'Começo da resposta' }))
  expect(screen.queryByText('Começo da resposta')).not.toBeInTheDocument()
  act(() => { streams[0].send('done', { conversation_id: 'c1' }); streams[0].close() })
  expect(await screen.findByRole('alert')).toHaveTextContent('A API respondeu com dados inválidos.')
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  await waitFor(() => expect(streams).toHaveLength(2))
  act(() => { streams[1].send('done', done(streams[1].requestId, 'Resposta salva.')); streams[1].close() })
  expect(await screen.findByText('Resposta salva.')).toBeInTheDocument()
  const bodies = streamBodies(fetch)
  expect(bodies).toHaveLength(2)
  expect(bodies[1].request_id).toBe(bodies[0].request_id)
})

it('não mostra trechos do envio anterior depois de trocar de conversa', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  await act(async () => streams[0].send('delta', { text: 'Trecho da conversa c1' }))
  expect(screen.queryByText('Trecho da conversa c1')).not.toBeInTheDocument()
  const user = userEvent.setup()
  await user.click(screen.getByRole('button', { name: 'Conversas recentes' }))
  await user.click(within(screen.getByRole('region', { name: 'Conversas recentes' })).getByRole('link', { name: /Conversa c2/ }))
  await waitFor(() => expect(window.location.pathname).toBe('/app/assistant/c2'))
  expect(await screen.findByRole('heading', { name: 'Conversa c2' })).toBeInTheDocument()
  act(() => { streams[0].send('delta', { text: ' e mais um trecho' }); streams[0].send('done', done(streams[0].requestId, 'Resposta da c1.')) })
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)) })
  expect(screen.queryByText(/Trecho da conversa c1|mais um trecho|Resposta da c1/)).not.toBeInTheDocument()
  expect(screen.queryByText('Preparando uma resposta…')).not.toBeInTheDocument()
  expect(streams[0].cancelled).toBe(true)
  await waitFor(() => expect(screen.getByLabelText('Sua mensagem')).toBeEnabled())
})

it('cancela a leitura do stream ao sair da tela do assistente', async () => {
  const { fetch, streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  await act(async () => streams[0].send('delta', { text: 'Trecho' }))
  expect(screen.queryByText('Trecho')).not.toBeInTheDocument()
  cleanup()
  const init = fetch.mock.calls.find(([url]) => url === '/api/ai/chat/stream')?.[1]
  expect(init?.signal?.aborted).toBe(true)
  expect(streams[0].cancelled).toBe(true)
})

it('encerra a sessão se a consulta autenticada retornar 401', async () => {
  const { streams } = setup(undefined, () => reply(401, apiError('unauthenticated', 'Entre para continuar.')))
  await sendMessage()
  vi.useFakeTimers()
  await act(async () => streams[0].close())
  await act(() => vi.advanceTimersByTimeAsync(1000))
  vi.useRealTimers()
  expect(await screen.findByLabelText('E-mail')).toBeInTheDocument()
  expect(announcer()).toBeNull()
})

it.each(['trocar de conversa', 'sair da conta'])('cancela a consulta e ignora conteúdo tardio ao %s', async (action) => {
  let respond!: (value: unknown) => void
  const { streams, fetch } = setup(undefined, () => new Promise((resolve) => { respond = resolve }))
  await sendMessage()
  vi.useFakeTimers()
  await act(async () => streams[0].close())
  await act(() => vi.advanceTimersByTimeAsync(1000))
  vi.useRealTimers()
  const query = fetch.mock.calls.find(([url]) => url.startsWith('/api/ai/chat/requests/'))
  expect(query?.[1]?.signal?.aborted).toBe(false)
  if (action === 'trocar de conversa') {
    fireEvent.click(screen.getByRole('button', { name: 'Conversas recentes' }))
    fireEvent.click(await screen.findByRole('link', { name: /Conversa c2/ }))
    await screen.findByRole('heading', { name: 'Conversa c2' })
  } else {
    fireEvent.click(screen.getByRole('button', { name: /Conta:/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Sair' }))
    await screen.findByLabelText('E-mail')
  }
  expect(query?.[1]?.signal?.aborted).toBe(true)
  await act(async () => respond(reply(200, done(streams[0].requestId, 'Resposta anterior.'))))
  expect(screen.queryByText(/Resposta anterior|Recuperando resposta/)).not.toBeInTheDocument()
  expect(streamBodies(fetch)).toHaveLength(1)
})

it('mantém o texto e a chave após o prazo global, liberando um novo envio manual', async () => {
  const { streams } = setup(undefined, () => Promise.reject(new TypeError('Failed to fetch')))
  const submit = await screen.findByRole('button', { name: 'Enviar mensagem' })
  await waitFor(() => expect(submit).toBeEnabled())
  vi.useFakeTimers()
  fireEvent.change(screen.getByLabelText('Sua mensagem'), { target: { value: 'Notebook até R$ 3.500' } })
  fireEvent.click(submit)
  await act(async () => streams[0].close())
  await act(() => vi.advanceTimersByTimeAsync(90_000))
  vi.useRealTimers()
  expect(screen.getByRole('alert')).toHaveTextContent('Não foi possível confirmar a resposta.')
  expect(screen.getByLabelText('Sua mensagem')).toHaveValue('Notebook até R$ 3.500')
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  expect(streams[1].requestId).toBe(streams[0].requestId)
})

it('troca a chave após conflito de conteúdo e só reenvia por ação manual', async () => {
  const recover = vi.fn()
  const { fetch } = setup(undefined, recover, () => reply(409, apiError('research_conflict', 'Conflito.')))
  await sendMessage()
  await screen.findByRole('alert')
  expect(recover).not.toHaveBeenCalled()
  expect(streamBodies(fetch)).toHaveLength(1)
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  await screen.findByRole('alert')
  const bodies = streamBodies(fetch)
  expect(bodies).toHaveLength(2)
  expect(bodies[1].request_id).not.toBe(bodies[0].request_id)
})

it('não consulta nem troca a chave ao repetir manualmente um POST 200 sem SSE válido', async () => {
  const recover = vi.fn()
  const { fetch } = setup(undefined, recover, () => Response.json({}))
  await sendMessage()
  expect(await screen.findByRole('alert')).toHaveTextContent('A API respondeu com dados inválidos.')
  expect(recover).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  const bodies = streamBodies(fetch)
  expect(bodies).toHaveLength(2)
  expect(bodies[1].request_id).toBe(bodies[0].request_id)
  await screen.findByRole('alert')
})
