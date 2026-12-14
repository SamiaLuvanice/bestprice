/** Evento Server-Sent Events já montado: nome (`message` quando ausente) e linhas `data:` unidas por `\n`. */
export type SseEvent = { event: string; data: string }

/**
 * Lê um corpo `text/event-stream` de forma incremental (spec 0068). Blocos e linhas podem chegar
 * partidos entre pedaços da rede; o UTF-8 é decodificado em modo stream; comentários (`: ping`)
 * são ignorados. Um bloco sem a linha em branco final é descartado, como no padrão SSE. Com o
 * `signal` abortado, a leitura é cancelada e nenhum evento novo é entregue.
 */
export async function* readEvents(body: ReadableStream<Uint8Array>, signal?: AbortSignal, onActivity?: () => void): AsyncGenerator<SseEvent> {
  const reader = body.getReader()
  const cancel = () => { void reader.cancel().catch(() => undefined) }
  signal?.addEventListener('abort', cancel, { once: true })
  const decoder = new TextDecoder()
  let buffer = ''
  let event = ''
  let data: string[] = []
  try {
    for (;;) {
      if (signal?.aborted) return
      const { value, done } = await reader.read()
      if (signal?.aborted) return
      if (value?.byteLength) onActivity?.() // Inclui o ping, que não gera evento para a interface.
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true })
      for (;;) {
        const end = buffer.search(/[\r\n]/)
        // Um `\r` no fim pode ser a primeira metade de um `\r\n` que ainda não chegou.
        if (end < 0 || (!done && end === buffer.length - 1 && buffer[end] === '\r')) break
        const line = buffer.slice(0, end)
        buffer = buffer.slice(end + (buffer.startsWith('\r\n', end) ? 2 : 1))
        if (line === '') {
          if (data.length > 0) yield { event: event || 'message', data: data.join('\n') }
          event = ''; data = []
          if (signal?.aborted) return
          continue
        }
        if (line.startsWith(':')) continue
        const colon = line.indexOf(':')
        const field = colon < 0 ? line : line.slice(0, colon)
        const raw = colon < 0 ? '' : line.slice(colon + 1)
        const content = raw.startsWith(' ') ? raw.slice(1) : raw
        if (field === 'event') event = content
        else if (field === 'data') data.push(content)
      }
      if (done) return
    }
  } finally {
    signal?.removeEventListener('abort', cancel)
    cancel()
  }
}
