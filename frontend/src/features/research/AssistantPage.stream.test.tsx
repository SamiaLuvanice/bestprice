import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from '../../App'
import { fakeApi, reply, sseStream } from '../../test/fakeApi'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const at = '2026-12-03T12:00:00Z'
const capabilities = { enabled: true, provider: 'google', model: 'gemini-2.5-flash-lite', retention_days: 90, max_message_chars: 2000, user_daily_limit: 20, web_search: true }
const summary = (id: string) => ({ id, title: `Conversa ${id}`, kind: 'conversation', created_at: at, updated_at: at, expires_at: '2027-03-03T12:00:00Z' })
const unavailable = { status: 'unavailable', searched_at: at, sources: [], search_suggestions_html: null }
const done = (content: string, conversationId = 'c1') => ({
  conversation_id: conversationId, request_id: 'r1', expires_at: '2027-03-03T12:00:00Z',
  user_message: { id: 'u1', role: 'user', content: 'Notebook até R$ 3.500', created_at: at, grounding: null },
  assistant_message: { id: 'a1', role: 'assistant', content, created_at: at, grounding: unavailable },
})

type Stream = ReturnType<typeof sseStream>

/** Assistente na conversa informada; cada envio abre um stream controlado pelo teste. */
function setup(path = '/app/assistant/c1') {
  const streams: Stream[] = []
  const fetch = fakeApi((url) => {
    if (url === '/api/ai/capabilities') return reply(200, capabilities)
    if (url.startsWith('/api/research?')) return reply(200, { items: [summary('c1'), summary('c2')], next_offset: null })
    if (url.startsWith('/api/ai/conversations/')) return reply(200, { ...summary(url.split('/').pop()!), messages: [] })
    if (url === '/api/ai/chat/stream') { const stream = sseStream(); streams.push(stream); return stream.response }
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

const partial = () => document.querySelector('article[aria-label^="Resposta de BestPrice IA em andamento"]')
const announcer = () => document.getElementById('assistant-announcer')
const streamBodies = (fetch: ReturnType<typeof fakeApi>) =>
  fetch.mock.calls.filter(([url]) => url === '/api/ai/chat/stream').map(([, init]) => JSON.parse(String(init?.body)))

it('mostra a resposta aos poucos fora da região anunciada e anuncia só a mensagem salva', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(announcer()).toHaveTextContent('Preparando uma resposta…'))
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Para estudar, ' }))
  await waitFor(() => expect(partial()).toHaveTextContent('Para estudar,'))
  expect(screen.queryByText('Preparando uma resposta…')).not.toBeInTheDocument()
  expect(partial()!.closest('[aria-live]')).toBeNull()
  act(() => streams[0].send('delta', { text: 'prefira 16 GB.' }))
  await waitFor(() => expect(partial()).toHaveTextContent('Para estudar, prefira 16 GB.'))
  act(() => { streams[0].send('done', done('Para estudar, prefira 16 GB de memória.')); streams[0].close() })
  const messages = await screen.findByRole('region', { name: 'Mensagens da conversa' })
  expect(messages).not.toHaveAttribute('aria-live')
  expect(await within(messages).findByText('Para estudar, prefira 16 GB de memória.')).toBeInTheDocument()
  expect(announcer()).toHaveTextContent('Resposta de BestPrice IA: Para estudar, prefira 16 GB de memória.')
  expect(partial()).toBeNull()
  expect(document.querySelector('[aria-busy="true"]')).not.toBeInTheDocument()
  expect(within(messages).getAllByText(/Para estudar/)).toHaveLength(1)
  expect(screen.getByLabelText('Sua mensagem')).toHaveValue('')
})

it('descarta o texto parcial no recomeço sem busca na web', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Com busca na web' }))
  await waitFor(() => expect(partial()).toHaveTextContent('Com busca na web'))
  act(() => streams[0].send('reset', {}))
  await waitFor(() => expect(screen.queryByText('Com busca na web')).not.toBeInTheDocument())
  expect(screen.getByText('Preparando uma resposta…')).toBeInTheDocument()
  act(() => streams[0].send('delta', { text: 'Sem busca' }))
  await waitFor(() => expect(partial()?.querySelector('p')).toHaveTextContent(/^Sem busca$/))
  act(() => { streams[0].send('done', done('Sem busca, a resposta completa.')); streams[0].close() })
  expect(await screen.findByText('Sem busca, a resposta completa.')).toBeInTheDocument()
  expect(screen.getByRole('note')).toHaveTextContent('A pesquisa na web está indisponível agora; esta resposta não usou a web.')
})

it('remove o texto parcial e mostra o erro do stream, conservando a mensagem', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Resposta incompleta' }))
  await waitFor(() => expect(partial()).toBeInTheDocument())
  act(() => { streams[0].send('error', { error: { status: 504, code: 'ai_timeout', message: 'A IA demorou para responder.', retry_after_seconds: null } }); streams[0].close() })
  expect(await screen.findByRole('alert')).toHaveTextContent('A IA demorou para responder.')
  expect(screen.queryByText('Resposta incompleta')).not.toBeInTheDocument()
  expect(partial()).toBeNull()
  expect(screen.getByLabelText('Sua mensagem')).toHaveValue('Notebook até R$ 3.500')
})

it('mostra falha de conexão quando o stream cai e repete com o mesmo request_id', async () => {
  const { fetch, streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Começo da resposta' }))
  await waitFor(() => expect(partial()).toBeInTheDocument())
  act(() => streams[0].close())
  expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível conectar ao BestPrice. Tente novamente.')
  expect(screen.queryByText('Começo da resposta')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  await waitFor(() => expect(streams).toHaveLength(2))
  act(() => { streams[1].send('done', done('Resposta salva.')); streams[1].close() })
  expect(await screen.findByText('Resposta salva.')).toBeInTheDocument()
  const bodies = streamBodies(fetch)
  expect(bodies).toHaveLength(2)
  expect(bodies[1].request_id).toBe(bodies[0].request_id)
})

it('mantém o request_id no reenvio quando o stream aberto traz dados inválidos', async () => {
  const { fetch, streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Começo da resposta' }))
  await waitFor(() => expect(partial()).toBeInTheDocument())
  act(() => { streams[0].send('done', { conversation_id: 'c1' }); streams[0].close() })
  expect(await screen.findByRole('alert')).toHaveTextContent('A API respondeu com dados inválidos.')
  expect(partial()).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
  await waitFor(() => expect(streams).toHaveLength(2))
  act(() => { streams[1].send('done', done('Resposta salva.')); streams[1].close() })
  expect(await screen.findByText('Resposta salva.')).toBeInTheDocument()
  const bodies = streamBodies(fetch)
  expect(bodies).toHaveLength(2)
  expect(bodies[1].request_id).toBe(bodies[0].request_id)
})

it('não mostra trechos do envio anterior depois de trocar de conversa', async () => {
  const { streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Trecho da conversa c1' }))
  await waitFor(() => expect(partial()).toBeInTheDocument())
  const user = userEvent.setup()
  await user.click(screen.getByRole('button', { name: 'Conversas recentes' }))
  await user.click(within(screen.getByRole('region', { name: 'Conversas recentes' })).getByRole('link', { name: /Conversa c2/ }))
  await waitFor(() => expect(window.location.pathname).toBe('/app/assistant/c2'))
  expect(await screen.findByRole('heading', { name: 'Conversa c2' })).toBeInTheDocument()
  act(() => { streams[0].send('delta', { text: ' e mais um trecho' }); streams[0].send('done', done('Resposta da c1.')) })
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)) })
  expect(screen.queryByText(/Trecho da conversa c1|mais um trecho|Resposta da c1/)).not.toBeInTheDocument()
  expect(partial()).toBeNull()
  expect(screen.queryByText('Preparando uma resposta…')).not.toBeInTheDocument()
  expect(streams[0].cancelled).toBe(true)
  await waitFor(() => expect(screen.getByLabelText('Sua mensagem')).toBeEnabled())
})

it('cancela a leitura do stream ao sair da tela do assistente', async () => {
  const { fetch, streams } = setup()
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Trecho' }))
  await waitFor(() => expect(partial()).toBeInTheDocument())
  cleanup()
  const init = fetch.mock.calls.find(([url]) => url === '/api/ai/chat/stream')?.[1]
  expect(init?.signal?.aborted).toBe(true)
  expect(streams[0].cancelled).toBe(true)
})
