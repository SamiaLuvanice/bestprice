import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from '../../App'
import { fakeApi, reply, sseStream } from '../../test/fakeApi'

// 0069: anúncios da resposta em stream para leitores de tela.
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const at = '2026-12-03T12:00:00Z'
const capabilities = { enabled: true, provider: 'google', model: 'gemini-2.5-flash-lite', retention_days: 90, max_message_chars: 2000, user_daily_limit: 20, web_search: false }
const summary = (id: string) => ({ id, title: `Conversa ${id}`, kind: 'conversation', created_at: at, updated_at: at, expires_at: '2027-03-03T12:00:00Z' })
const unavailable = { status: 'unavailable', searched_at: at, sources: [], search_suggestions_html: null }
const message = (id: string, role: 'user' | 'assistant', content: string) => ({ id, role, content, created_at: at, grounding: role === 'assistant' ? unavailable : null })
const done = (content: string, conversationId: string) => ({
  conversation_id: conversationId, request_id: 'r1', expires_at: '2027-03-03T12:00:00Z',
  user_message: message('u1', 'user', 'Notebook até R$ 3.500'),
  assistant_message: message('a1', 'assistant', content),
})

type Stream = ReturnType<typeof sseStream>

function setup(path: string, history: Record<string, ReturnType<typeof message>[]> = {}, strict = false) {
  const streams: Stream[] = []
  const fetch = fakeApi((url) => {
    if (url === '/api/ai/capabilities') return reply(200, capabilities)
    if (url.startsWith('/api/research?')) return reply(200, { items: [summary('c1'), summary('c2')], next_offset: null })
    if (url.startsWith('/api/ai/conversations/')) { const id = url.split('/').pop()!; return reply(200, { ...summary(id), messages: history[id] ?? [] }) }
    if (url === '/api/ai/chat/stream') { const stream = sseStream(); streams.push(stream); return stream.response }
    return undefined
  })
  window.history.replaceState({}, '', path)
  render(strict ? <StrictMode><App /></StrictMode> : <App />)
  return { fetch, streams }
}

async function sendMessage(text = 'Notebook até R$ 3.500') {
  await waitFor(() => expect(screen.getByRole('button', { name: 'Enviar mensagem' })).toBeEnabled())
  fireEvent.change(screen.getByLabelText('Sua mensagem'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
}

const announcer = () => document.getElementById('assistant-announcer')
const liveText = () => Array.from(document.querySelectorAll('[aria-live], [role="status"], [role="log"], [role="alert"]')).map((node) => node.textContent ?? '').join(' | ')
const partial = () => document.querySelector('article[aria-label^="Resposta de BestPrice IA em andamento"]')

it.each([false, true])('anuncia a primeira resposta de uma conversa nova numa região que existe antes do conteúdo (StrictMode: %s)', async (strict) => {
  const { streams } = setup('/app/assistant', {}, strict)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Enviar mensagem' })).toBeEnabled())
  const region = announcer()
  expect(region).not.toBeNull()
  expect(region).toHaveAttribute('aria-live', 'polite')
  expect(region).toHaveTextContent(/^$/)
  await sendMessage()
  await waitFor(() => expect(region).toHaveTextContent('Preparando uma resposta…'))
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => streams[0].send('delta', { text: 'Trecho parcial' }))
  await waitFor(() => expect(partial()).toHaveTextContent('Trecho parcial'))
  expect(region).not.toHaveTextContent('Trecho parcial')
  expect(region).not.toHaveTextContent('Preparando uma resposta…')
  expect(partial()!.closest('[aria-live]')).toBeNull()
  expect(partial()!.closest('[aria-busy]')).toBeNull()
  act(() => { streams[0].send('done', done('Resposta completa da conversa nova.', 'c9')); streams[0].close() })
  await waitFor(() => expect(window.location.pathname).toBe('/app/assistant/c9'))
  expect(announcer()).toBe(region)
  expect(region).toHaveTextContent('Resposta completa da conversa nova.')
  expect(liveText().split('Resposta completa da conversa nova.')).toHaveLength(2)
})

it('não anuncia o histórico ao abrir uma conversa existente', async () => {
  setup('/app/assistant/c1', { c1: [message('u0', 'user', 'Pergunta antiga'), message('a0', 'assistant', 'Resposta antiga')] })
  expect(await screen.findByText('Resposta antiga')).toBeInTheDocument()
  expect(liveText()).not.toMatch(/Pergunta antiga|Resposta antiga/)
})

it('limpa o anúncio pendente e ignora o envio anterior ao trocar de conversa', async () => {
  const { streams } = setup('/app/assistant/c1')
  await sendMessage()
  await waitFor(() => expect(announcer()).toHaveTextContent('Preparando uma resposta…'))
  await waitFor(() => expect(streams).toHaveLength(1))
  const user = userEvent.setup()
  await user.click(screen.getByRole('button', { name: 'Conversas recentes' }))
  await user.click(within(screen.getByRole('region', { name: 'Conversas recentes' })).getByRole('link', { name: /Conversa c2/ }))
  expect(await screen.findByRole('heading', { name: 'Conversa c2' })).toBeInTheDocument()
  expect(announcer()).toHaveTextContent(/^$/)
  act(() => { streams[0].send('delta', { text: 'Trecho da c1' }); streams[0].send('done', done('Resposta da c1.', 'c1')) })
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)) })
  expect(announcer()).toHaveTextContent(/^$/)
  expect(liveText()).not.toMatch(/Trecho da c1|Resposta da c1/)
})

it('anuncia o erro do stream como alerta e limpa o anúncio pendente', async () => {
  const { streams } = setup('/app/assistant/c1')
  await sendMessage()
  await waitFor(() => expect(announcer()).toHaveTextContent('Preparando uma resposta…'))
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => { streams[0].send('error', { error: { status: 504, code: 'ai_timeout', message: 'A IA demorou para responder.', retry_after_seconds: null } }); streams[0].close() })
  expect(await screen.findByRole('alert')).toHaveTextContent('A IA demorou para responder.')
  expect(announcer()).toHaveTextContent(/^$/)
})

it('não traz anúncio antigo ao voltar ao assistente vindo de outra tela', async () => {
  const { streams } = setup('/app/assistant/c1')
  await sendMessage()
  await waitFor(() => expect(streams).toHaveLength(1))
  act(() => { streams[0].send('done', done('Resposta já anunciada.', 'c1')); streams[0].close() })
  await waitFor(() => expect(announcer()).toHaveTextContent('Resposta já anunciada.'))
  const user = userEvent.setup()
  await user.click(within(document.getElementById('research-navigation')!).getByRole('link', { name: 'Histórico' }))
  await waitFor(() => expect(window.location.pathname).toBe('/app/history'))
  expect(announcer()).toBeNull()
  await user.click(within(document.getElementById('research-navigation')!).getByRole('link', { name: 'Assistente IA' }))
  await waitFor(() => expect(announcer()).not.toBeNull())
  expect(announcer()).toHaveTextContent(/^$/)
})
