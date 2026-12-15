import { ApiFailure, networkFailure } from '../../api'
import { researchApi, type ChatStage } from './api'

export type SendStage = ChatStage | 'recovering'

function unconfirmed() {
  return new ApiFailure(0, 'unconfirmed', 'Não foi possível confirmar a resposta. Tente novamente.')
}

function remaining(deadline: number) {
  const ms = deadline - performance.now()
  if (ms <= 0) throw unconfirmed()
  return ms
}

// O tempo de silêncio renova a cada atividade. O prazo do envio inteiro permanece fixo.
// A corrida encerra a espera mesmo se o transporte demorar a reagir ao abort.
async function bounded<T>(
  signal: AbortSignal,
  deadline: number,
  silence: number,
  run: (signal: AbortSignal, activity: () => void) => Promise<T>,
): Promise<T> {
  signal.throwIfAborted()
  const controller = new AbortController()
  let timer: ReturnType<typeof setTimeout>
  const abort = () => controller.abort(signal.reason)
  const timeout = () => controller.abort(networkFailure())
  function activity() {
    if (controller.signal.aborted) return
    clearTimeout(timer)
    timer = setTimeout(timeout, Math.min(silence, remaining(deadline)))
  }
  const stopped = new Promise<never>((_, reject) => {
    controller.signal.addEventListener('abort', () => reject(controller.signal.reason), { once: true })
  })
  signal.addEventListener('abort', abort, { once: true })
  try {
    activity()
    const value = await Promise.race([run(controller.signal, activity), stopped])
    remaining(deadline)
    return value
  } finally {
    clearTimeout(timer!)
    signal.removeEventListener('abort', abort)
  }
}

function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const abort = () => { clearTimeout(timer); reject(signal.reason) }
    const timer = setTimeout(() => { signal.removeEventListener('abort', abort); resolve() }, ms)
    signal.addEventListener('abort', abort, { once: true })
  })
}

export async function sendChat(conversationId: string | null, requestId: string, text: string, onProgress: (stage: SendStage) => void, signal: AbortSignal) {
  const deadline = performance.now() + 90_000
  try {
    return await bounded(signal, deadline, 30_000, (stream, onActivity) =>
      researchApi.chatStream(conversationId, requestId, text, { onProgress, onActivity }, stream))
  } catch (failure) {
    if (signal.aborted || !(failure instanceof ApiFailure && failure.status === 0 && failure.code === 'network_error')) throw failure
  }
  remaining(deadline)
  onProgress('recovering')
  let backoff = 1000
  let minimum = 0
  for (;;) {
    signal.throwIfAborted()
    const delay = Math.max(backoff, minimum)
    const budget = remaining(deadline)
    await wait(Math.min(delay, budget), signal)
    // O timer pode arredondar a espera fracionária para baixo. Nunca encurtar Retry-After.
    if (delay >= budget) throw unconfirmed()
    signal.throwIfAborted()
    backoff = Math.min(backoff * 2, 8000)
    minimum = 0
    try {
      const value = await bounded(signal, deadline, 5000, (query) =>
        researchApi.chatRequest(conversationId, requestId, query))
      if (!('retryAfter' in value)) return value
      minimum = value.retryAfter * 1000
    } catch (failure) {
      if (failure instanceof ApiFailure && failure.status === 404) throw unconfirmed()
      if (signal.aborted || !(failure instanceof ApiFailure && failure.status === 0 && failure.code === 'network_error')) throw failure
    }
  }
}
