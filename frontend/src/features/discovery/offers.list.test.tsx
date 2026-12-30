import { act, cleanup, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiError, deferred, reply } from '../../test/fakeApi'
import { focusReaches, manyOffers, offerCalls, offerError, offerPage, offersApi, offersUrl, publishedOffer, titleFocused, visitOffers } from '../../test/offersHarness'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const cards = () => within(screen.getByRole('list', { name: 'Ofertas' })).getAllByRole('listitem')
const titles = () => cards().map((card) => within(card).getByRole('heading', { level: 3 }).textContent)

it('é o primeiro item dos dois menus, sem Monitoramento, e abre com o foco no título (AC01)', async () => {
  offersApi()
  const { user } = visitOffers('/app/history')
  await screen.findByRole('heading', { level: 1, name: 'Suas conversas' })
  for (const name of ['Espaço de compras', 'Atalhos móveis']) {
    const names = within(screen.getByRole('navigation', { name })).getAllByRole('link').map((link) => link.getAttribute('href'))
    expect(names).toEqual(['/app/ofertas', '/app/assistant', '/app/history'])
  }
  await user.click(within(screen.getByRole('navigation', { name: 'Espaço de compras' })).getByRole('link', { name: 'Ofertas' }))
  const heading = await screen.findByRole('heading', { level: 1, name: 'Ofertas' })
  await waitFor(() => expect(heading).toHaveFocus())
  expect(within(screen.getByRole('navigation', { name: 'Atalhos móveis' })).getByRole('link', { name: 'Ofertas' })).toHaveAttribute('aria-current', 'page')
  expect(document.title).toBe('Ofertas · BestPrice AI')
})

it('põe o foco no título mesmo quando as ofertas chegam antes do primeiro quadro (AC01, AC11)', async () => {
  // Resposta em cache ou página aberta em aba de fundo, onde o navegador não desenha quadros.
  const frames = new Map<number, FrameRequestCallback>()
  vi.stubGlobal('requestAnimationFrame', (run: FrameRequestCallback) => { frames.set(frames.size + 1, run); return frames.size })
  vi.stubGlobal('cancelAnimationFrame', (id: number) => { frames.set(id, () => undefined) })
  offersApi()
  visitOffers()
  await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
  // Os efeitos da lista rodam logo depois de ela aparecer; só então vem o primeiro quadro.
  await act(async () => { await new Promise((done) => setTimeout(done, 20)) })
  act(() => { for (const run of frames.values()) run(0) })
  expect(screen.getByRole('heading', { level: 1, name: 'Ofertas' })).toHaveFocus()
})

it('mostra preço, situação, vendedor, observação e validade de cada oferta (AC07, AC13)', async () => {
  const api = offersApi()
  visitOffers()
  expect(await screen.findByRole('heading', { level: 2, name: '4 ofertas' })).toBeInTheDocument()
  expect(screen.getByText(/Mais recentes primeiro/)).toHaveTextContent('Dados de demonstração')
  const [a, c, b, d] = cards()
  expect(a).toHaveTextContent(/R\$\s80,00/)
  expect(a).toHaveTextContent('Queda de 20%')
  expect(a).toHaveTextContent('Vendedor loja-1 · Mercado Livre')
  expect(a).toHaveTextContent('Observada às 07h30')
  expect(a).toHaveTextContent('Válida até 09h00')
  expect(within(a).getByRole('link', { name: 'Ver oferta: Fone azul, vendedor loja-1, variante azul' })).toHaveAttribute('href', `/app/ofertas/${publishedOffer('A').id}`)
  // C foi conferida duas vezes com o mesmo preço; B, uma só.
  expect(c).toHaveTextContent('Sem preço anterior')
  expect(b).toHaveTextContent('Primeira observação')
  for (const card of [c, b, d]) expect(card).not.toHaveTextContent('Queda')
  expect(d).toHaveTextContent('Com cupom')
  // A referência da fonte (R$ 150,00) não vira preço anterior nem desconto na lista.
  expect(a).not.toHaveTextContent('150')
  expect(offerCalls(api)).toEqual([offersUrl])
})

it.each([
  ['pix', 'Com Pix'], ['personal', 'Com benefício pessoal'],
] as const)('escreve a condição %s', async (condition, label) => {
  offersApi((url) => url === offersUrl ? reply(200, offerPage({ items: [{ ...publishedOffer('D'), condition }] })) : undefined)
  visitOffers()
  expect(await screen.findByText(label)).toBeInTheDocument()
  expect(screen.getByRole('heading', { level: 2, name: '1 oferta' })).toBeInTheDocument()
})

it('mostra o dia quando a oferta vale ou foi vista em outra data', async () => {
  offersApi()
  visitOffers('/app/ofertas', () => new Date('2027-01-16T12:00:00Z'))
  expect((await screen.findAllByText(/Válida até 15\/01\/2027 às 09h00/)).length).toBeGreaterThan(0)
  expect(screen.getAllByText(/Observada em 15\/01\/2027 às 07h30/).length).toBeGreaterThan(0)
})

describe('busca e ordem (AC02)', () => {
  it('busca pelo termo sem espaços nas pontas, guarda no endereço e permite limpar', async () => {
    const api = offersApi()
    const { user } = visitOffers()
    const field = await screen.findByRole('searchbox', { name: 'Buscar oferta' })
    await user.type(field, '  fone & cia {Enter}')
    await waitFor(() => expect(offerCalls(api)).toEqual([offersUrl, `${offersUrl}?q=fone+%26+cia`]))
    expect(window.location.search).toBe('?q=fone+%26+cia')
    expect(field).toHaveFocus()
    await user.click(await screen.findByRole('button', { name: 'Limpar busca' }))
    await waitFor(() => expect(window.location.search).toBe(''))
    expect(field).toHaveValue('')
    expect(field).toHaveFocus()
  })

  it('ordena por preço e restaura a ordem', async () => {
    const api = offersApi()
    const { user } = visitOffers('/app/ofertas?q=fone')
    await user.click(await screen.findByRole('button', { name: 'Ordenar por preço' }))
    await waitFor(() => expect(offerCalls(api).at(-1)).toBe(`${offersUrl}?q=fone&sort=price_asc`))
    expect(await screen.findByText(/Menor preço comparável primeiro/)).toHaveTextContent('Só valores sem condição')
    await user.click(screen.getByRole('button', { name: 'Restaurar ordem' }))
    await waitFor(() => expect(window.location.search).toBe('?q=fone'))
  })

  it('lê o endereço ao abrir, mostra os filtros aplicados e ignora parâmetros inválidos', async () => {
    const api = offersApi()
    visitOffers('/app/ofertas?category=%C3%81udio&min_price=80.00&max_price=abc&sort=barato&limit=900&x=1')
    await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
    expect(offerCalls(api)).toEqual([`${offersUrl}?category=%C3%81udio&min_price=80.00`])
    const applied = within(screen.getByRole('list', { name: 'Filtros aplicados' })).getAllByRole('listitem').map((item) => item.textContent)
    expect(applied).toEqual(['Áudio', expect.stringMatching(/^A partir de R\$\s80,00$/)])
  })
})

it('uma resposta antiga não substitui o último filtro (AC03)', async () => {
  const slow = deferred()
  offersApi((url) => {
    if (url === offersUrl) return slow.promise
    if (url.startsWith(`${offersUrl}?`)) return reply(200, offerPage({ items: [{ ...publishedOffer('B'), title: 'Resultado do filtro' }] }))
    return undefined
  })
  const { user } = visitOffers()
  await user.click(await screen.findByRole('button', { name: 'Ordenar por preço' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'Resultado do filtro' })).toBeInTheDocument()
  slow.resolve(reply(200, offerPage()))
  await slow.promise
  await new Promise((done) => setTimeout(done, 0))
  expect(titles()).toEqual(['Resultado do filtro'])
})

it('a página seguinte de um filtro anterior não é anunciada no novo (AC03)', async () => {
  const slow = deferred()
  offersApi((url) => {
    if (url === offersUrl) return reply(200, offerPage({ items: manyOffers(20), next_cursor: 'c-1' }))
    if (url === `${offersUrl}?cursor=c-1`) return slow.promise
    return undefined
  })
  const { user } = visitOffers()
  await user.click(await screen.findByRole('button', { name: 'Mostrar mais ofertas' }))
  await user.click(screen.getByRole('button', { name: 'Ordenar por preço' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(/^4 ofertas$/))
  slow.resolve(reply(200, offerPage({ items: manyOffers(5, 21) })))
  await slow.promise
  await new Promise((done) => setTimeout(done, 0))
  expect(screen.getByRole('status')).toHaveTextContent(/^4 ofertas$/)
})

describe('mais ofertas (AC04)', () => {
  const paged = (second: (url: string) => unknown) => offersApi((url) => {
    if (url === offersUrl) return reply(200, offerPage({ items: manyOffers(20), next_cursor: 'c-1' }))
    return url === `${offersUrl}?cursor=c-1` ? second(url) : undefined
  })

  it('acrescenta sem repetir, foca a primeira nova e retira o botão no fim', async () => {
    paged(() => reply(200, offerPage({ items: manyOffers(3, 20) })))
    const { user } = visitOffers()
    expect(await screen.findByRole('heading', { level: 2, name: 'Mostrando 20 ofertas' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Mostrar mais ofertas' }))
    expect(await screen.findByRole('heading', { level: 2, name: '22 ofertas' })).toBeInTheDocument()
    expect(titles().slice(-3)).toEqual(['Oferta 20', 'Oferta 21', 'Oferta 22'])
    await focusReaches('link', { name: /^Ver oferta: Oferta 21,/ })
    expect(screen.queryByRole('button', { name: 'Mostrar mais ofertas' })).not.toBeInTheDocument()
  })

  it('mantém a lista quando a página seguinte falha e tenta de novo', async () => {
    let failing = true
    paged(() => failing ? offerError(503, 'source_unavailable', 'A fonte de ofertas está temporariamente indisponível.') : reply(200, offerPage({ items: manyOffers(1, 21) })))
    const { user } = visitOffers()
    await user.click(await screen.findByRole('button', { name: 'Mostrar mais ofertas' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar mais ofertas')
    expect(titles()).toHaveLength(20)
    failing = false
    await user.click(screen.getByRole('button', { name: 'Mostrar mais ofertas' }))
    expect(await screen.findByRole('heading', { level: 2, name: '21 ofertas' })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('recomeça do início quando o cursor deixa de valer', async () => {
    const api = paged(() => offerError(422, 'invalid_cursor', 'O cursor não é válido para esta consulta.', 'cursor'))
    const { user } = visitOffers()
    await titleFocused('Ofertas')
    await user.click(await screen.findByRole('button', { name: 'Mostrar mais ofertas' }))
    await waitFor(() => expect(offerCalls(api)).toEqual([offersUrl, `${offersUrl}?cursor=c-1`, offersUrl]))
    const count = await screen.findByRole('heading', { level: 2, name: 'Mostrando 20 ofertas' })
    await waitFor(() => expect(count).toHaveFocus())
  })
})

describe('estados (AC06, AC14)', () => {
  const empty = (reason: 'empty' | 'no_match') => reply(200, offerPage({ items: [], empty_reason: reason }))

  it('anuncia o carregamento e a contagem', async () => {
    const pending = deferred()
    offersApi((url) => url === offersUrl ? pending.promise : undefined)
    visitOffers()
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Carregando ofertas…'))
    expect(screen.queryByRole('list', { name: 'Ofertas' })).not.toBeInTheDocument()
    pending.resolve(reply(200, offerPage()))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('4 ofertas'))
  })

  it('vitrine vazia oferece o Assistente (0098/AC06)', async () => {
    offersApi((url) => url === offersUrl ? empty('empty') : undefined)
    visitOffers()
    expect(await screen.findByRole('heading', { level: 2, name: 'Ainda não há ofertas' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Conversar com o Assistente' })).toHaveAttribute('href', '/app/assistant')
    expect(document.body).not.toHaveTextContent(/monitor|acompanhar/i)
  })

  it('busca sem resultado cita o termo e oferece limpar só a busca', async () => {
    offersApi((url) => url.startsWith(`${offersUrl}?q=`) ? empty('no_match') : undefined)
    const { user } = visitOffers('/app/ofertas?q=Microfone&sort=price_asc')
    await titleFocused('Ofertas')
    expect(await screen.findByRole('heading', { level: 2, name: 'Nenhuma oferta encontrada' })).toBeInTheDocument()
    const section = within(screen.getByRole('region', { name: 'Nenhuma oferta encontrada' }))
    expect(section.getByText(/para “Microfone”/)).toBeInTheDocument()
    expect(section.getByRole('button', { name: 'Limpar filtros' })).toBeInTheDocument()
    await user.click(section.getByRole('button', { name: 'Limpar busca' }))
    await waitFor(() => expect(window.location.search).toBe('?sort=price_asc'))
    // O botão sumiu com o aviso: o foco vai ao que apareceu no lugar (AC11).
    const count = await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
    await waitFor(() => expect(count).toHaveFocus())
  })

  it.each([
    ['fonte indisponível', () => offerError(503, 'source_unavailable', 'Fonte fora.'), 'Fonte de ofertas indisponível'],
    ['resposta inválida', () => reply(200, { items: 'texto' }), 'Resposta inesperada'],
    ['lista com item inválido', () => reply(200, { ...offerPage(), items: [{ ...publishedOffer('A'), price: null }] }), 'Resposta inesperada'],
    ['falha de rede', () => Promise.reject(new TypeError('offline')), 'Sem conexão com o BestPrice'],
    ['erro inesperado', () => reply(500, null), 'Não foi possível carregar as ofertas'],
  ])('%s tem texto próprio e nova tentativa', async (_, failure, title) => {
    let failing = true
    offersApi((url) => url === offersUrl && failing ? failure() : undefined)
    const { user } = visitOffers()
    await titleFocused('Ofertas')
    expect(await screen.findByRole('alert')).toHaveTextContent(title)
    expect(screen.queryByRole('list', { name: 'Ofertas' })).not.toBeInTheDocument()
    failing = false
    await user.click(screen.getByRole('button', { name: 'Tentar novamente' }))
    const count = await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
    await waitFor(() => expect(count).toHaveFocus())
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('nova tentativa que falha devolve o foco ao aviso (AC11)', async () => {
    offersApi((url) => url === offersUrl ? offerError(503, 'source_unavailable', 'Fonte fora.') : undefined)
    const { user } = visitOffers()
    await titleFocused('Ofertas')
    await user.click(await screen.findByRole('button', { name: 'Tentar novamente' }))
    await focusReaches('heading', { level: 2, name: 'Fonte de ofertas indisponível' })
  })

  it('vitrine desligada explica, não insiste e leva ao Assistente (0098/AC06)', async () => {
    offersApi((url) => url === offersUrl ? offerError(503, 'disabled', 'A descoberta de ofertas está desativada.') : undefined)
    const { user } = visitOffers()
    expect(await screen.findByRole('alert')).toHaveTextContent('As ofertas não estão disponíveis')
    expect(screen.queryByRole('button', { name: 'Tentar novamente' })).not.toBeInTheDocument()
    expect(document.body).not.toHaveTextContent(/monitor|acompanhar/i)
    await user.click(screen.getByRole('link', { name: 'Conversar com o Assistente' }))
    await waitFor(() => expect(window.location.pathname).toBe('/app/assistant'))
  })

  it('filtro recusado pela API pode ser limpo', async () => {
    offersApi((url) => url.includes('min_price=') ? offerError(422, 'invalid_range', 'O preço mínimo não pode superar o máximo.', 'min_price') : undefined)
    const { user } = visitOffers('/app/ofertas?min_price=90.00&max_price=80.00')
    expect(await screen.findByRole('alert')).toHaveTextContent('O preço mínimo não pode superar o máximo.')
    await user.click(screen.getByRole('button', { name: 'Limpar busca e filtros' }))
    expect(await screen.findByRole('heading', { level: 2, name: '4 ofertas' })).toBeInTheDocument()
    expect(window.location.search).toBe('')
  })

  it('sessão expirada volta ao login e retorna às ofertas (AC01)', async () => {
    let expired = true
    offersApi((url, init) => {
      if (url === offersUrl && expired) return offerError(401, 'unauthenticated', 'Autenticação necessária.')
      if (url === '/api/auth/login' && init?.method === 'POST') { expired = false; return reply(200, { id: 'user-1', email: 'pessoa@example.com' }) }
      return undefined
    })
    const { user } = visitOffers()
    await titleFocused('Entrar na sua conta')
    expect(screen.getByText('Autenticação necessária.')).toBeInTheDocument()
    expect(window.location.search).toBe('?returnTo=%2Fapp%2Fofertas')
    await user.type(screen.getByLabelText('E-mail'), 'pessoa@example.com')
    await user.type(screen.getByLabelText('Senha', { selector: 'input' }), 'senha-de-teste')
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(await screen.findByRole('heading', { level: 2, name: '4 ofertas' })).toBeInTheDocument()
  })
})

it('sem sessão, o endereço da lista passa pelo login (AC01)', async () => {
  offersApi((url) => url === '/api/auth/me' ? reply(401, apiError('unauthenticated', 'Entre para continuar.')) : undefined)
  visitOffers()
  await screen.findByRole('heading', { level: 1, name: 'Entrar na sua conta' })
  expect(window.location.search).toBe('?returnTo=%2Fapp%2Fofertas')
})
