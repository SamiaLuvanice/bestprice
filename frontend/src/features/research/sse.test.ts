import { expect, it } from 'vitest'
import { readEvents, type SseEvent } from './sse'

/** Corpo HTTP entregue nos pedaços informados, como chegam da rede. */
function body(...chunks: (string | Uint8Array)[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(typeof chunk === 'string' ? encoder.encode(chunk) : chunk)
      controller.close()
    },
  })
}

async function collect(stream: ReadableStream<Uint8Array>): Promise<SseEvent[]> {
  const events: SseEvent[] = []
  for await (const event of readEvents(stream)) events.push(event)
  return events
}

it('lê eventos nomeados separados por linha em branco', async () => {
  expect(await collect(body('event: delta\ndata: {"text":"Olá"}\n\nevent: done\ndata: {}\n\n'))).toEqual([
    { event: 'delta', data: '{"text":"Olá"}' },
    { event: 'done', data: '{}' },
  ])
})

it('remonta blocos e linhas partidos entre pedaços da rede', async () => {
  expect(await collect(body('ev', 'ent: del', 'ta\nda', 'ta: {"text":"a"}\n', '\nevent: reset\ndata: {}\n', '\n'))).toEqual([
    { event: 'delta', data: '{"text":"a"}' },
    { event: 'reset', data: '{}' },
  ])
})

it('aceita CRLF, inclusive com \r e \n em pedaços diferentes', async () => {
  expect(await collect(body('event: delta\r\ndata: {"text":"x"}\r', '\n\r', '\nevent: done\r\ndata: {}\r\n\r\n'))).toEqual([
    { event: 'delta', data: '{"text":"x"}' },
    { event: 'done', data: '{}' },
  ])
})

it('ignora comentários de manutenção da conexão', async () => {
  expect(await collect(body(': ping\n\n', 'event: delta\n: ping\ndata: {"text":"y"}\n\n', ':\n\n'))).toEqual([
    { event: 'delta', data: '{"text":"y"}' },
  ])
})

it('decodifica UTF-8 com caracteres multibyte partidos entre pedaços', async () => {
  const bytes = new TextEncoder().encode('event: delta\ndata: {"text":"ação 💸"}\n\n')
  const cut = bytes.indexOf(0xc3) + 1 // no meio do "ç"
  const emoji = bytes.indexOf(0xf0) + 2 // no meio do emoji
  expect(await collect(body(bytes.slice(0, cut), bytes.slice(cut, emoji), bytes.slice(emoji)))).toEqual([
    { event: 'delta', data: '{"text":"ação 💸"}' },
  ])
})

it('descarta bloco incompleto quando o corpo termina sem linha em branco', async () => {
  expect(await collect(body('event: delta\ndata: {"text":"a"}\n\nevent: done\ndata: {}'))).toEqual([
    { event: 'delta', data: '{"text":"a"}' },
  ])
})

it('para de ler quando o envio é cancelado', async () => {
  const controller = new AbortController()
  const encoder = new TextEncoder()
  let push!: ReadableStreamDefaultController<Uint8Array>
  const stream = new ReadableStream<Uint8Array>({ start(c) { push = c } })
  const events: SseEvent[] = []
  const reading = (async () => { for await (const event of readEvents(stream, controller.signal)) events.push(event) })()
  push.enqueue(encoder.encode('event: delta\ndata: {"text":"a"}\n\n'))
  await new Promise((resolve) => setTimeout(resolve, 0))
  controller.abort()
  await reading
  expect(events).toEqual([{ event: 'delta', data: '{"text":"a"}' }])
})
