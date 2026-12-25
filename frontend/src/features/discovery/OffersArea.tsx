import { useRef } from 'react'
import { matchPath, useLocation } from 'react-router-dom'
import { OfferDetailPage } from './OfferDetailPage'
import { OfferFilters } from './OfferFilters'
import { offersPath, readSearch, writeSearch } from './offerQuery'
import type { OffersMemory, OffersProps } from './offersMemory'
import { OffersPage } from './OffersPage'
import './offers.css'

export function OffersArea({ clock, onUnauthenticated }: Omit<OffersProps, 'memory'>) {
  const location = useLocation()
  const memory = useRef<OffersMemory>({ list: null, categories: new Set(), focusId: null, scroll: 0 })
  const state: unknown = location.state
  const read = (name: string): unknown => typeof state === 'object' && state !== null ? (state as Record<string, unknown>)[name] : undefined
  const id = matchPath(`${offersPath}/:id`, location.pathname)?.params.id
  const props = { memory, clock, onUnauthenticated }
  if (id) {
    const list = read('list')
    return <OfferDetailPage key={id} id={id} from={typeof list === 'string' ? readSearch(list) : null} {...props} />
  }
  const query = readSearch(location.search)
  if (read('view') === 'filters') return <OfferFilters query={query} memory={memory} />
  return <OffersPage query={query} search={writeSearch(query)} {...props} />
}
