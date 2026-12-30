import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, CircleAlert, Heart } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiFailure } from '../../api'
import { Badge } from '../../components/ui/badge'
import { Button } from '../../components/ui/button'
import { discoveryApi, type Favorite } from './api'
import { FavoriteFailure, FavoriteHeart } from './FavoriteButton'
import { OfferCard } from './OfferCard'
import { FailureAction, OfferImage, OfferNotice } from './offerParts'
import { offersPath } from './offerQuery'
import { isSavedCard, savedCardId, savedLinkId, savedTitleId, type OffersProps } from './offersMemory'
import { dayTime, describeFailure, isDemo, offerName, sellerLine } from './offerText'

type SavedList = { items: Favorite[]; nextCursor: string | null; now: Date; /** `lastSave` ao consultar. */ lastSave: number }
const countId = 'saved-count'
const countText = (count: number, more: boolean) => `${more ? 'Mostrando ' : ''}${count} ${count === 1 ? 'oferta salva' : 'ofertas salvas'}`
const savedMarks = (items: Favorite[]) => items.map(({ offer_id }) => ({ id: offer_id, favorite: true }))

function loadFailure(failure: unknown) {
  const title = 'Não foi possível carregar as ofertas salvas'
  // Aqui a API só lê o que está guardado: o texto da vitrine, sobre a fonte, não se aplica.
  if (failure instanceof ApiFailure && failure.code === 'source_unavailable') return { title, text: 'Tente novamente em alguns minutos.' }
  return describeFailure(failure, title)
}

/** Favoritos da conta. Sempre consulta de novo ao abrir, para mostrar a situação atual de cada oferta. */
export function SavedOffersPage({ list: from, memory, favorites, clock, onUnauthenticated }: OffersProps & { list: string }) {
  const [list, setList] = useState<SavedList | null>(null)
  const [failure, setFailure] = useState<unknown>(null)
  const [more, setMore] = useState<'idle' | 'loading' | 'failed'>('idle')
  const [returning] = useState(() => memory.current.focusId)
  const focusNext = useRef<string | null>(null)
  /** O controle acionado vai sumir: com o cartão `after`, ou, se nulo, com o aviso de falha. */
  const lostFocus = useRef<{ after: string | null } | null>(null)
  const shown = useRef<SavedList | null>(null)
  const active = useRef(true)
  const { track, lastSave } = favorites
  const items = list?.items ?? []
  const visible = items.filter(({ offer_id }) => favorites.isSaved({ id: offer_id, favorite: true }))
  const drained = list !== null && list.nextCursor !== null && visible.length === 0
  // Consulta de novo se tudo o que veio foi removido e há mais páginas, ou se um envio feito em outra
  // tela terminou depois da consulta: a oferta recém-salva ainda não está aqui.
  const loading = failure === null && (list === null || drained || list.lastSave !== lastSave)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  useEffect(() => {
    // Na volta do detalhe, o cartão aberto recebe o foco assim que a lista chega.
    focusNext.current = isSavedCard(returning) ? returning : null
    memory.current.focusId = savedLinkId
    window.scrollTo(0, 0)
  }, [memory, returning])

  useEffect(() => {
    if (!loading) return
    let current = true
    const received = track()
    discoveryApi.favorites().then((page) => {
      if (!current) return
      received(savedMarks(page.items))
      setMore('idle')
      setList({ items: page.items, nextCursor: page.next_cursor, now: clock(), lastSave })
    }, (error: unknown) => {
      if (!current) return
      if (error instanceof ApiFailure && error.status === 401) onUnauthenticated(error.message)
      else setFailure(error)
    })
    return () => { current = false }
  }, [loading, list, lastSave, track, clock, onUnauthenticated])

  useEffect(() => {
    shown.current = list
    const id = focusNext.current
    if (!list || !id) return
    focusNext.current = null
    // Na volta, a lista pode demorar: quem já saiu do título fica onde está.
    if (id === returning && document.activeElement !== document.body && document.activeElement?.tagName !== 'H1') return
    // A oferta que venceu com o detalhe aberto não tem mais link, só título.
    const target = document.getElementById(id) ?? document.getElementById(`${id}-title`)
    target?.focus()
  }, [list, returning])

  // Sem lista de dependências: o foco se perde quando o cartão some, em qualquer renderização. Vai a um
  // título, e nunca a um botão de remover, para que um Enter repetido não apague outra oferta.
  useEffect(() => {
    const lost = lostFocus.current
    if (!lost || loading || visible.some(({ offer_id }) => offer_id === lost.after)) return
    lostFocus.current = null
    if (document.activeElement !== document.body) return
    const following = lost.after === null ? [] : items.slice(items.findIndex(({ offer_id }) => offer_id === lost.after) + 1)
    const next = following.find((item) => visible.includes(item))
    const target = (next && document.getElementById(savedTitleId(next.offer_id))) ?? document.getElementById(countId) ?? document.querySelector<HTMLElement>('.offer-notice h2')
    target?.focus()
  })

  function loadMore() {
    if (!list?.nextCursor || more === 'loading') return
    setMore('loading')
    const received = track()
    // Se a lista foi consultada de novo no meio, esta página não a continua mais.
    const replaced = () => !active.current || shown.current !== list
    discoveryApi.favorites({ cursor: list.nextCursor }).then((page) => {
      if (replaced()) return
      received(savedMarks(page.items))
      const known = new Set(list.items.map(({ offer_id }) => offer_id))
      const added = page.items.filter(({ offer_id }) => !known.has(offer_id))
      focusNext.current = added[0] ? savedTitleId(added[0].offer_id) : countId
      setMore('idle')
      setList({ ...list, items: [...list.items, ...added], nextCursor: page.next_cursor })
    }, (error: unknown) => {
      if (replaced()) return
      if (error instanceof ApiFailure && error.status === 401) onUnauthenticated(error.message)
      else setMore('failed')
    })
  }

  function announcement(): string {
    if (failure !== null) return ''
    if (visible.length === 0) return loading ? 'Carregando ofertas salvas…' : 'Nenhuma oferta salva'
    return more === 'loading' ? 'Carregando mais ofertas…' : countText(visible.length, list?.nextCursor != null)
  }

  function content() {
    if (failure !== null) {
      const { title, text } = loadFailure(failure)
      return <OfferNotice id="saved-failure" alert icon={<CircleAlert aria-hidden="true" />} title={title} text={text}>
        <FailureAction action="retry" onRetry={() => { lostFocus.current = { after: null }; setFailure(null) }} />
      </OfferNotice>
    }
    if (list === null || (loading && visible.length === 0)) return <div className="offers-loading" aria-hidden="true"><strong>Carregando ofertas salvas…</strong>{[0, 1, 2].map((row) => <div key={row}><span /><span /></div>)}</div>
    if (visible.length === 0) {
      return <OfferNotice id="saved-empty" icon={<Heart aria-hidden="true" />} title="Nenhuma oferta salva" text="Use o coração na lista de ofertas, ou o botão no detalhe, para guardar uma oferta aqui.">
        <Button asChild variant="outline"><Link to={offersPath + from}>Ver ofertas</Link></Button>
      </OfferNotice>
    }
    const demo = visible.some(({ offer }) => offer && isDemo(offer.source))
    return <section className="offers-results" aria-labelledby={countId}>
      <div><h2 id={countId} tabIndex={-1}>{countText(visible.length, list.nextCursor !== null)}</h2><p>Salvas mais recentemente primeiro{demo && ' · Dados de demonstração'}</p></div>
      <ul aria-label="Ofertas salvas">{visible.map((item) => {
        const common = { favorites, titleId: savedTitleId(item.offer_id), onToggle: () => { lostFocus.current = { after: item.offer_id } } }
        if (item.status !== 'active') return <PastCard key={item.offer_id} item={item} {...common} />
        return <OfferCard key={item.offer_id} offer={item.offer} now={list.now} linkId={savedCardId(item.offer_id)} state={{ list: from, saved: true }} {...common} />
      })}</ul>
      {more === 'failed' && <p role="alert" className="offers-more-error">Não foi possível carregar mais ofertas. As que já apareceram continuam aqui.</p>}
      {list.nextCursor && <Button variant="outline" aria-busy={more === 'loading'} onClick={loadMore}>{more === 'loading' ? 'Carregando…' : 'Mostrar mais ofertas'}</Button>}
    </section>
  }

  return <main id="research-content" className="research-content offers-page">
    <Link className="offers-back" to={offersPath + from}><ArrowLeft aria-hidden="true" />Voltar para ofertas</Link>
    <header className="offers-heading"><h1 tabIndex={-1}>Ofertas salvas</h1><p>Só você vê esta lista. Salvar não acompanha o preço nem envia avisos.</p></header>
    <p role="status" className="sr-only">{announcement()}</p>
    {content()}
  </main>
}

/** Oferta que não vale mais, ou de que só resta a referência: sem preço e sem link. */
function PastCard({ item: { offer_id, saved_at, offer }, titleId, favorites, onToggle }: {
  item: Exclude<Favorite, { status: 'active' }>; titleId: string; favorites: OffersProps['favorites']; onToggle: () => void
}) {
  const saved = `Salva em ${dayTime(saved_at)}`
  return <li className="offer-card offer-card-past">
    <OfferImage src={offer?.image_url ?? null} />
    <div className="offer-card-text"><h3 id={titleId} tabIndex={-1}>{offer?.title ?? 'Oferta indisponível'}</h3>
      {offer ? <><p>{sellerLine(offer.seller_id)}</p><p>Venceu em {dayTime(offer.expires_at)}</p></> : <><p>{saved}</p><p>Os dados desta oferta não podem mais ser mostrados.</p></>}</div>
    <div className="offer-card-price"><Badge variant={offer ? 'stale' : 'secondary'}>{offer ? 'Oferta vencida' : 'Indisponível'}</Badge></div>
    <FavoriteHeart id={offer_id} favorite name={offer ? offerName(offer) : saved.replace('Salva', 'oferta salva')} {...{ favorites, onToggle }} />
    <FavoriteFailure id={offer_id} favorites={favorites} />
  </li>
}
