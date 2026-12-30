import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { act } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { deferred, reply, type Route } from '../../test/fakeApi'
import {
  favoritePage, favoritesApi, favoritesUrl, focusReaches, offerCalls, offerDetailOf, offerError, offerPage, offersUrl, publishedFavorite,
  publishedOffer, titleFocused, visitOffers, writes,
} from '../../test/offersHarness'
import type { Favorite } from './api'

afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals() })

type Letter = 'A' | 'B' | 'C' | 'D'
const names: Record<Letter, string> = { A: 'Fone azul, vendedor loja-1, variante azul', B: 'Fone preto, vendedor loja-1, variante preto',
  C: 'Fone azul, vendedor loja-2, variante azul', D: 'Caixa de som portátil, vendedor loja-3' }
const idOf = (letter: Letter) => publishedOffer(letter).id
const savedPath = '/app/ofertas/salvas'
const detailPath = (letter: Letter) => `/app/ofertas/${idOf(letter)}`
const write = (method: 'PUT' | 'DELETE', letter: Letter) => `${method} ${favoritesUrl}/${idOf(letter)}`
const save = (letter: Letter) => screen.findByRole('button', { name: `Salvar nos favoritos: ${names[letter]}` })
const unsave = (letter: Letter) => screen.findByRole('button', { name: `Remover dos favoritos: ${names[letter]}` })
const savedCards = () => within(screen.getByRole('list', { name: 'Ofertas salvas' })).getAllByRole('listitem')
/** Responde às gravações com o que o teste decidir. */
const onWrite = (answer: () => unknown): Route => (_url, init) => init?.method === 'PUT' || init?.method === 'DELETE' ? answer() : undefined

describe('salvar e remover (AC01)', () => {
  it('no cartão, marca só a oferta escolhida, anuncia e não abre o detalhe', async () => {
    const { mock } = favoritesApi()
    const { user } = visitOffers()
    const button = await save('D')
    await user.click(button)
    expect(await unsave('D')).toBe(button)
    expect(button).toHaveFocus()
    expect(await screen.findByText(`Oferta salva nos favoritos: ${names.D}.`)).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /^Salvar nos favoritos/ })).toHaveLength(3)
    expect(window.location.pathname).toBe('/app/ofertas')
    await user.click(button)
    expect(await save('D')).toBe(button)
    expect(await screen.findByText(`Oferta removida dos favoritos: ${names.D}.`)).toBeInTheDocument()
    expect(writes(mock)).toEqual([write('PUT', 'D'), write('DELETE', 'D')])
  })

  it('o detalhe repete o estado da lista, e a lista o do detalhe, sem nova consulta da lista', async () => {
    const { mock } = favoritesApi()
    const { user } = visitOffers()
    await user.click(await save('A'))
    await unsave('A')
    await user.click(screen.getByRole('link', { name: `Ver oferta: ${names.A}` }))
    const button = await screen.findByRole('button', { name: 'Remover dos favoritos' })
    expect(screen.getByRole('heading', { level: 2, name: 'Favoritos' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver ofertas salvas' })).toHaveAttribute('href', savedPath)
    await user.click(button)
    expect(await screen.findByRole('button', { name: 'Salvar nos favoritos' })).toBe(button)
    expect(screen.getByText('Salva a oferta para consultar depois.')).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    expect(await save('A')).toBeInTheDocument()
    expect(offerCalls(mock).filter((url) => url === offersUrl)).toHaveLength(1)
  })

  it('recarregar mantém o que foi salvo', async () => {
    favoritesApi()
    const first = visitOffers()
    await first.user.click(await save('C'))
    await unsave('C')
    first.unmount()
    visitOffers()
    expect(await unsave('C')).toBeInTheDocument()
  })

  it('salva só com o teclado', async () => {
    const { mock } = favoritesApi()
    const { user } = visitOffers()
    ;(await save('A')).focus()
    await user.keyboard('{Enter}')
    expect(await unsave('A')).toHaveFocus()
    await user.keyboard(' ')
    expect(await save('A')).toHaveFocus()
    expect(writes(mock)).toEqual([write('PUT', 'A'), write('DELETE', 'A')])
  })

  it('tecla mantida: Enter não repete a ação, e Tab segue adiante (AC12)', async () => {
    favoritesApi()
    visitOffers()
    const button = await save('A')
    // `fireEvent` devolve `false` quando a página cancela o que o navegador faria com a tecla.
    expect(fireEvent.keyDown(button, { key: 'Enter', repeat: true })).toBe(false)
    for (const key of ['Tab', 'ArrowDown', 'PageDown']) expect(fireEvent.keyDown(button, { key, repeat: true })).toBe(true)
  })

  it('variantes com o mesmo título e vendedor têm nomes diferentes (AC12)', async () => {
    const [first, second] = ['110V', '220V'].map((variant, index) => ({ ...publishedOffer('D'), id: idOf(index ? 'C' : 'D'), variant }))
    const { mock } = favoritesApi([], (url) => url === offersUrl ? reply(200, offerPage({ items: [first, second] })) : undefined)
    const { user } = visitOffers()
    await user.click(await screen.findByRole('button', { name: `Salvar nos favoritos: ${names.D}, variante 220V` }))
    expect(await screen.findByText(`Oferta salva nos favoritos: ${names.D}, variante 220V.`)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: `Salvar nos favoritos: ${names.D}, variante 110V` })).toBeInTheDocument()
    expect(writes(mock)).toEqual([write('PUT', 'C')])
  })

  it('remover em Salvas desmarca a lista guardada', async () => {
    const { mock } = favoritesApi([idOf('A')])
    const { user } = visitOffers()
    await unsave('A')
    await user.click(screen.getByRole('link', { name: 'Salvas' }))
    await titleFocused('Ofertas salvas')
    await user.click(await unsave('A'))
    await screen.findByRole('heading', { level: 2, name: 'Nenhuma oferta salva' })
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    expect(await save('A')).toBeInTheDocument()
    expect(offerCalls(mock)).toEqual([offersUrl])
  })
})

describe('envio e falha (AC09)', () => {
  it('só muda depois da confirmação, e cliques repetidos geram um único pedido', async () => {
    const answer = deferred()
    const { mock } = favoritesApi([], onWrite(() => answer.promise))
    const { user } = visitOffers()
    const button = await save('A')
    // Dois cliques antes de a tela ser desenhada de novo, e outros depois.
    act(() => { button.click(); button.click() })
    await user.tripleClick(button)
    expect(button).toHaveAccessibleName(`Salvar nos favoritos: ${names.A}`)
    expect(button).toHaveAttribute('aria-busy', 'true')
    expect(button).toHaveFocus()
    expect(screen.queryByText(/^Oferta salva/)).not.toBeInTheDocument()
    await act(async () => answer.resolve(reply(204, null)))
    expect(await unsave('A')).toHaveAttribute('aria-busy', 'false')
    expect(writes(mock)).toEqual([write('PUT', 'A')])
  })

  it.each<[string, () => unknown, RegExp]>([
    ['fonte indisponível', () => offerError(503, 'source_unavailable', 'x'), /^Não foi possível salvar a oferta\. Tente novamente\.$/],
    ['sem conexão', () => Promise.reject(new TypeError('fora')), /^Não foi possível salvar a oferta\. Confira sua internet/],
    ['oferta vencida', () => offerError(410, 'expired', 'x'), /^Esta oferta venceu e não pode mais ser salva\.$/],
    ['oferta apagada', () => offerError(404, 'not_found', 'x'), /^Esta oferta saiu da vitrine e não pode mais ser salva\.$/],
    ['vitrine desligada', () => offerError(503, 'disabled', 'x'), /^As ofertas foram desativadas/],
    ['resposta que não confirma', () => reply(200, {}), /^Não foi possível salvar a oferta\. Tente novamente\.$/],
  ])('%s: mantém a marcação, explica ao lado e permite tentar de novo', async (_name, failure, text) => {
    let failing = true
    favoritesApi([], onWrite(() => failing ? failure() : undefined))
    const { user } = visitOffers()
    const button = await save('A')
    await user.click(button)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(text)
    expect(button.closest('li')).toContainElement(alert)
    expect(button).toHaveAccessibleName(`Salvar nos favoritos: ${names.A}`)
    expect(button).toHaveAccessibleDescription(text)
    expect(screen.queryByText(/^Oferta salva/)).not.toBeInTheDocument()
    failing = false
    await user.click(button)
    expect(await unsave('A')).toBe(button)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('falha ao remover no detalhe não diz que removeu', async () => {
    favoritesApi([idOf('A')], onWrite(() => offerError(503, 'source_unavailable', 'x')))
    const { user } = visitOffers(detailPath('A'))
    await user.click(await screen.findByRole('button', { name: 'Remover dos favoritos' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível remover a oferta. Tente novamente.')
    expect(screen.getByRole('button', { name: 'Remover dos favoritos' })).toBeInTheDocument()
  })
})

describe('estado confirmado prevalece (AC10)', () => {
  it('troca de tela antes da resposta', async () => {
    const answer = deferred()
    const { mock } = favoritesApi([], onWrite(() => answer.promise))
    const { user } = visitOffers()
    await user.click(await save('A'))
    await user.click(screen.getByRole('link', { name: `Ver oferta: ${names.A}` }))
    const button = await screen.findByRole('button', { name: 'Salvar nos favoritos' })
    expect(button).toHaveAttribute('aria-busy', 'true')
    await user.click(button)
    await act(async () => answer.resolve(reply(204, null)))
    expect(await screen.findByRole('button', { name: 'Remover dos favoritos' })).toBe(button)
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    expect(await unsave('A')).toBeInTheDocument()
    expect(writes(mock)).toEqual([write('PUT', 'A')])
  })

  it('consulta iniciada antes da confirmação não desfaz a marca', async () => {
    const slow = deferred()
    const written = deferred()
    favoritesApi([], (url, init) => init?.method === 'PUT' ? written.promise : url === `${offersUrl}/${idOf('A')}` ? slow.promise : undefined)
    const { user } = visitOffers()
    await user.click(await save('A'))
    await user.click(screen.getByRole('link', { name: `Ver oferta: ${names.A}` }))
    await screen.findByText('Carregando oferta…')
    await act(async () => written.resolve(reply(204, null)))
    await act(async () => slow.resolve(reply(200, { ...offerDetailOf('A'), favorite: false })))
    expect(await screen.findByRole('button', { name: 'Remover dos favoritos' })).toBeInTheDocument()
  })

  it('consulta posterior traz a mudança feita em outra aba, também na lista guardada', async () => {
    const { favorites } = favoritesApi()
    const { user } = visitOffers()
    await user.click(await save('A'))
    await unsave('A')
    favorites.clear()
    await user.click(screen.getByRole('link', { name: `Ver oferta: ${names.A}` }))
    expect(await screen.findByRole('button', { name: 'Salvar nos favoritos' })).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    expect(await save('A')).toBeInTheDocument()
  })

  it('mais ofertas chegando depois da confirmação não apagam a marca', async () => {
    const more = deferred()
    favoritesApi([], (url) => url === offersUrl ? reply(200, offerPage({ items: [publishedOffer('C')], next_cursor: 'c-1' }))
      : url === `${offersUrl}?cursor=c-1` ? more.promise : undefined)
    const { user } = visitOffers()
    await user.click(await screen.findByRole('button', { name: 'Mostrar mais ofertas' }))
    await user.click(await save('C'))
    await unsave('C')
    await act(async () => more.resolve(reply(200, offerPage({ items: [{ ...publishedOffer('D'), favorite: true }] }))))
    expect(await unsave('D')).toBeInTheDocument()
    expect(await unsave('C')).toBeInTheDocument()
  })
})

describe('envio que termina em outra tela (AC10)', () => {
  it('salva na vitrine, a oferta aparece em Salvas mesmo que a consulta tenha chegado antes', async () => {
    const written = deferred()
    const { favorites } = favoritesApi([], onWrite(() => written.promise))
    const { user } = visitOffers()
    await user.click(await save('A'))
    await user.click(screen.getByRole('link', { name: 'Salvas' }))
    await screen.findByRole('heading', { level: 2, name: 'Nenhuma oferta salva' })
    favorites.add(idOf('A'))
    await act(async () => written.resolve(reply(204, null)))
    expect(await unsave('A')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: '1 oferta salva' })).toBeInTheDocument()
  })

  it('vale também para quem sai de Ofertas e volta', async () => {
    const written = deferred()
    const { mock } = favoritesApi([], onWrite(() => written.promise))
    const { user } = visitOffers()
    await user.click(await save('A'))
    const menu = within(screen.getByRole('navigation', { name: 'Espaço de compras' }))
    await user.click(menu.getByRole('link', { name: 'Histórico' }))
    await waitFor(() => expect(window.location.pathname).toBe('/app/history'))
    await user.click(menu.getByRole('link', { name: 'Ofertas' }))
    expect(await save('A')).toHaveAttribute('aria-busy', 'true')
    await act(async () => written.resolve(reply(204, null)))
    expect(await unsave('A')).toBeInTheDocument()
    expect(screen.getByText(`Oferta salva nos favoritos: ${names.A}.`)).toBeInTheDocument()
    expect(writes(mock)).toEqual([write('PUT', 'A')])
  })

  it('o aviso de falha some quando uma consulta posterior mostra que a oferta foi salva', async () => {
    const { favorites } = favoritesApi([], (url, init) => {
      if (init?.method !== 'PUT') return undefined
      // Gravou, mas a resposta se perdeu.
      favorites.add(url.split('/').pop() ?? '')
      return Promise.reject(new TypeError('fora'))
    })
    const { user } = visitOffers()
    await user.click(await save('A'))
    await screen.findByRole('alert')
    await user.click(screen.getByRole('link', { name: `Ver oferta: ${names.A}` }))
    await screen.findByRole('button', { name: 'Remover dos favoritos' })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('Salvas', () => {
  it('mostra em vigor, vencida e indisponível, cada uma só com o que pode (AC05, AC06)', async () => {
    favoritesApi([], (url) => url === favoritesUrl ? reply(200, favoritePage()) : undefined)
    const { user } = visitOffers()
    await user.click(await screen.findByRole('link', { name: 'Salvas' }))
    await titleFocused('Ofertas salvas')
    expect(await screen.findByRole('heading', { level: 2, name: '3 ofertas salvas' })).toBeInTheDocument()
    expect(screen.getByText(/Dados de demonstração/)).toBeInTheDocument()
    const [unavailable, expired, active] = savedCards()
    expect(active).toHaveTextContent(/Fone azul.*R\$\s80,00.*Queda de 20%/)
    expect(within(active).getByRole('link')).toHaveAccessibleName(`Ver oferta: ${names.A}`)
    expect(expired).toHaveTextContent(/Fone preto.*Venceu em 15\/01\/2027 às 08h00/)
    expect(expired).toHaveTextContent('Oferta vencida')
    expect(unavailable).toHaveTextContent(/Oferta indisponível.*Salva em 15\/01\/2027 às 07h32/)
    for (const card of [expired, unavailable]) {
      expect(card).not.toHaveTextContent('R$')
      expect(within(card).queryByRole('link')).not.toBeInTheDocument()
    }
  })

  it('remover leva o foco à seguinte e, no fim, ao aviso de que não há nenhuma (AC12)', async () => {
    const { mock } = favoritesApi([idOf('A'), idOf('C'), idOf('D')])
    const { user } = visitOffers(savedPath)
    await titleFocused('Ofertas salvas')
    await user.click(await unsave('C'))
    await waitFor(() => expect(savedCards()).toHaveLength(2))
    // No título, e não no botão: outro Enter não pode remover a seguinte.
    expect(within(savedCards()[1]).getByRole('heading', { level: 3, name: 'Fone azul' })).toHaveFocus()
    expect(screen.getByRole('heading', { level: 2, name: '2 ofertas salvas' })).toBeInTheDocument()
    await user.click(await unsave('A'))
    await focusReaches('heading', { level: 2, name: '1 oferta salva' })
    await user.click(await unsave('D'))
    expect(await screen.findByRole('heading', { level: 2, name: 'Nenhuma oferta salva' })).toHaveFocus()
    expect(writes(mock)).toEqual([write('DELETE', 'C'), write('DELETE', 'A'), write('DELETE', 'D')])
  })

  it('remove a vencida e a indisponível', async () => {
    const { mock } = favoritesApi([], (url) => url === favoritesUrl ? reply(200, favoritePage()) : undefined)
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('button', { name: 'Remover dos favoritos: oferta salva em 15/01/2027 às 07h32' }))
    await waitFor(() => expect(savedCards()).toHaveLength(2))
    await user.click(await unsave('B'))
    await waitFor(() => expect(savedCards()).toHaveLength(1))
    expect(writes(mock)).toEqual([`DELETE ${favoritesUrl}/${publishedFavorite('unavailable').offer_id}`, write('DELETE', 'B')])
  })

  it('falha ao remover mantém a oferta e explica no cartão (AC09)', async () => {
    favoritesApi([idOf('A')], onWrite(() => offerError(503, 'source_unavailable', 'x')))
    const { user } = visitOffers(savedPath)
    await user.click(await unsave('A'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível remover a oferta. Tente novamente.')
    expect(savedCards()).toHaveLength(1)
  })

  const pages: Record<string, Favorite[]> = {
    '': [publishedFavorite('active')], '?cursor=c-1': [publishedFavorite('expired'), publishedFavorite('unavailable')],
  }
  const paged = (route: Route = () => undefined): Route => (url, init) => {
    const custom = route(url, init)
    if (custom !== undefined) return custom
    const items = url.startsWith(favoritesUrl) && !init?.method ? pages[url.slice(favoritesUrl.length)] : undefined
    return items && reply(200, favoritePage({ items, next_cursor: url === favoritesUrl ? 'c-1' : null }))
  }

  it('mostra mais, foca a primeira nova e recupera a falha (AC04)', async () => {
    let failing = true
    favoritesApi([], paged((url) => url.endsWith('cursor=c-1') && failing ? offerError(503, 'source_unavailable', 'x') : undefined))
    const { user } = visitOffers(savedPath)
    const more = await screen.findByRole('button', { name: 'Mostrar mais ofertas' })
    expect(screen.getByRole('heading', { level: 2, name: 'Mostrando 1 oferta salva' })).toBeInTheDocument()
    await user.click(more)
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar mais ofertas')
    expect(savedCards()).toHaveLength(1)
    failing = false
    await user.click(more)
    await waitFor(() => expect(savedCards()).toHaveLength(3))
    expect(screen.getByRole('heading', { level: 3, name: 'Fone preto' })).toHaveFocus()
    expect(screen.queryByRole('button', { name: 'Mostrar mais ofertas' })).not.toBeInTheDocument()
  })

  it('remover enquanto mais ofertas chegam mantém a contagem anunciada igual à mostrada', async () => {
    const next = deferred()
    const [first, second] = [publishedFavorite('active'), publishedFavorite('expired')]
    favoritesApi([], (url, init) => init?.method ? undefined : url === favoritesUrl ? reply(200, favoritePage({ items: [first, second], next_cursor: 'c-1' }))
      : url.startsWith(favoritesUrl) ? next.promise : undefined)
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('button', { name: 'Mostrar mais ofertas' }))
    await user.click(await unsave('A'))
    await waitFor(() => expect(savedCards()).toHaveLength(1))
    await act(async () => next.resolve(reply(200, favoritePage({ items: [publishedFavorite('unavailable')], next_cursor: null }))))
    expect(await screen.findByRole('heading', { level: 2, name: '2 ofertas salvas' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('2 ofertas salvas')
  })

  it('duas remoções em andamento levam o foco à próxima que ficou', async () => {
    const [first, second] = [deferred(), deferred()]
    favoritesApi([idOf('A'), idOf('B'), idOf('C'), idOf('D')], (url, init) => init?.method === 'DELETE' ? (url.endsWith(idOf('D')) ? first : second).promise : undefined)
    const { user } = visitOffers(savedPath)
    await titleFocused('Ofertas salvas')
    await user.click(await unsave('D'))
    await user.click(await unsave('C'))
    await act(async () => first.resolve(reply(204, null)))
    await act(async () => second.resolve(reply(204, null)))
    await waitFor(() => expect(savedCards()).toHaveLength(2))
    expect(screen.getByRole('heading', { level: 3, name: 'Fone preto' })).toHaveFocus()
  })

  it('o detalhe aberto antes não rouba o foco de uma nova visita a Salvas', async () => {
    favoritesApi([idOf('A'), idOf('C')])
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('link', { name: `Ver oferta: ${names.A}` }))
    await screen.findByRole('button', { name: 'Remover dos favoritos' })
    await user.click(within(screen.getByRole('navigation', { name: 'Espaço de compras' })).getByRole('link', { name: 'Ofertas' }))
    await screen.findByRole('heading', { level: 2, name: '4 ofertas' })
    await user.click(screen.getByRole('link', { name: 'Salvas' }))
    await unsave('A')
    await titleFocused('Ofertas salvas')
  })

  it('esvaziar a primeira página busca as que restam', async () => {
    let first = true
    favoritesApi([], (url, init) => {
      if (url !== favoritesUrl || init?.method) return undefined
      const answer = reply(200, favoritePage(first ? { items: pages[''], next_cursor: 'c-1' } : { items: pages['?cursor=c-1'] }))
      first = false
      return answer
    })
    const { user } = visitOffers(savedPath)
    await user.click(await unsave('A'))
    expect(await unsave('B')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Nenhuma oferta salva' })).not.toBeInTheDocument()
  })

  it('sem favoritos, explica como salvar (AC14)', async () => {
    favoritesApi()
    visitOffers(savedPath)
    expect(await screen.findByRole('heading', { level: 2, name: 'Nenhuma oferta salva' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver ofertas' })).toHaveAttribute('href', '/app/ofertas')
    await titleFocused('Ofertas salvas')
  })

  it.each<[string, () => unknown, string]>([
    ['banco indisponível', () => offerError(503, 'source_unavailable', 'x'), 'Não foi possível carregar as ofertas salvas'],
    ['resposta fora do contrato', () => reply(200, { items: [] }), 'Resposta inesperada'],
    ['sem conexão', () => Promise.reject(new TypeError('fora')), 'Sem conexão com o BestPrice'],
  ])('%s tem texto próprio e nova tentativa (AC14)', async (_name, failure, title) => {
    let failing = true
    favoritesApi([idOf('A')], (url) => url === favoritesUrl && failing ? failure() : undefined)
    const { user } = visitOffers(savedPath)
    expect(await screen.findByRole('alert')).toHaveTextContent(title)
    // Ninguém aciona o botão antes do primeiro quadro, que leva o foco ao título. Sem esperar, o teste
    // falha quando esse quadro cai entre o clique e a chegada da lista.
    await titleFocused('Ofertas salvas')
    failing = false
    await user.click(screen.getByRole('button', { name: 'Tentar novamente' }))
    expect(await unsave('A')).toBeInTheDocument()
    await focusReaches('heading', { level: 2, name: '1 oferta salva' })
  })

  it('volta à lista sem nova consulta, com o foco em Salvas', async () => {
    const { mock } = favoritesApi([idOf('A')])
    const { user } = visitOffers('/app/ofertas?q=fone')
    await user.click(await screen.findByRole('link', { name: 'Salvas' }))
    await unsave('A')
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas' }))
    await focusReaches('link', { name: 'Salvas' })
    expect(window.location.search).toBe('?q=fone')
    expect(offerCalls(mock)).toEqual([`${offersUrl}?q=fone`])
  })

  it.each([
    ['pelo link da página', async (user: ReturnType<typeof visitOffers>['user']) => { await user.click(screen.getByRole('link', { name: 'Voltar para ofertas salvas' })) }],
    ['pelo navegador', async () => { await act(async () => { window.history.back() }) }],
  ])('do detalhe aberto em Salvas, volta a Salvas %s, atualizada e com o foco na oferta', async (_, goBack) => {
    const { favorites } = favoritesApi([idOf('A'), idOf('C')])
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('link', { name: `Ver oferta: ${names.A}` }))
    await screen.findByRole('button', { name: 'Remover dos favoritos' })
    expect(screen.queryByText('Por que aparece nesta posição?')).not.toBeInTheDocument()
    favorites.delete(idOf('C'))
    await goBack(user)
    await waitFor(() => expect(savedCards()).toHaveLength(1))
    await focusReaches('link', { name: `Ver oferta: ${names.A}` })
  })

  it('a oferta que venceu com o detalhe aberto recebe o foco no título ao voltar', async () => {
    let expired = false
    favoritesApi([idOf('B')], (url) => url === favoritesUrl && expired ? reply(200, favoritePage({ items: [publishedFavorite('expired')] })) : undefined)
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('link', { name: `Ver oferta: ${names.B}` }))
    await screen.findByRole('button', { name: 'Remover dos favoritos' })
    expired = true
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas salvas' }))
    await screen.findByText('Oferta vencida')
    await focusReaches('heading', { level: 3, name: 'Fone preto' })
  })

  it('na volta lenta, a lista que chega não tira o foco de quem já se moveu', async () => {
    const slow = deferred()
    let returning = false
    favoritesApi([idOf('A')], (url) => url === favoritesUrl && returning ? slow.promise : undefined)
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('link', { name: `Ver oferta: ${names.A}` }))
    await screen.findByRole('button', { name: 'Remover dos favoritos' })
    returning = true
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas salvas' }))
    await titleFocused('Ofertas salvas')
    const back = screen.getByRole('link', { name: 'Voltar para ofertas' })
    back.focus()
    await act(async () => slow.resolve(reply(200, favoritePage({ items: [publishedFavorite('active')] }))))
    await unsave('A')
    expect(back).toHaveFocus()
  })

  it('oferta removida no detalhe não está mais em Salvas ao voltar (AC01)', async () => {
    favoritesApi([idOf('A'), idOf('C')])
    const { user } = visitOffers(savedPath)
    await user.click(await screen.findByRole('link', { name: `Ver oferta: ${names.A}` }))
    await user.click(await screen.findByRole('button', { name: 'Remover dos favoritos' }))
    await screen.findByRole('button', { name: 'Salvar nos favoritos' })
    await user.click(screen.getByRole('link', { name: 'Voltar para ofertas salvas' }))
    expect(await unsave('C')).toBeInTheDocument()
    expect(savedCards()).toHaveLength(1)
  })

  it('com a vitrine desligada, continua acessível para limpar (AC06)', async () => {
    favoritesApi([], (url) => url === offersUrl ? offerError(503, 'disabled', 'x')
      : url === favoritesUrl ? reply(200, favoritePage({ items: [publishedFavorite('unavailable')] })) : undefined)
    const { user } = visitOffers()
    await screen.findByText('As ofertas não estão disponíveis')
    await user.click(screen.getByRole('link', { name: 'Salvas' }))
    await user.click(await screen.findByRole('button', { name: /^Remover dos favoritos: oferta salva em/ }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Nenhuma oferta salva' })).toBeInTheDocument()
  })
})

describe('sessão (AC11)', () => {
  const login: Route = (url, init) => {
    if (url === '/api/auth/logout') return reply(204, null)
    if (url === '/api/auth/login' && init?.method === 'POST') return reply(200, { id: 'user-2', email: 'outra@example.com' })
    return undefined
  }
  async function enter(user: ReturnType<typeof visitOffers>['user']) {
    await titleFocused('Entrar na sua conta')
    await user.type(screen.getByLabelText('E-mail'), 'outra@example.com')
    await user.type(screen.getByLabelText('Senha', { selector: 'input' }), 'senha-de-teste')
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
  }

  it('encerrada ao salvar, leva ao login', async () => {
    favoritesApi([], onWrite(() => offerError(401, 'unauthenticated', 'Autenticação necessária.')))
    const { user } = visitOffers()
    await user.click(await save('A'))
    await titleFocused('Entrar na sua conta')
  })

  it('encerrada em Salvas, volta a Salvas depois do login', async () => {
    let signedIn = false
    favoritesApi([idOf('A')], (url, init) => {
      if (url === '/api/auth/login') signedIn = true
      return url === favoritesUrl && !signedIn ? offerError(401, 'unauthenticated', 'Autenticação necessária.') : login(url, init)
    })
    const { user } = visitOffers(savedPath)
    await enter(user)
    expect(await unsave('A')).toBeInTheDocument()
    expect(window.location.pathname).toBe(savedPath)
  })

  it('outra conta não vê a marca da anterior, nem a de um envio que termina depois', async () => {
    const late = deferred()
    const { favorites } = favoritesApi([], (url, init) => init?.method === 'PUT' && url.endsWith(idOf('D')) ? late.promise : login(url, init))
    const { user } = visitOffers()
    await user.click(await save('A'))
    await unsave('A')
    await user.click(await save('D'))
    await user.click(screen.getByRole('button', { name: /pessoa@example.com|Conta/ }))
    await user.click(await screen.findByRole('button', { name: 'Sair' }))
    favorites.clear()
    await enter(user)
    await user.click(within(await screen.findByRole('navigation', { name: 'Espaço de compras' })).getByRole('link', { name: 'Ofertas' }))
    await save('A')
    await act(async () => late.resolve(reply(204, null)))
    expect(await save('D')).toBeInTheDocument()
    expect(screen.queryByText(/^Oferta salva/)).not.toBeInTheDocument()
  })
})

it('salvar não toca monitoramento, alertas, avisos nem IA (AC07)', async () => {
  const { mock } = favoritesApi()
  const { user } = visitOffers()
  await user.click(await save('A'))
  await user.click(await unsave('A'))
  await save('A')
  expect(mock.mock.calls.filter(([url]) => /tracked-products|alerts|notifications|ai\//.test(url))).toEqual([])
  expect(offerCalls(mock)).toEqual([offersUrl])
})

it('Salvas diz que salvar não acompanha o preço nem avisa, sem citar monitoramento (0098/AC08)', async () => {
  favoritesApi()
  visitOffers('/app/ofertas/salvas')
  expect(await screen.findByRole('heading', { level: 1, name: 'Ofertas salvas' })).toBeInTheDocument()
  expect(screen.getByText('Só você vê esta lista. Salvar não acompanha o preço nem envia avisos.')).toBeInTheDocument()
  expect(document.body).not.toHaveTextContent(/monitor/i)
})
