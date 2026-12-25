import { useEffect, useRef, useState, type RefObject } from 'react'
import { ChevronRight, CircleAlert, Inbox, Search } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiFailure } from '../../api'
import { Badge } from '../../components/ui/badge'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { formatMoney } from '../../lib/format'
import { discoveryApi, type Offer } from './api'
import { FailureAction, MonitorLink, OfferImage, OfferNotice, PriceStatusBadge } from './offerParts'
import { hasFilters, offersPath, writeSearch, type OfferSearch } from './offerQuery'
import { cardId, filtersButtonId, recallList, type OfferList, type OffersProps } from './offersMemory'
import { describeFailure, isDemo, listSummary, offerMoments, sortLabels } from './offerText'

type PageProps = OffersProps & { query: OfferSearch; search: string }
const countId = 'offers-count'

function countText({ items, nextCursor }: OfferList): string {
  const count = `${items.length} ${items.length === 1 ? 'oferta' : 'ofertas'}`
  return nextCursor ? `Mostrando ${count}` : count
}

function appliedFilters({ category, min_price, max_price, sort }: OfferSearch): string[] {
  const min = formatMoney(min_price ?? null)
  const max = formatMoney(max_price ?? null)
  const range = min && max ? `${min} a ${max}` : min ? `A partir de ${min}` : max && `Até ${max}`
  return [category, range, sort && sortLabels[sort]].filter((label): label is string => Boolean(label))
}

export function OffersPage({ query, search, memory, clock, onUnauthenticated }: PageProps) {
  const navigate = useNavigate()
  const [typed, setTyped] = useState(query.q ?? '')
  const [announcement, setAnnouncement] = useState('')
  const opened = useRef(false)
  useEffect(() => setTyped(query.q ?? ''), [query.q])

  // Depois do detalhe ou dos filtros, devolve a posição e o foco. O quadro é agendado antes do que
  // leva o foco ao título em toda mudança de caminho (ResearchArea), que respeita um foco já movido.
  useEffect(() => {
    const { focusId } = memory.current
    if (focusId === null || (focusId !== filtersButtonId && !memory.current.list)) return
    const frame = requestAnimationFrame(() => {
      memory.current.focusId = null
      window.scrollTo(0, memory.current.scroll)
      // A oferta pode ter vencido e saído da lista.
      const target = document.getElementById(focusId) ?? document.getElementById(countId)
      target?.focus({ preventScroll: true })
    })
    return () => cancelAnimationFrame(frame)
  }, [memory])

  function show(next: OfferSearch) {
    const target = writeSearch(next)
    if (target !== search) navigate({ pathname: offersPath, search: target })
  }
  function rememberScroll() { memory.current.scroll = window.scrollY }
  const applied = appliedFilters(query)
  return <main id="research-content" className="research-content offers-page">
    <header className="offers-heading"><h1 tabIndex={-1}>Ofertas</h1><p>Encontre ofertas do Mercado Livre e confira as condições antes de abrir a loja.</p></header>
    <div className="offers-toolbar">
      <form role="search" aria-label="Ofertas" onSubmit={(event) => { event.preventDefault(); show({ ...query, q: typed.trim() || undefined }) }}>
        <label htmlFor="offers-search">Buscar oferta</label>
        <div className="offers-search">
          <Input id="offers-search" type="search" value={typed} maxLength={200} placeholder="Nome do produto" onChange={(event) => setTyped(event.target.value)} />
          <Button type="submit" variant="ghost" size="icon" aria-label="Buscar ofertas"><Search aria-hidden="true" /></Button>
        </div>
      </form>
      <div role="group" aria-labelledby="offers-preferences" className="offers-preferences">
        <p id="offers-preferences">Preferências de exibição</p>
        <div>
          <Button id={filtersButtonId} variant="outline" onClick={() => {
            rememberScroll()
            navigate({ pathname: offersPath, search }, { state: { view: 'filters' } })
          }}>Filtros</Button>
          <Button variant="secondary" onClick={() => show({ ...query, sort: query.sort ? undefined : 'price_asc' })}>{query.sort ? 'Restaurar ordem' : 'Ordenar por preço'}</Button>
          {query.q && <Button variant="secondary" onClick={() => { show({ ...query, q: undefined }); document.getElementById('offers-search')?.focus() }}>Limpar busca</Button>}
        </div>
      </div>
      {applied.length > 0 && <ul className="offers-applied" aria-label="Filtros aplicados">{applied.map((label) => <li key={label}><Badge variant="secondary">{label}</Badge></li>)}</ul>}
    </div>
    <p role="status" className="sr-only">{announcement}</p>
    <OfferResults key={search} {...{ query, search, memory, clock, onUnauthenticated, show, rememberScroll, opened }} announce={setAnnouncement} />
  </main>
}

/** Uma montagem por consulta: a resposta de um filtro anterior chega a um componente desmontado. */
function OfferResults({ query, search, memory, clock, onUnauthenticated, show, rememberScroll, opened, announce }: PageProps & {
  show: (next: OfferSearch) => void; rememberScroll: () => void; announce: (text: string) => void
  /** A página já mostrou um resultado, qualquer que seja a consulta. */
  opened: RefObject<boolean>
}) {
  const [now] = useState(clock)
  const [list, setList] = useState<OfferList | null>(() => recallList(memory.current, search, now))
  const [failure, setFailure] = useState<unknown>(null)
  const [more, setMore] = useState<'idle' | 'loading' | 'failed'>('idle')
  const active = useRef(true)
  const focusNext = useRef<string | null>(null)
  const loading = list === null && failure === null
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])

  useEffect(() => {
    if (!loading) return
    let current = true
    announce('Carregando ofertas…')
    discoveryApi.offers(query).then((page) => {
      if (!current) return
      const loaded: OfferList = { search, items: page.items, nextCursor: page.next_cursor, emptyReason: page.empty_reason }
      setList(loaded)
      announce(loaded.items.length ? countText(loaded) : 'Nenhuma oferta para mostrar')
    }, (error: unknown) => {
      if (!current) return
      announce('')
      if (error instanceof ApiFailure && error.status === 401) onUnauthenticated(error.message)
      else setFailure(error)
    })
    return () => { current = false }
    // `query` é outra leitura do mesmo `search`, que recria este componente quando muda.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading])

  useEffect(() => {
    memory.current.list = list
    for (const item of list?.items ?? []) memory.current.categories.add(item.category)
    if (focusNext.current) document.getElementById(focusNext.current)?.focus()
    focusNext.current = null
  }, [list, memory])

  // O botão que pediu a consulta some com ela (limpar, tentar de novo): o foco segue para o resultado.
  // Na primeira carga da página não há foco perdido: ele é do título.
  useEffect(() => {
    if (loading) return
    if (opened.current && document.activeElement === document.body) {
      const target = document.getElementById(countId) ?? document.querySelector<HTMLElement>('.offer-notice h2')
      target?.focus({ preventScroll: true })
    }
    opened.current = true
  }, [loading, opened])

  function loadMore() {
    if (!list?.nextCursor || more === 'loading') return
    setMore('loading')
    announce('Carregando mais ofertas…')
    discoveryApi.offers({ ...query, cursor: list.nextCursor }).then((page) => {
      if (!active.current) return
      // Uma oferta que mudou de posição entre as páginas pode voltar (0089).
      const known = new Set(list.items.map(({ id }) => id))
      const added = page.items.filter(({ id }) => !known.has(id))
      const next = { ...list, items: [...list.items, ...added], nextCursor: page.next_cursor }
      if (added[0]) focusNext.current = cardId(added[0].id)
      else if (!page.next_cursor) focusNext.current = countId
      setMore('idle')
      setList(next)
      announce(countText(next))
    }, (error: unknown) => {
      if (!active.current) return
      announce('')
      if (error instanceof ApiFailure && error.status === 401) onUnauthenticated(error.message)
      else if (error instanceof ApiFailure && error.code === 'invalid_cursor') { setMore('idle'); setList(null) }
      else setMore('failed')
    })
  }

  if (failure !== null) {
    const { title, text, action } = describeFailure(failure, 'Não foi possível carregar as ofertas')
    return <OfferNotice id="offers-failure" alert icon={<CircleAlert aria-hidden="true" />} title={title} text={text}>
      <FailureAction action={action} onRetry={() => setFailure(null)} onReset={() => show({})} />
    </OfferNotice>
  }
  if (list === null) {
    return <div className="offers-loading" aria-hidden="true"><strong>Carregando ofertas…</strong>{[0, 1, 2].map((row) => <div key={row}><span /><span /></div>)}</div>
  }
  if (list.items.length === 0) {
    if (list.emptyReason !== 'no_match') {
      return <OfferNotice id="offers-empty" icon={<Inbox aria-hidden="true" />} title="Ainda não há ofertas" text="Quando houver novas observações, elas aparecerão aqui."><MonitorLink /></OfferNotice>
    }
    return <OfferNotice id="offers-no-match" icon={<Search aria-hidden="true" />} title="Nenhuma oferta encontrada" text={query.q
      ? `Não encontramos ofertas para “${query.q}”${hasFilters(query) ? ' com os filtros e a ordem escolhidos' : ''}. Tente outro termo ou limpe a busca.`
      : 'Nenhuma oferta em vigor atende aos filtros e à ordem escolhidos.'}>
      {query.q && <Button variant="outline" onClick={() => show({ ...query, q: undefined })}>Limpar busca</Button>}
      {hasFilters(query) && <Button variant="outline" onClick={() => show({ q: query.q })}>Limpar filtros</Button>}
    </OfferNotice>
  }
  return <section className="offers-results" aria-labelledby={countId}>
    <div><h2 id={countId} tabIndex={-1}>{countText(list)}</h2><p>{listSummary(query)}{isDemo(list.items[0].source) && ' · Dados de demonstração'}</p></div>
    <ul aria-label="Ofertas">{list.items.map((offer) => <OfferCard key={offer.id} {...{ offer, search, now, rememberScroll }} />)}</ul>
    {more === 'failed' && <p role="alert" className="offers-more-error">Não foi possível carregar mais ofertas. As que já apareceram continuam aqui.</p>}
    {list.nextCursor && <Button variant="outline" aria-busy={more === 'loading'} onClick={loadMore}>{more === 'loading' ? 'Carregando…' : 'Mostrar mais ofertas'}</Button>}
  </section>
}

function OfferCard({ offer, search, now, rememberScroll }: { offer: Offer; search: string; now: Date; rememberScroll: () => void }) {
  return <li className="offer-card">
    <OfferImage src={offer.image_url} />
    <div className="offer-card-text"><h3>{offer.title}</h3><p>Vendedor {offer.seller_id} · Mercado Livre</p>{offerMoments(offer, now).map((text) => <p key={text}>{text}</p>)}</div>
    <div className="offer-card-price"><strong>{formatMoney(offer.price)}</strong><PriceStatusBadge offer={offer} /></div>
    <Link id={cardId(offer.id)} className="offer-card-link" to={`${offersPath}/${offer.id}`} state={{ list: search }} onClick={rememberScroll}
      aria-label={`Ver oferta: ${offer.title}, vendedor ${offer.seller_id}`}><ChevronRight aria-hidden="true" /><span>Ver oferta</span></Link>
  </li>
}
