import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, vi } from 'vitest'
import { App } from '../App'
import type { Favorite, FavoritePage, Offer, OfferDetail, OfferPage } from '../features/discovery/api'
import { fakeApi, reply, type Route } from './fakeApi'

// Os exemplos publicados no contrato da 0091, os mesmos conferidos pelo backend. Neles, só a A está salva.
const files = import.meta.glob<unknown>('../../../specs/0091-favoritos-privados-de-ofertas/examples/v1/*.json', { eager: true, import: 'default' })
function published<T>(name: string): T {
  const found = Object.entries(files).find(([path]) => path.endsWith(`/${name}.json`))
  if (!found) throw new Error(`Exemplo ${name} não encontrado`)
  return structuredClone(found[1]) as T
}

/** 10h30 do cenário de referência: 07h30 em Brasília, o fuso fixo dos testes. */
export const scenarioNow = new Date('2027-01-15T10:30:00Z')
export const offersUrl = '/api/discovery/v1/offers'
export const favoritesUrl = '/api/discovery/v1/favorites'
export const favoritePage = (overrides: Partial<FavoritePage> = {}): FavoritePage => ({ ...published<FavoritePage>('favorites'), ...overrides })
/** Os três favoritos publicados: em vigor (A), vencido (B) e indisponível. */
export function publishedFavorite<Status extends Favorite['status']>(status: Status): Extract<Favorite, { status: Status }> {
  const found = favoritePage().items.find((item): item is Extract<Favorite, { status: Status }> => item.status === status)
  if (!found) throw new Error(`Favorito ${status} não encontrado`)
  return found
}
export const offerPage = (overrides: Partial<OfferPage> = {}): OfferPage => ({ ...published<OfferPage>('list'), ...overrides })
/** A: queda. C: preço conferido de novo sem mudar. B: uma só conferência. D: cupom. */
export function publishedOffer(letter: 'A' | 'B' | 'C' | 'D'): Offer {
  const id = `00000000-0000-0000-0000-00000000000${'ABCD'.indexOf(letter) + 1}`
  const found = offerPage().items.find((item) => item.id === id)
  if (!found) throw new Error(`Oferta ${letter} não encontrada`)
  return found
}
export const offerDetailOf = (letter: 'A' | 'B' | 'C' | 'D'): OfferDetail => {
  if (letter === 'A') return published<OfferDetail>('detail')
  const offer = publishedOffer(letter)
  return { ...offer, price_history: offer.assessment.coverage && [{ observed_at: offer.assessment.coverage.starts_at, price: offer.price }] }
}
export const manyOffers = (count: number, from = 1): Offer[] => Array.from({ length: count }, (_, index) => ({
  ...publishedOffer('C'), id: `10000000-0000-0000-0000-${String(from + index).padStart(12, '0')}`, title: `Oferta ${from + index}`,
}))
/** Erro plano da descoberta (contrato 0084). */
export const offerError = (status: number, code: string, message: string, field: string | null = null) => reply(status, { code, field, message })

/** API com os exemplos publicados; a rota do teste tem prioridade. */
export function offersApi(route: Route = () => undefined) {
  return fakeApi((url, init) => {
    const custom = route(url, init)
    if (custom !== undefined) return custom
    if (url === offersUrl || url.startsWith(`${offersUrl}?`)) return reply(200, offerPage())
    const letter = (['A', 'B', 'C', 'D'] as const).find((item) => url === `${offersUrl}/${publishedOffer(item).id}`)
    return letter ? reply(200, offerDetailOf(letter)) : undefined
  })
}

/**
 * API que lembra o que foi salvo e marca lista, detalhe e Salvas de acordo. A rota do teste tem
 * prioridade; o que ela responder não muda o que está salvo.
 */
export function favoritesApi(saved: string[] = [], route: Route = () => undefined) {
  const favorites = new Set(saved)
  const mark = <T extends Offer>(offer: T): T => ({ ...offer, favorite: favorites.has(offer.id) })
  const letters = ['A', 'B', 'C', 'D'] as const
  const mock = offersApi((url, init) => {
    const custom = route(url, init)
    if (custom !== undefined) return custom
    const id = url.split('?')[0].split('/').pop() ?? ''
    if (url.startsWith(`${favoritesUrl}/`) && init?.method === 'PUT') { favorites.add(id); return reply(204, null) }
    if (url.startsWith(`${favoritesUrl}/`) && init?.method === 'DELETE') { favorites.delete(id); return reply(204, null) }
    const known = letters.find((letter) => publishedOffer(letter).id === id)
    if (url === favoritesUrl) {
      const items = [...favorites].reverse().flatMap((offer_id): Favorite[] => {
        const letter = letters.find((item) => publishedOffer(item).id === offer_id)
        return letter ? [{ offer_id, saved_at: '2027-01-15T10:30:00Z', status: 'active', offer: mark(publishedOffer(letter)) }] : []
      })
      return reply(200, favoritePage({ items }))
    }
    if (url === offersUrl || url.startsWith(`${offersUrl}?`)) return reply(200, offerPage({ items: offerPage().items.map(mark) }))
    return known && url === `${offersUrl}/${id}` ? reply(200, mark(offerDetailOf(known))) : undefined
  })
  return { mock, favorites }
}
export const writes = (mock: ReturnType<typeof fakeApi>) => mock.mock.calls
  .filter(([, init]) => (init?.method ?? 'GET') !== 'GET').map(([url, init]) => `${init?.method} ${url}`)

export const offerCalls = (mock: ReturnType<typeof fakeApi>) => mock.mock.calls.map(([url]) => url).filter((url) => url.startsWith(offersUrl))

/**
 * Espera a página pôr o foco no título, um quadro depois de aparecer. Quem digita ou confere o foco
 * antes disso depende da velocidade da máquina.
 */
export async function titleFocused(name: string) {
  const title = await screen.findByRole('heading', { level: 1, name })
  await waitFor(() => expect(title).toHaveFocus())
}

/**
 * Espera o foco chegar ao elemento. Enquanto espera, olha só quem está em foco: procurar na página inteira
 * custa mais que o intervalo entre as tentativas e, com a máquina ocupada, impede a tela de terminar (#513).
 */
export async function focusReaches(role: 'button' | 'heading' | 'link', options: { name: string | RegExp; level?: number }) {
  await waitFor(() => {
    expect(document.activeElement).toHaveRole(role)
    expect(document.activeElement).toHaveAccessibleName(options.name)
  })
  expect(screen.getByRole(role, options)).toHaveFocus()
}

export function visitOffers(path = '/app/ofertas', clock: () => Date = () => scenarioNow) {
  // Como no Chrome atual, devolve uma promessa: um efeito não pode retorná-la ao React.
  const scrollTo = vi.fn(() => Promise.resolve())
  vi.stubGlobal('scrollTo', scrollTo)
  window.history.replaceState({}, '', path)
  return { user: userEvent.setup(), scrollTo, ...render(<App clock={clock} />) }
}
