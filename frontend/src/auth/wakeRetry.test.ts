import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiFailure } from '../api'
import { deferred } from '../test/fakeApi'
import { isUnavailable, MAX_RETRIES, useWakeRetry, WINDOW_MS } from './wakeRetry'

// 0061/AC15: a demora de 5 s, a janela de 60 s e os atrasos são controlados por timers falsos.
beforeEach(() => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] }) })
afterEach(() => { vi.useRealTimers() })

/** Avança o relógio falso e deixa as promessas pendentes do React assentarem. */
async function advance(ms = 0) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms) })
}

const unavailable = () => new ApiFailure(0, 'network_error', 'Não foi possível conectar ao BestPrice. Tente novamente.')

describe('isUnavailable (tabela de classificação do plan 0061)', () => {
  it.each([
    ['falha de rede', new ApiFailure(0, 'network_error', 'x'), true],
    ['429 do Render sem envelope', new ApiFailure(429, 'api_error', 'x'), true],
    ['corpo fora do contrato', new ApiFailure(200, 'invalid_response', 'x'), true],
    ['502 sem envelope', new ApiFailure(502, 'api_error', 'x'), true],
    ['503 com envelope da API', new ApiFailure(503, 'database_unavailable', 'x'), true],
    ['erro fora do cliente da API', new TypeError('boom'), true],
    ['401 com envelope', new ApiFailure(401, 'unauthenticated', 'x'), false],
    ['403 com envelope', new ApiFailure(403, 'forbidden', 'x'), false],
    ['429 de limite da própria API', new ApiFailure(429, 'login_rate_limited', 'x'), false],
  ])('%s → %s', (_case, failure, expected) => {
    expect(isUnavailable(failure)).toBe(expected)
  })
})

describe('useWakeRetry', () => {
  it('decide com o valor quando a consulta responde', async () => {
    const fetcher = vi.fn(() => Promise.resolve('ok'))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    expect(result.current.phase).toBe('loading')
    await advance()
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBe('ok')
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('erro definitivo (4xx com envelope) decide sem novas tentativas', async () => {
    const failure = new ApiFailure(403, 'forbidden', 'Proibido.')
    const fetcher = vi.fn(() => Promise.reject(failure))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance()
    expect(result.current.phase).toBe('settled')
    expect(result.current.error).toBe(failure)
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('passa a waking após 5 s sem resposta e não abre outra requisição em paralelo', async () => {
    const pending = deferred<string>()
    const fetcher = vi.fn(() => pending.promise)
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance(4_999)
    expect(result.current.phase).toBe('loading')
    await advance(1)
    expect(result.current.phase).toBe('waking')
    await advance(20_000)
    expect(fetcher).toHaveBeenCalledOnce()
    await act(async () => { pending.resolve('acordou') })
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBe('acordou')
  })

  it('repete com atrasos crescentes de pelo menos 2 s, no máximo 6 vezes, e esgota no fim da janela', async () => {
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance()
    expect(result.current.phase).toBe('waking')
    expect(fetcher).toHaveBeenCalledTimes(1)
    await advance(1_999)
    expect(fetcher).toHaveBeenCalledTimes(1)
    await advance(1)
    expect(fetcher).toHaveBeenCalledTimes(2)
    // Atrasos seguintes: 4 s, 8 s, 12 s, 15 s e 15 s (soma 56 s desde a primeira falha).
    for (const [delay, calls] of [[4_000, 3], [8_000, 4], [12_000, 5], [15_000, 6], [15_000, 7]] as const) {
      await advance(delay - 1)
      expect(fetcher).toHaveBeenCalledTimes(calls - 1)
      await advance(1)
      expect(fetcher).toHaveBeenCalledTimes(calls)
    }
    expect(fetcher).toHaveBeenCalledTimes(1 + MAX_RETRIES)
    // 56 s desde a primeira falha: sem tentativas restantes, mas a janela de 60 s ainda corre.
    expect(result.current.phase).toBe('waking')
    await advance(3_999)
    expect(result.current.phase).toBe('waking')
    await advance(1)
    expect(result.current.phase).toBe('exhausted')
    expect(result.current.error).toBeInstanceOf(ApiFailure)
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledTimes(1 + MAX_RETRIES)
  })

  it('encerra a janela aos 60 s mesmo com uma tentativa sem resposta', async () => {
    let call = 0
    const hanging = deferred<string>()
    const fetcher = vi.fn(() => ++call === 1 ? Promise.reject(unavailable()) : hanging.promise)
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance(2_000)
    expect(fetcher).toHaveBeenCalledTimes(2)
    expect(result.current.phase).toBe('waking')
    await advance(WINDOW_MS - 2_001)
    expect(result.current.phase).toBe('waking')
    await advance(1)
    expect(result.current.phase).toBe('exhausted')
    expect(fetcher).toHaveBeenCalledTimes(2)
    // A requisição em voo ainda pode decidir: a API acordou depois da janela.
    await act(async () => { hanging.resolve('tarde') })
    expect(result.current.phase).toBe('settled')
  })

  it('retry() abre uma nova janela depois de esgotada', async () => {
    let awake = false
    const fetcher = vi.fn(() => awake ? Promise.resolve('ok') : Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance(WINDOW_MS)
    expect(result.current.phase).toBe('exhausted')
    awake = true
    act(() => result.current.retry())
    expect(result.current.phase).toBe('loading')
    await advance()
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBe('ok')
  })

  it('settle() decide por fora e ignora a resposta atrasada', async () => {
    const pending = deferred<string>()
    const fetcher = vi.fn(() => pending.promise)
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance(6_000)
    expect(result.current.phase).toBe('waking')
    act(() => result.current.settle('login'))
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBe('login')
    await act(async () => { pending.resolve('atrasada') })
    expect(result.current.value).toBe('login')
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('inativo não agenda novas tentativas; ao reativar começa uma nova janela', async () => {
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result, rerender } = renderHook(({ active }) => useWakeRetry(fetcher, { active }),
      { initialProps: { active: true } })
    await advance()
    expect(fetcher).toHaveBeenCalledTimes(1)
    rerender({ active: false })
    await advance(WINDOW_MS * 2)
    expect(fetcher).toHaveBeenCalledTimes(1)
    expect(result.current.phase).not.toBe('settled')
    rerender({ active: true })
    await advance()
    expect(fetcher).toHaveBeenCalledTimes(2)
    // A nova janela tem a própria contagem: a próxima tentativa volta ao atraso de 2 s.
    await advance(2_000)
    expect(fetcher).toHaveBeenCalledTimes(3)
  })

  it('começando inativo (landing) consulta uma vez e não abre janela', async () => {
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    renderHook(() => useWakeRetry(fetcher, { active: false }))
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })
})

describe('useWakeRetry: correções pós-revisão (R1)', () => {
  it('I1: markAwake() encerra a janela e o aviso, mas a requisição em voo ainda decide', async () => {
    const pending = deferred<string>()
    const fetcher = vi.fn(() => pending.promise)
    const { result } = renderHook(() => useWakeRetry<string | null>(fetcher, { active: true }))
    await advance(6_000)
    expect(result.current.phase).toBe('waking')
    act(() => result.current.markAwake(null))
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBeNull()
    await act(async () => { pending.resolve('sessao') })
    expect(result.current.value).toBe('sessao')
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('I1: depois de markAwake(), uma falha atrasada não reabre a janela nem o aviso', async () => {
    const pending = deferred<string>()
    const fetcher = vi.fn(() => pending.promise)
    const { result } = renderHook(() => useWakeRetry<string | null>(fetcher, { active: true }))
    await advance(6_000)
    act(() => result.current.markAwake(null))
    await act(async () => { pending.reject(unavailable()) })
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBeNull()
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('S1: retry() com requisição em voo reinicia a janela sem abrir outra em paralelo', async () => {
    const pending = deferred<string>()
    const fetcher = vi.fn(() => pending.promise)
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance(6_000)
    expect(result.current.phase).toBe('waking')
    act(() => result.current.retry())
    expect(result.current.phase).toBe('loading')
    expect(fetcher).toHaveBeenCalledOnce()
    await advance(4_999)
    expect(result.current.phase).toBe('loading')
    await advance(1)
    expect(result.current.phase).toBe('waking')
    await act(async () => { pending.resolve('ok') })
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBe('ok')
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('S2: a janela esgotada mostra a falha mais recente, não a primeira', async () => {
    let call = 0
    const fetcher = vi.fn(() => Promise.reject(++call === 1
      ? unavailable() : new ApiFailure(503, 'database_unavailable', 'Banco indisponível.')))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true }))
    await advance(WINDOW_MS)
    expect(result.current.phase).toBe('exhausted')
    expect((result.current.error as ApiFailure).message).toBe('Banco indisponível.')
  })
})

describe('useWakeRetry: onWindowOpen (spec 0062)', () => {
  it('AC01/AC02: chama uma vez ao abrir a janela, não nas novas tentativas, e de novo após retry()', async () => {
    const onWindowOpen = vi.fn()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen }))
    await advance()
    expect(onWindowOpen).toHaveBeenCalledOnce()
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledTimes(MAX_RETRIES + 1)
    expect(onWindowOpen).toHaveBeenCalledOnce()
    act(() => { result.current.retry() })
    await advance()
    expect(onWindowOpen).toHaveBeenCalledTimes(2)
  })

  it('AC01: a demora de 5 s também abre a janela e chama uma vez', async () => {
    const onWindowOpen = vi.fn()
    const pending = deferred<string>()
    renderHook(() => useWakeRetry(() => pending.promise, { active: true, onWindowOpen }))
    await advance(4_999)
    expect(onWindowOpen).not.toHaveBeenCalled()
    await advance(1)
    expect(onWindowOpen).toHaveBeenCalledOnce()
  })

  it('AC02: retry() com requisição em voo abre uma nova janela e chama uma única vez', async () => {
    const onWindowOpen = vi.fn()
    const pending = deferred<string>()
    const { result } = renderHook(() => useWakeRetry(() => pending.promise, { active: true, onWindowOpen }))
    await advance(5_000)
    expect(onWindowOpen).toHaveBeenCalledOnce()
    act(() => { result.current.retry() })
    await advance(5_000)
    expect(onWindowOpen).toHaveBeenCalledTimes(2)
    await act(async () => { pending.reject(unavailable()) })
    expect(onWindowOpen).toHaveBeenCalledTimes(2)
  })

  it('AC02: ao voltar a uma tela do escopo sem decisão, a nova janela chama de novo', async () => {
    const onWindowOpen = vi.fn()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { rerender } = renderHook(({ active }) => useWakeRetry(fetcher, { active, onWindowOpen }), { initialProps: { active: true } })
    await advance()
    expect(onWindowOpen).toHaveBeenCalledOnce()
    rerender({ active: false })
    await advance(WINDOW_MS)
    expect(onWindowOpen).toHaveBeenCalledOnce()
    rerender({ active: true })
    await advance()
    expect(onWindowOpen).toHaveBeenCalledTimes(2)
  })

  it('AC06: com a API respondendo, não chama', async () => {
    const onWindowOpen = vi.fn()
    renderHook(() => useWakeRetry(() => Promise.resolve('ok'), { active: true, onWindowOpen }))
    await advance(WINDOW_MS)
    expect(onWindowOpen).not.toHaveBeenCalled()
  })

  it('inativo (landing) não abre janela nem chama', async () => {
    const onWindowOpen = vi.fn()
    renderHook(() => useWakeRetry(() => Promise.reject(unavailable()), { active: false, onWindowOpen }))
    await advance(WINDOW_MS)
    expect(onWindowOpen).not.toHaveBeenCalled()
  })
})

describe('useWakeRetry: janela após o despertar (spec 0064)', () => {
  it('AC01/AC02: despertar com a janela em curso tenta já e reinicia o relógio de 60 s', async () => {
    const wake = deferred<boolean>()
    const onWindowOpen = vi.fn(() => wake.promise)
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen }))
    await advance(32_000)
    const callsBefore = fetcher.mock.calls.length
    await act(async () => { wake.resolve(true) })
    await advance()
    // AC01: tentativa imediata, sem novo pedido direto.
    expect(fetcher).toHaveBeenCalledTimes(callsBefore + 1)
    expect(onWindowOpen).toHaveBeenCalledOnce()
    // A janela original terminaria aos 60 s; a nova vai até 32 s + 60 s.
    await advance(59_999)
    expect(result.current.phase).toBe('waking')
    expect(fetcher).toHaveBeenCalledTimes(callsBefore + 1 + MAX_RETRIES)
    await advance(1)
    expect(result.current.phase).toBe('exhausted')
    // AC03: a nova janela não pede outro despertar nem abre outra janela.
    expect(onWindowOpen).toHaveBeenCalledOnce()
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledTimes(callsBefore + 1 + MAX_RETRIES)
  })

  it('AC01/AC02: depois da janela esgotada, o despertar volta a waking e o aviso some com a resposta', async () => {
    const wake = deferred<boolean>()
    let awake = false
    const fetcher = vi.fn(() => awake ? Promise.resolve('ok') : Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen: () => wake.promise }))
    await advance(WINDOW_MS)
    expect(result.current.phase).toBe('exhausted')
    await act(async () => { wake.resolve(true) })
    await advance()
    expect(result.current.phase).toBe('waking')
    awake = true
    await advance(2_000)
    expect(result.current.phase).toBe('settled')
    expect(result.current.value).toBe('ok')
  })

  it('AC03: com uma requisição em voo, o despertar não abre outra em paralelo', async () => {
    const wake = deferred<boolean>()
    const pending = deferred<string>()
    const fetcher = vi.fn(() => pending.promise)
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen: () => wake.promise }))
    await advance(5_000)
    await act(async () => { wake.resolve(true) })
    await advance(WINDOW_MS - 1)
    expect(fetcher).toHaveBeenCalledOnce()
    expect(result.current.phase).toBe('waking')
    await act(async () => { pending.resolve('ok') })
    expect(result.current.phase).toBe('settled')
  })

  it('AC04: despertar sem resposta não abre nova janela', async () => {
    const wake = deferred<boolean>()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen: () => wake.promise }))
    await advance(30_000)
    await act(async () => { wake.resolve(false) })
    await advance(30_000)
    expect(result.current.phase).toBe('exhausted')
    expect(fetcher).toHaveBeenCalledTimes(1 + MAX_RETRIES)
  })

  it('AC05: consulta decidida por fora ignora o despertar', async () => {
    const wake = deferred<boolean>()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry<string>(fetcher, { active: true, onWindowOpen: () => wake.promise }))
    await advance(10_000)
    act(() => result.current.settle('login'))
    const calls = fetcher.mock.calls.length
    await act(async () => { wake.resolve(true) })
    await advance(WINDOW_MS)
    expect(result.current.phase).toBe('settled')
    expect(fetcher).toHaveBeenCalledTimes(calls)
  })

  it('AC05: fora do escopo (inativo), o despertar não tenta de novo', async () => {
    const wake = deferred<boolean>()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { rerender } = renderHook(({ active }) => useWakeRetry(fetcher, { active, onWindowOpen: () => wake.promise }),
      { initialProps: { active: true } })
    await advance()
    rerender({ active: false })
    await act(async () => { wake.resolve(true) })
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })

  // Com o despertador real, retry() durante o pedido direto recebe a mesma promessa e é reiniciado por ela;
  // aqui a janela nova tem outro pedido, e o resultado do anterior não vale para ela.
  it('o despertar pedido por uma janela já substituída por retry() é ignorado', async () => {
    const oldWake = deferred<boolean>()
    const newWake = deferred<boolean>()
    const onWindowOpen = vi.fn().mockReturnValueOnce(oldWake.promise).mockReturnValue(newWake.promise)
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen }))
    await advance(WINDOW_MS)
    act(() => result.current.retry())
    await advance()
    const calls = fetcher.mock.calls.length
    await act(async () => { oldWake.resolve(true) })
    await advance()
    expect(fetcher).toHaveBeenCalledTimes(calls)
  })

  it('AC01/AC03: requisição em voo que falha depois do despertar agenda as tentativas da janela nova', async () => {
    const wake = deferred<boolean>()
    const pending = deferred<string>()
    let call = 0
    const fetcher = vi.fn(() => ++call === 1 ? pending.promise : Promise.reject(unavailable()))
    const onWindowOpen = vi.fn(() => wake.promise)
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen }))
    await advance(30_000)
    await act(async () => { wake.resolve(true) })
    await advance(20_000)
    expect(fetcher).toHaveBeenCalledOnce()
    // Aos 50 s a requisição em voo falha: as tentativas seguem os atrasos (52, 56, 64 e 76 s) e a
    // janela nova, não a antiga (60 s), decide o fim: 30 s + 60 s = 90 s.
    await act(async () => { pending.reject(unavailable()) })
    await advance(10_000)
    expect(result.current.phase).toBe('waking')
    await advance(29_999)
    expect(result.current.phase).toBe('waking')
    expect(fetcher).toHaveBeenCalledTimes(5)
    await advance(1)
    expect(result.current.phase).toBe('exhausted')
    expect(onWindowOpen).toHaveBeenCalledOnce()
  })

  it('AC05: depois de markAwake(), o despertar não reabre a janela', async () => {
    const wake = deferred<boolean>()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry<string | null>(fetcher, { active: true, onWindowOpen: () => wake.promise }))
    await advance(10_000)
    act(() => result.current.markAwake(null))
    const calls = fetcher.mock.calls.length
    await act(async () => { wake.resolve(true) })
    await advance(WINDOW_MS)
    expect(result.current.phase).toBe('settled')
    expect(fetcher).toHaveBeenCalledTimes(calls)
  })

  it('AC05: desmontado, o despertar não consulta', async () => {
    const wake = deferred<boolean>()
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { unmount } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen: () => wake.promise }))
    await advance()
    unmount()
    await act(async () => { wake.resolve(true) })
    await advance(WINDOW_MS)
    expect(fetcher).toHaveBeenCalledOnce()
  })

  it('promessa de onWindowOpen rejeitada não altera a janela', async () => {
    const fetcher = vi.fn(() => Promise.reject(unavailable()))
    const { result } = renderHook(() => useWakeRetry(fetcher, { active: true, onWindowOpen: () => Promise.reject(new Error('x')) }))
    await advance(WINDOW_MS)
    expect(result.current.phase).toBe('exhausted')
    expect(fetcher).toHaveBeenCalledTimes(1 + MAX_RETRIES)
  })
})
