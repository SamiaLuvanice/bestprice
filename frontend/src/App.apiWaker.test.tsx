import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from './App'
import { wakeApiOrigin } from './auth/apiWaker'
import { apiError, fakeApi, reply } from './test/fakeApi'

// Spec 0062: a App liga o despertador às janelas da 0061; o pedido em si é testado em apiWaker.test.ts.
vi.mock('./auth/apiWaker', () => ({ wakeApiOrigin: vi.fn() }))

beforeEach(() => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] }) })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); vi.mocked(wakeApiOrigin).mockClear() })

function visitLogin() {
  window.history.replaceState({}, '', '/login')
  render(<App />)
}

it('AC01: com a API hibernando (429 do Render), /login aciona o despertador ao abrir a janela', async () => {
  fakeApi(() => reply(429, 'Too Many Requests'))
  visitLogin()
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
  expect(screen.getByRole('status')).toHaveTextContent('Ele pode estar iniciando')
  expect(wakeApiOrigin).toHaveBeenCalled()
  const callsAtOpen = vi.mocked(wakeApiOrigin).mock.calls.length
  // AC02: as novas tentativas da janela não acionam de novo.
  await act(async () => { await vi.advanceTimersByTimeAsync(30_000) })
  expect(wakeApiOrigin).toHaveBeenCalledTimes(callsAtOpen)
})

it('AC06: com a API respondendo, /login não aciona o despertador', async () => {
  fakeApi((url) => url === '/api/auth/me'
    ? reply(401, apiError('unauthenticated', 'Entre para continuar.'))
    : reply(200, { enabled: false }))
  visitLogin()
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000) })
  expect(screen.getByRole('heading', { name: 'Entrar na sua conta' })).toBeInTheDocument()
  expect(wakeApiOrigin).not.toHaveBeenCalled()
})

it('0064/AC01-AC02: cenário da Issue #348 — proxy instável depois do despertar, o aviso some sozinho', async () => {
  // Pedido direto responde aos 32 s; o proxy só estabiliza aos 86 s, depois da janela original (60 s).
  let resolveWake!: (answered: boolean) => void
  const wake = new Promise<boolean>((resolve) => { resolveWake = resolve })
  vi.mocked(wakeApiOrigin).mockReturnValue(wake)
  let proxyStable = false
  fakeApi((url) => !proxyStable ? reply(429, 'Too Many Requests')
    : url === '/api/auth/me' ? reply(401, apiError('unauthenticated', 'Entre para continuar.'))
      : reply(200, { enabled: true }))
  visitLogin()
  await act(async () => { await vi.advanceTimersByTimeAsync(32_000) })
  expect(screen.getByRole('status')).toHaveTextContent('Ele pode estar iniciando')
  await act(async () => { resolveWake(true); await vi.advanceTimersByTimeAsync(54_000) })
  proxyStable = true
  // Sem a 0064, a janela teria terminado aos 60 s com o aviso de erro na tela.
  await act(async () => { await vi.advanceTimersByTimeAsync(6_000) })
  expect(screen.getByRole('heading', { name: 'Entrar na sua conta' })).toBeInTheDocument()
  expect(screen.getByRole('status')).toBeEmptyDOMElement()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: /criar conta/i })).toBeInTheDocument()
  expect(wakeApiOrigin).toHaveBeenCalledTimes(2)
})

it('0064/AC01-AC02: em /cadastro, o despertar abre nova janela e o formulário aparece sozinho', async () => {
  let resolveWake!: (answered: boolean) => void
  vi.mocked(wakeApiOrigin).mockReturnValue(new Promise<boolean>((resolve) => { resolveWake = resolve }))
  let proxyStable = false
  fakeApi((url) => !proxyStable ? reply(429, 'Too Many Requests')
    : url === '/api/auth/me' ? reply(401, apiError('unauthenticated', 'Entre para continuar.'))
      : reply(200, { enabled: true }))
  window.history.replaceState({}, '', '/cadastro')
  render(<App />)
  await act(async () => { await vi.advanceTimersByTimeAsync(32_000) })
  await act(async () => { resolveWake(true); await vi.advanceTimersByTimeAsync(54_000) })
  proxyStable = true
  await act(async () => { await vi.advanceTimersByTimeAsync(6_000) })
  expect(screen.getByRole('heading', { name: 'Criar sua conta', level: 1 })).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(window.location.pathname).toBe('/cadastro')
})
