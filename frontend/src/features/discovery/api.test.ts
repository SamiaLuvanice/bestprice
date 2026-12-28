import { afterEach, describe, expect, it, vi } from 'vitest'
import { discoveryApi } from './api'

// Os mesmos arquivos publicados no contrato e conferidos pelos testes do backend: ofertas e favoritos da
// spec 0091, erros da 0089.
const files = import.meta.glob<unknown>([
  '../../../../specs/0091-favoritos-privados-de-ofertas/examples/v1/*.json',
  '../../../../specs/0089-api-lista-e-detalhe-de-ofertas/examples/v1/errors.json',
], { eager: true, import: 'default' })
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- os testes alteram campos à vontade para sair do contrato
function published(name: string): any {
  const found = Object.entries(files).find(([path]) => path.endsWith(`/${name}.json`))
  if (!found) throw new Error(`Exemplo ${name} não encontrado`)
  return structuredClone(found[1])
}
const errors = published('errors') as { status: number; body: { code: string; field: string | null; message: string } }[]

afterEach(() => vi.unstubAllGlobals())

function respond(status: number, body: unknown) {
  const urls: string[] = []
  vi.stubGlobal('fetch', async (url: string) => { urls.push(url); return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }) })
  return urls
}

it('aceita a lista e o detalhe publicados', async () => {
  respond(200, published('list'))
  expect(await discoveryApi.offers()).toEqual(published('list'))
  const detail = published('detail')
  const urls = respond(200, detail)
  expect(await discoveryApi.offer(detail.id)).toEqual(detail)
  expect(urls).toEqual([`/api/discovery/v1/offers/${detail.id}`])
})

it.each(['empty', 'no_match'])('distingue a lista sem itens por %s', async (reason) => {
  respond(200, { version: 1, source: 'synthetic', items: [], next_cursor: null, empty_reason: reason })
  expect(await discoveryApi.offers()).toMatchObject({ items: [], empty_reason: reason })
})

it('envia só os parâmetros informados, codificados', async () => {
  const urls = respond(200, published('list'))
  await discoveryApi.offers()
  await discoveryApi.offers({ q: 'fone & cia', category: undefined, min_price: '80.00', sort: 'opportunity', limit: 50, cursor: 'a-_' })
  expect(urls).toEqual([
    '/api/discovery/v1/offers',
    '/api/discovery/v1/offers?q=fone+%26+cia&min_price=80.00&sort=opportunity&limit=50&cursor=a-_',
  ])
})

it('há exemplos de erro publicados', () => expect(errors.length).toBeGreaterThan(5))

it.each(errors)('traduz $status $body.code com campo e mensagem', async ({ status, body }) => {
  respond(status, body)
  const failure = { status, code: body.code, message: body.message, fields: body.field ? [{ field: body.field, code: body.code, message: body.message }] : [] }
  await expect(discoveryApi.offers()).rejects.toMatchObject(failure)
  await expect(discoveryApi.offer('x')).rejects.toMatchObject(failure)
})

it('usa a mensagem genérica quando o erro não segue o contrato', async () => {
  respond(502, { detail: 'segredo' })
  await expect(discoveryApi.offers()).rejects.toMatchObject({ status: 502, code: 'api_error', fields: [] })
})

it('trata falha de rede como erro de conexão', async () => {
  vi.stubGlobal('fetch', async () => { throw new TypeError('fora') })
  await expect(discoveryApi.offers()).rejects.toMatchObject({ status: 0, code: 'network_error' })
})

it.each<[string, (page: ReturnType<typeof published>) => void]>([
  ['versão desconhecida', (page) => { page.version = 2 }],
  ['preço numérico', (page) => { page.items[0].price = 80 }],
  ['preço ausente', (page) => { page.items[0].price = null }],
  ['preço sem centavos', (page) => { page.items[0].price = '80' }],
  ['instante sem fuso', (page) => { page.items[0].expires_at = '2027-01-15T12:00:00' }],
  ['destino que não é https', (page) => { page.items[0].destination = 'javascript:alert(1)' }],
  ['imagem que não é https', (page) => { page.items[0].image_url = 'http://ofertas.invalid/a' }],
  ['instante fora do ISO 8601', (page) => { page.items[0].observed_at = 'Jan 15 2027 Z' }],
  ['frete desconhecido', (page) => { page.items[0].shipping = 'unknown' }],
  ['evidência desconhecida', (page) => { page.items[0].evidence = 'official' }],
  ['cursor sem itens', (page) => { page.items = []; page.next_cursor = 'abc' }],
  ['condição desconhecida', (page) => { page.items[0].condition = 'boleto' }],
  ['condição com preço comparável', (page) => { page.items[0].condition = 'coupon' }],
  ['avaliação ausente', (page) => { delete page.items[0].assessment }],
  ['percentual numérico', (page) => { page.items[0].assessment.percentage_change = -20 }],
  ['cobertura incompleta', (page) => { delete page.items[0].assessment.coverage.ends_at }],
  ['motivo vazio com itens', (page) => { page.empty_reason = 'empty' }],
  ['motivo desconhecido', (page) => { page.items = []; page.empty_reason = 'talvez' }],
  ['cursor numérico', (page) => { page.next_cursor = 3 }],
  ['marca de favorito ausente', (page) => { delete page.items[0].favorite }],
  ['marca de favorito em texto', (page) => { page.items[0].favorite = 'true' }],
])('recusa lista com %s', async (_name, change) => {
  const page = published('list')
  change(page)
  respond(200, page)
  await expect(discoveryApi.offers()).rejects.toMatchObject({ code: 'invalid_response' })
})

it('recusa detalhe de outra oferta ou com preços sem cobertura', async () => {
  const detail = published('detail')
  respond(200, detail)
  await expect(discoveryApi.offer('outra')).rejects.toMatchObject({ code: 'invalid_response' })
  respond(200, { ...detail, price_history: null })
  await expect(discoveryApi.offer(detail.id)).rejects.toMatchObject({ code: 'invalid_response' })
  respond(200, { ...detail, assessment: { ...detail.assessment, coverage: null } })
  await expect(discoveryApi.offer(detail.id)).rejects.toMatchObject({ code: 'invalid_response' })
  respond(200, { ...detail, price_history: [{ observed_at: '2027-01-15T10:00:00Z', price: 100 }] })
  await expect(discoveryApi.offer(detail.id)).rejects.toMatchObject({ code: 'invalid_response' })
})

describe('favoritos (0091)', () => {
  it('aceita a lista publicada, com as três situações', async () => {
    const page = published('favorites')
    const urls = respond(200, page)
    expect(await discoveryApi.favorites()).toEqual(page)
    await discoveryApi.favorites({ cursor: 'a-_' })
    expect(page.items.map((item: { status: string }) => item.status)).toEqual(['unavailable', 'expired', 'active'])
    expect(urls).toEqual(['/api/discovery/v1/favorites', '/api/discovery/v1/favorites?cursor=a-_'])
  })

  it.each<[string, (page: ReturnType<typeof published>) => void]>([
    ['versão desconhecida', (page) => { page.version = 2 }],
    ['situação desconhecida', (page) => { page.items[0].status = 'talvez' }],
    ['data sem fuso', (page) => { page.items[0].saved_at = '2027-01-15T10:32:00' }],
    ['indisponível com dados', (page) => { page.items[0].offer = page.items[1].offer }],
    ['vencida com preço', (page) => { page.items[1].offer.price = '99.90' }],
    ['vencida com endereço', (page) => { page.items[1].offer.destination = 'https://ofertas.invalid/b' }],
    ['vencida sem título', (page) => { delete page.items[1].offer.title }],
    ['vencida com imagem insegura', (page) => { page.items[1].offer.image_url = 'http://ofertas.invalid/b' }],
    ['em vigor sem oferta', (page) => { page.items[2].offer = null }],
    ['em vigor com a oferta de outro favorito', (page) => { page.items[2].offer_id = page.items[1].offer_id }],
    ['cursor sem itens', (page) => { page.items = []; page.next_cursor = 'abc' }],
  ])('recusa %s', async (_name, change) => {
    const page = published('favorites')
    change(page)
    respond(200, page)
    await expect(discoveryApi.favorites()).rejects.toMatchObject({ code: 'invalid_response' })
  })

  it.each([['saveFavorite', 'PUT'], ['removeFavorite', 'DELETE']] as const)('%s só confirma com 204', async (action, method) => {
    const calls: [string, RequestInit | undefined][] = []
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => { calls.push([url, init]); return new Response(null, { status: 204 }) })
    await expect(discoveryApi[action]('a/b')).resolves.toBeUndefined()
    expect(calls).toEqual([['/api/discovery/v1/favorites/a%2Fb', { credentials: 'same-origin', method }]])
    respond(200, {})
    await expect(discoveryApi[action]('x')).rejects.toMatchObject({ code: 'invalid_response' })
    respond(410, { code: 'expired', field: null, message: 'Esta oferta já expirou.' })
    await expect(discoveryApi[action]('x')).rejects.toMatchObject({ status: 410, code: 'expired' })
    respond(502, { detail: 'segredo' })
    await expect(discoveryApi[action]('x')).rejects.toMatchObject({ status: 502, code: 'api_error' })
  })
})
