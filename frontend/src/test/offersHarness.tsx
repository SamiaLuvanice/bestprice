import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, vi } from 'vitest'
import { App } from '../App'
import type { Offer, OfferDetail, OfferPage } from '../features/discovery/api'
import { fakeApi, reply, type Route } from './fakeApi'

// Os exemplos publicados no contrato da 0089, os mesmos conferidos pelo backend.
const files = import.meta.glob<unknown>('../../../specs/0089-api-lista-e-detalhe-de-ofertas/examples/v1/*.json', { eager: true, import: 'default' })
function published<T>(name: string): T {
  const found = Object.entries(files).find(([path]) => path.endsWith(`/${name}.json`))
  if (!found) throw new Error(`Exemplo ${name} não encontrado`)
  return structuredClone(found[1]) as T
}

/** 10h30 do cenário de referência: 07h30 em Brasília, o fuso fixo dos testes. */
export const scenarioNow = new Date('2027-01-15T10:30:00Z')
export const offersUrl = '/api/discovery/v1/offers'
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

export const offerCalls = (mock: ReturnType<typeof fakeApi>) => mock.mock.calls.map(([url]) => url).filter((url) => url.startsWith(offersUrl))

/**
 * Espera a página pôr o foco no título, um quadro depois de aparecer. Quem digita ou confere o foco
 * antes disso depende da velocidade da máquina.
 */
export async function titleFocused(name: string) {
  const title = await screen.findByRole('heading', { level: 1, name })
  await waitFor(() => expect(title).toHaveFocus())
}

export function visitOffers(path = '/app/ofertas', clock: () => Date = () => scenarioNow) {
  // Como no Chrome atual, devolve uma promessa: um efeito não pode retorná-la ao React.
  const scrollTo = vi.fn(() => Promise.resolve())
  vi.stubGlobal('scrollTo', scrollTo)
  window.history.replaceState({}, '', path)
  return { user: userEvent.setup(), scrollTo, ...render(<App clock={clock} />) }
}
