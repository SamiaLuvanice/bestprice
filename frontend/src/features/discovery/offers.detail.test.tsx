import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { act } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { deferred, reply } from '../../test/fakeApi'
import { manyOffers, offerCalls, offerDetailOf, offerError, offerPage, offersApi, offersUrl, publishedOffer, titleFocused, visitOffers } from '../../test/offersHarness'
import type { OfferDetail } from './api'

afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals() })

const detailUrl = (letter: 'A' | 'B' | 'C' | 'D') => `${offersUrl}/${publishedOffer(letter).id}`
const detailPath = (letter: 'A' | 'B' | 'C' | 'D') => `/app/ofertas/${publishedOffer(letter).id}`
const expired = () => offerError(410, 'expired', 'Esta oferta já expirou.')
const showing = (offer: OfferDetail) => offersApi((url) => url === `${offersUrl}/${offer.id}` ? reply(200, offer) : undefined)
const storeLink = () => screen.queryByRole('link', { name: /Abrir no Mercado Livre/ })
const facts = () => Object.fromEntries(screen.getAllByRole('term').map((term) => [term.textContent, term.nextElementSibling?.textContent]))

it('separa preço da fonte, referência, preço anterior e queda calculada (AC07, AC08)', async () => {
  offersApi()
  const { user } = visitOffers('/app/ofertas?sort=price_asc')
  await user.click(await screen.findByRole('link', { name: 'Ver oferta: Fone azul, vendedor loja-1, variante azul' }))
  const heading = await screen.findByRole('heading', { level: 1, name: 'Fone azul' })
  await waitFor(() => expect(heading).toHaveFocus())
  expect(await screen.findByText('Queda de 20%')).toBeInTheDocument()
  expect(screen.getByText('Preço informado pela fonte')).toBeInTheDocument()
  expect(facts()).toMatchObject({
    'Referência comercial da fonte': expect.stringMatching(/R\$\s150,00/),
    'Preço anterior observado pelo BestPrice': expect.stringMatching(/R\$\s100,00/),
    Frete: 'Fora do preço exibido.',
    Origem: 'Mercado Livre · Fonte de terceiros (simulada)',
    Observação: '15/01/2027 às 07h30',
    Validade: 'Até 15/01/2027 às 09h00',
    'Por que aparece nesta posição?': expect.stringContaining('Menor preço comparável primeiro'),
  })
  expect(screen.getByText(/^Horários no seu fuso: .*Brasília/)).toBeInTheDocument()
  expect(screen.getByText(publishedOffer('A').assessment.explanation)).toBeInTheDocument()
  const rows = within(screen.getByRole('table', { name: /Preços observados/ })).getAllByRole('row').slice(1).map((row) => row.textContent)
  expect(rows).toEqual([expect.stringMatching(/^15\/01\/2027 às 07h00R\$\s100,00$/), expect.stringMatching(/^15\/01\/2027 às 07h30R\$\s80,00$/)])
})

it('com cupom, explica a condição e não mostra queda nem histórico (AC07)', async () => {
  offersApi()
  const { user } = visitOffers()
  await user.click(await screen.findByRole('link', { name: /Caixa de som portátil/ }))
  expect(await screen.findByText(/^R\$\s90,00 com cupom$/)).toBeInTheDocument()
  expect(screen.getByText('Preço válido só com cupom. Não comparamos com outros preços observados.')).toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
  expect(screen.queryByText(/Queda/)).not.toBeInTheDocument()
  expect(facts()['Por que aparece nesta posição?']).toMatch(/hora da observação.*fora da ordem por preço/)
})

it.each([
  ['no_previous_price', 'Primeira observação', offerDetailOf('B').assessment.explanation],
  ['incomplete_history', 'Histórico insuficiente', 'O histórico guardado não permite comparar este preço.'],
  ['history_not_allowed', 'Sem histórico desta fonte', 'A fonte não autoriza comparar este preço com o histórico.'],
  ['ambiguous_context', 'Preço sem comparação', 'O contexto deste preço não permite compará-lo com outros observados.'],
])('explica %s sem sugerir queda (AC07)', async (reason, label, explanation) => {
  const base = offerDetailOf('B')
  const known = reason === 'no_previous_price'
  showing({ ...base, price_history: known ? base.price_history : null, assessment: { ...base.assessment, reasons: [reason], explanation, coverage: known ? base.assessment.coverage : null } })
  visitOffers(detailPath('B'))
  expect(await screen.findByText(label)).toBeInTheDocument()
  expect(screen.getByText(explanation)).toBeInTheDocument()
  expect(screen.queryByText(/Queda|Preço anterior observado/)).not.toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

it('motivo desconhecido usa só a explicação da API', async () => {
  const base = offerDetailOf('B')
  showing({ ...base, assessment: { ...base.assessment, reasons: ['motivo_novo'], explanation: 'Explicação nova.' } })
  visitOffers(detailPath('B'))
  expect(await screen.findByText('Explicação nova.')).toBeInTheDocument()
  expect(document.querySelector('.offer-price-card [data-slot=badge]')).toBeNull()
})

it('variação que arredonda para zero mostra o valor em reais', async () => {
  const base = offerDetailOf('A')
  showing({ ...base, assessment: { ...base.assessment, percentage_change: '0.00', absolute_change: '-0.01' } })
  visitOffers(detailPath('A'))
  expect(await screen.findByText(/^Queda de R\$\s0,01$/)).toBeInTheDocument()
})

it('mostra os dez preços mais recentes e abre os demais', async () => {
  const base = offerDetailOf('A')
  const price_history = Array.from({ length: 12 }, (_, index) => ({ observed_at: `2027-01-${String(index + 1).padStart(2, '0')}T10:00:00Z`, price: `${100 + index}.00` }))
  showing({ ...base, price_history })
  const { user } = visitOffers(detailPath('A'))
  expect(within(await screen.findByRole('table')).getAllByRole('row')).toHaveLength(11)
  expect(screen.queryByText(/^01\/01\/2027/)).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Ver os 12 preços observados' }))
  expect(within(screen.getByRole('table')).getAllByRole('row')).toHaveLength(13)
})

describe('saída para a loja (AC09)', () => {
  it('abre em nova aba, avisa antes e identifica a demonstração', async () => {
    offersApi()
    visitOffers(detailPath('A'))
    const link = await screen.findByRole('link', { name: 'Abrir no Mercado Livre (abre em nova aba)' })
    expect(link).toHaveAttribute('href', 'https://ofertas.invalid/a')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(link).toHaveAccessibleDescription(/fora do BestPrice.*endereço é fictício/)
  })

  it.each([
    ['synthetic', 'https://www.mercadolivre.com.br/MLB1'],
    ['synthetic', 'https://ofertas.invalid.example.com/a'],
    ['parceiro', 'https://ofertas.invalid/a'],
    ['parceiro', 'https://mercadolivre.com.br.example.com/a'],
    ['parceiro', 'https://falsomercadolivre.com.br/a'],
    ['parceiro', 'https://usuario:senha@www.mercadolivre.com.br/a'],
    ['parceiro', 'https://www.mercadolivre.com.br:8443/a'],
  ])('não abre endereço não reconhecido para %s: %s', async (source, destination) => {
    showing({ ...offerDetailOf('A'), source, destination })
    visitOffers(detailPath('A'))
    expect(await screen.findByText(/Não reconhecemos o endereço desta oferta/)).toBeInTheDocument()
    expect(storeLink()).not.toBeInTheDocument()
  })

  it('fonte real abre só o Mercado Livre Brasil e não fala em demonstração', async () => {
    showing({ ...offerDetailOf('A'), source: 'parceiro', destination: 'https://produto.mercadolivre.com.br/MLB-1' })
    visitOffers(detailPath('A'))
    expect(await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })).toHaveAttribute('href', 'https://produto.mercadolivre.com.br/MLB-1')
    expect(screen.queryByText(/fictício|simulada/)).not.toBeInTheDocument()
  })

  it('endereço sem https invalida a resposta', async () => {
    showing({ ...offerDetailOf('A'), destination: 'javascript:alert(1)' })
    visitOffers(detailPath('A'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Resposta inesperada')
    expect(storeLink()).not.toBeInTheDocument()
  })
})

describe('voltar à lista (AC05)', () => {
  const longList = () => offersApi((url) => {
    if (url === `${offersUrl}?q=fone`) return reply(200, offerPage({ items: manyOffers(20), next_cursor: 'c-1' }))
    if (url === `${offersUrl}?q=fone&cursor=c-1`) return reply(200, offerPage({ items: [publishedOffer('A')] }))
    return undefined
  })

  it.each([
    ['pelo link da página', async (user: ReturnType<typeof visitOffers>['user']) => { await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' })) }],
    ['pelo navegador', async () => { await act(async () => { window.history.back() }) }],
  ])('%s, com páginas, posição e foco, sem nova consulta', async (_, goBack) => {
    const api = longList()
    const { user, scrollTo } = visitOffers('/app/ofertas?q=fone')
    await user.click(await screen.findByRole('button', { name: 'Mostrar mais ofertas' }))
    const card = await screen.findByRole('link', { name: /^Ver oferta: Fone azul/ })
    vi.stubGlobal('scrollY', 1234)
    await user.click(card)
    await screen.findByText('Queda de 20%')
    expect(scrollTo).toHaveBeenLastCalledWith(0, 0)
    await goBack(user)
    expect(await screen.findByRole('heading', { level: 2, name: '21 ofertas' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('link', { name: /^Ver oferta: Fone azul/ })).toHaveFocus())
    expect(scrollTo).toHaveBeenLastCalledWith(0, 1234)
    expect(window.location.search).toBe('?q=fone')
    expect(screen.getByRole('searchbox')).toHaveValue('fone')
    expect(offerCalls(api).filter((url) => url.startsWith(`${offersUrl}?`))).toHaveLength(2)
  })

  it('avançar e voltar pelo navegador devolve o foco e a posição outra vez', async () => {
    offersApi()
    const { user, scrollTo } = visitOffers()
    const name = 'Ver oferta: Caixa de som portátil, vendedor loja-3'
    const card = await screen.findByRole('link', { name })
    vi.stubGlobal('scrollY', 700)
    await user.click(card)
    for (const again of [true, false]) {
      await screen.findByText(/com cupom$/)
      await act(async () => { window.history.back() })
      await waitFor(() => expect(screen.getByRole('link', { name })).toHaveFocus())
      expect(scrollTo).toHaveBeenLastCalledWith(0, 700)
      if (again) await act(async () => { window.history.forward() })
    }
  })

  it('não reapresenta o preço de uma oferta que venceu enquanto a pessoa lia outra', async () => {
    let now = new Date('2027-01-15T10:30:00Z')
    const api = offersApi()
    const { user } = visitOffers('/app/ofertas', () => now)
    await user.click(await screen.findByRole('link', { name: /Caixa de som/ }))
    await screen.findByText(/com cupom$/)
    // B valia até as 11h; as outras, até o meio-dia.
    now = new Date('2027-01-15T11:30:00Z')
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    expect(await screen.findByRole('heading', { level: 2, name: '3 ofertas' })).toBeInTheDocument()
    expect(screen.queryByText('Fone preto')).not.toBeInTheDocument()
    expect(offerCalls(api).filter((url) => url === offersUrl)).toHaveLength(1)
  })

  it('sair de Ofertas descarta a lista guardada', async () => {
    const api = offersApi()
    const { user } = visitOffers()
    await user.click(await screen.findByRole('link', { name: /Caixa de som/ }))
    const nav = within(screen.getByRole('navigation', { name: 'Espaço de compras' }))
    await user.click(nav.getByRole('link', { name: 'Histórico' }))
    await screen.findByRole('heading', { level: 1, name: 'Suas conversas' })
    await user.click(nav.getByRole('link', { name: 'Ofertas' }))
    await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
    expect(offerCalls(api).filter((url) => url === offersUrl)).toHaveLength(2)
  })
})

describe('vencimento (AC10)', () => {
  /** Abre a oferta e espera o detalhe observar a aba; o registro acontece logo depois de o link aparecer. */
  async function openWatching() {
    const listen = vi.spyOn(document, 'addEventListener')
    visitOffers(detailPath('A'))
    await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })
    await waitFor(() => expect(listen).toHaveBeenCalledWith('visibilitychange', expect.any(Function)))
  }

  it('oferta que venceu entre a lista e o detalhe some ao voltar', async () => {
    const api = offersApi((url) => url === detailUrl('B') ? expired() : undefined)
    const { user, scrollTo } = visitOffers()
    vi.stubGlobal('scrollY', 300)
    await user.click(await screen.findByRole('link', { name: /Fone preto/ }))
    expect(await screen.findByText('Esta oferta venceu')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('A validade terminou em 15/01/2027 às 08h00')
    expect(screen.getByRole('heading', { level: 1, name: 'Fone preto' })).toBeInTheDocument()
    expect(screen.queryByText(/R\$/)).not.toBeInTheDocument()
    expect(storeLink()).not.toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    const count = await screen.findByRole('heading', { level: 2, name: '3 ofertas' })
    expect(screen.queryByText('Fone preto')).not.toBeInTheDocument()
    await waitFor(() => expect(count).toHaveFocus())
    expect(scrollTo).toHaveBeenLastCalledWith(0, 300)
    expect(offerCalls(api).filter((url) => url === offersUrl)).toHaveLength(1)
  })

  it('oferta que vence com o detalhe aberto perde preço e link, e o foco vai ao título', async () => {
    let calls = 0
    offersApi((url) => url === detailUrl('A') && ++calls > 1 ? expired() : undefined)
    // O fim da validade chega 300 ms depois de abrir.
    visitOffers(detailPath('A'), () => new Date(Date.parse(publishedOffer('A').expires_at) - 300))
    const link = await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })
    link.focus()
    expect(await screen.findByText('Esta oferta venceu')).toBeInTheDocument()
    expect(storeLink()).not.toBeInTheDocument()
    expect(screen.queryByText(/R\$/)).not.toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: 'Fone azul' })).toHaveFocus())
  })

  it('aparelho com relógio adiantado confia na API e só repete a consulta a cada minuto', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const api = offersApi()
    visitOffers(detailPath('A'), () => new Date('2027-01-15T18:00:00Z'))
    expect(await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(50_000))
    expect(offerCalls(api)).toEqual([detailUrl('A')])
    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(offerCalls(api)).toHaveLength(2)
    expect(storeLink()).toBeInTheDocument()
  })

  it('aparelho com relógio atrasado confere a cada cinco minutos', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let over = false
    offersApi((url) => url === detailUrl('A') && over ? expired() : undefined)
    visitOffers(detailPath('A'), () => new Date('2027-01-15T06:00:00Z'))
    await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })
    over = true
    await act(() => vi.advanceTimersByTimeAsync(5 * 60_000))
    expect(await screen.findByText('Esta oferta venceu')).toBeInTheDocument()
    expect(storeLink()).not.toBeInTheDocument()
  })

  it('confere de novo quando a pessoa volta à aba, e não enquanto ela está fora', async () => {
    let over = false
    const api = offersApi((url) => url === detailUrl('A') && over ? expired() : undefined)
    await openWatching()
    over = true
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden')
    fireEvent(document, new Event('visibilitychange'))
    expect(offerCalls(api)).toHaveLength(1)
    visibility.mockReturnValue('visible')
    fireEvent(document, new Event('visibilitychange'))
    expect(await screen.findByText('Esta oferta venceu')).toBeInTheDocument()
    expect(storeLink()).not.toBeInTheDocument()
  })

  it('falha ao conferir antes do fim da validade não tira a oferta da tela', async () => {
    let calls = 0
    offersApi((url) => url === detailUrl('A') && ++calls > 1 ? Promise.reject(new TypeError('offline')) : undefined)
    await openWatching()
    fireEvent(document, new Event('visibilitychange'))
    await waitFor(() => expect(calls).toBe(2))
    await new Promise((done) => setTimeout(done, 0))
    expect(storeLink()).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('sem conferir a validade, não mantém o link', async () => {
    const end = Date.parse(publishedOffer('A').expires_at)
    let now = end - 300
    let calls = 0
    offersApi((url) => {
      if (url !== detailUrl('A') || ++calls === 1) return undefined
      now = end
      return Promise.reject(new TypeError('offline'))
    })
    visitOffers(detailPath('A'), () => new Date(now))
    await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })
    expect(await screen.findByRole('alert')).toHaveTextContent('Sem conexão com o BestPrice')
    expect(storeLink()).not.toBeInTheDocument()
  })
})

describe('entrada direta e falhas (AC06, AC08)', () => {
  it('anuncia o carregamento e o fim dele na mesma região (AC11)', async () => {
    const pending = deferred()
    offersApi((url) => url === detailUrl('A') ? pending.promise : undefined)
    visitOffers(detailPath('A'))
    const region = (await screen.findByText('Carregando oferta…')).parentElement
    expect(region).toHaveAttribute('role', 'status')
    pending.resolve(reply(200, offerDetailOf('A')))
    await waitFor(() => expect(region).toHaveTextContent('Oferta carregada.'))
    expect(region).toBeInTheDocument()
  })

  it('abre sem lista, omite o motivo da posição e volta à lista completa', async () => {
    offersApi()
    const { user } = visitOffers(detailPath('A'))
    expect(await screen.findByRole('heading', { level: 1, name: 'Fone azul' })).toBeInTheDocument()
    expect(facts()).not.toHaveProperty('Por que aparece nesta posição?')
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    expect(await screen.findByRole('heading', { level: 2, name: '4 ofertas' })).toBeInTheDocument()
  })

  it('oferta vencida aberta por endereço direto não inventa dados', async () => {
    offersApi((url) => url === detailUrl('B') ? expired() : undefined)
    visitOffers(detailPath('B'))
    expect(await screen.findByText('Esta oferta venceu')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Detalhe da oferta' })).toBeInTheDocument()
    expect(screen.queryByText(/A validade terminou/)).not.toBeInTheDocument()
  })

  it('oferta inexistente tem texto próprio', async () => {
    offersApi((url) => url === `${offersUrl}/nao-existe` ? offerError(404, 'not_found', 'Oferta não encontrada.') : undefined)
    visitOffers('/app/ofertas/nao-existe')
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Oferta não encontrada'))
    expect(screen.queryByRole('button', { name: 'Tentar novamente' })).not.toBeInTheDocument()
  })

  it('falha oferece nova tentativa', async () => {
    let failing = true
    offersApi((url) => url === detailUrl('A') && failing ? offerError(503, 'source_unavailable', 'Fonte fora.') : undefined)
    const { user } = visitOffers(detailPath('A'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Fonte de ofertas indisponível')
    failing = false
    await user.click(screen.getByRole('button', { name: 'Tentar novamente' }))
    expect(await screen.findByText('Queda de 20%')).toBeInTheDocument()
  })

  it('sessão expirada no detalhe leva ao login e volta à oferta', async () => {
    offersApi((url) => url === detailUrl('A') ? offerError(401, 'unauthenticated', 'Autenticação necessária.') : undefined)
    visitOffers(detailPath('A'))
    await screen.findByRole('heading', { level: 1, name: 'Entrar na sua conta' })
    expect(new URLSearchParams(window.location.search).get('returnTo')).toBe(detailPath('A'))
  })
})

it('imagem que não carrega vira o marcador (AC12)', async () => {
  offersApi()
  visitOffers(detailPath('B'))
  await screen.findByText('Primeira observação')
  const image = document.querySelector('main img')
  expect(image).toHaveAttribute('src', 'https://ofertas.invalid/imagem-fone-preto')
  expect(image).toHaveAttribute('referrerpolicy', 'no-referrer')
  fireEvent.error(image as Element)
  expect(screen.getByText('Sem imagem')).toBeInTheDocument()
  expect(document.querySelector('main img')).toBeNull()
})

it('percorrer lista, filtros e detalhe só faz leituras (AC13)', async () => {
  const api = offersApi()
  const { user } = visitOffers()
  await user.click(await screen.findByRole('button', { name: 'Filtros' }))
  await user.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
  await user.click(await screen.findByRole('link', { name: /Caixa de som/ }))
  const link = await screen.findByRole('link', { name: /Abrir no Mercado Livre/ })
  link.addEventListener('click', (event) => event.preventDefault())
  await user.click(link)
  await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
  await screen.findByRole('list', { name: 'Ofertas' })
  expect(api.mock.calls.filter(([, init]) => (init?.method ?? 'GET') !== 'GET')).toEqual([])
  expect(api.mock.calls.filter(([url]) => /tracked-products|alerts|notifications|ai\//.test(url))).toEqual([])
})

it('outra conta não herda lista, filtros nem posição (AC14)', async () => {
  const api = offersApi((url, init) => {
    if (url === '/api/auth/logout') return reply(204, null)
    if (url === '/api/auth/login' && init?.method === 'POST') return reply(200, { id: 'user-2', email: 'outra@example.com' })
    return undefined
  })
  // A mesma consulta nas duas contas: só uma nova chamada prova que a lista não veio da anterior.
  const { user } = visitOffers()
  await user.click(await screen.findByRole('link', { name: /Caixa de som/ }))
  await screen.findByText(/com cupom$/)
  await user.click(screen.getByRole('button', { name: /pessoa@example.com|Conta/ }))
  await user.click(await screen.findByRole('button', { name: 'Sair' }))
  await titleFocused('Entrar na sua conta')
  await user.type(screen.getByLabelText('E-mail'), 'outra@example.com')
  await user.type(screen.getByLabelText('Senha', { selector: 'input' }), 'senha-de-teste')
  await user.click(screen.getByRole('button', { name: 'Entrar' }))
  await user.click(within(await screen.findByRole('navigation', { name: 'Espaço de compras' })).getByRole('link', { name: 'Ofertas' }))
  await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
  expect(offerCalls(api).filter((url) => url === offersUrl)).toHaveLength(2)
  await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: 'Ofertas' })).toHaveFocus())
})
