import type { RefObject } from 'react'
import type { Offer } from './api'

export type OfferList = { search: string; items: Offer[]; nextCursor: string | null; emptyReason: 'empty' | 'no_match' | null }
/**
 * O que a volta à lista precisa. Vive enquanto a pessoa está em Ofertas: `OffersArea` continua
 * montada entre lista, filtros e detalhe, e é recriada a cada conta.
 */
export type OffersMemory = {
  list: OfferList | null
  categories: Set<string>
  /** Elemento da lista que recebe o foco na volta; quem o define é a tela aberta a partir dele. */
  focusId: string | null
  scroll: number
}
export type OffersProps = { memory: RefObject<OffersMemory>; clock: () => Date; onUnauthenticated: (text: string) => void }

export const filtersButtonId = 'offers-filters'
export const cardId = (id: string) => `offer-${id}`

/** A lista guardada desta consulta, sem as ofertas que venceram desde então. Sem sobra, consulta de novo. */
export function recallList({ list }: OffersMemory, search: string, now: Date): OfferList | null {
  if (list?.search !== search) return null
  const items = list.items.filter(({ expires_at }) => Date.parse(expires_at) > now.getTime())
  return items.length > 0 ? { ...list, items } : null
}
