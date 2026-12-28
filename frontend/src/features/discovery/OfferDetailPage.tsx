import { useEffect, useState, type ReactNode } from 'react'
import { ArrowLeft, ArrowUpRight, CircleAlert, SearchX } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiFailure } from '../../api'
import { Button } from '../../components/ui/button'
import { formatMoney, timeZoneLabel } from '../../lib/format'
import { discoveryApi, type Offer, type OfferDetail } from './api'
import { FavoriteBlock } from './FavoriteButton'
import { FailureAction, OfferImage, OfferNotice, PriceStatusBadge } from './offerParts'
import { offersPath, savedPath, writeSearch, type OfferSearch } from './offerQuery'
import { cardId, savedCardId, type OffersProps } from './offersMemory'
import { conditionLabels, conditionRule, dayTime, describeFailure, isDemo, originLabel, positionReason, shippingLabels, storeLink } from './offerText'

type View = { status: 'loading' | 'expired' | 'missing' } | { status: 'ready'; offer: OfferDetail } | { status: 'failed'; failure: unknown }
const RECENT_PRICES = 10
const MINUTE = 60_000
// Um temporizador pode disparar pouco antes da hora, com a oferta ainda válida.
const TIMER_MARGIN = 50

/** `from` é a lista de origem; `saved`, se a oferta foi aberta em Salvas, para onde a volta leva. */
export function OfferDetailPage({ id, from, saved, memory, favorites, clock, onUnauthenticated }: OffersProps & { id: string; from: OfferSearch | null; saved: boolean }) {
  const [view, setView] = useState<View>({ status: 'loading' })
  // Da lista já se sabe o título; o preço só aparece com a resposta do detalhe.
  const [seen, setSeen] = useState<Offer | null>(() => memory.current.list?.items.find((item) => item.id === id) ?? null)
  const [attempt, setAttempt] = useState(0)
  const { track } = favorites
  const list = from ? writeSearch(from) : ''
  useEffect(() => { memory.current.focusId = saved ? savedCardId(id) : cardId(id); window.scrollTo(0, 0) }, [id, saved, memory])

  useEffect(() => {
    let active = true
    const received = track()
    discoveryApi.offer(id).then((offer) => {
      if (!active) return
      received([offer])
      setSeen(offer)
      setView({ status: 'ready', offer })
    }, (failure: unknown) => {
      if (!active) return
      const status = failure instanceof ApiFailure ? failure.status : 0
      if (failure instanceof ApiFailure && status === 401) { onUnauthenticated(failure.message); return }
      if (status !== 404 && status !== 410) {
        // Falha ao conferir uma oferta ainda válida não a tira da tela; `{ ...old }` agenda outra conferência.
        setView((old) => old.status === 'ready' && Date.parse(old.offer.expires_at) > clock().getTime() ? { ...old } : { status: 'failed', failure })
        return
      }
      const { list } = memory.current
      if (list) memory.current.list = { ...list, items: list.items.filter((item) => item.id !== id) }
      setView({ status: status === 410 ? 'expired' : 'missing' })
    })
    return () => { active = false }
  }, [id, attempt, memory, track, clock, onUnauthenticated])

  // Quem decide o vencimento é a API. O relógio deste aparelho só marca a próxima conferência: no fim da
  // validade, ou em um minuto se ele está adiantado, e nunca depois de cinco, para o caso de atraso. Com
  // a aba escondida nada é consultado; na volta, confere na hora.
  useEffect(() => {
    if (view.status !== 'ready') return
    const left = Date.parse(view.offer.expires_at) - clock().getTime()
    const check = () => { if (document.visibilityState === 'visible') setAttempt((value) => value + 1) }
    const timer = window.setTimeout(check, left > 0 ? Math.min(left + TIMER_MARGIN, 5 * MINUTE) : MINUTE)
    document.addEventListener('visibilitychange', check)
    return () => { window.clearTimeout(timer); document.removeEventListener('visibilitychange', check) }
  }, [view, clock])

  // O link da loja some com a validade; quem estava nele não pode ficar sem foco.
  useEffect(() => {
    if (view.status !== 'loading' && document.activeElement === document.body) document.querySelector<HTMLElement>('#research-content h1')?.focus()
  }, [view.status])

  const failed = view.status === 'failed' ? describeFailure(view.failure, 'Não foi possível carregar a oferta') : null
  return <main id="research-content" className="research-content offers-page">
    {saved ? <Link className="offers-back" to={savedPath} state={{ list }}><ArrowLeft aria-hidden="true" />Voltar para ofertas salvas</Link>
      : <Link className="offers-back" to={offersPath + list}><ArrowLeft aria-hidden="true" />Voltar para ofertas</Link>}
    <header className="offers-heading"><h1 tabIndex={-1}>{seen?.title ?? 'Detalhe da oferta'}</h1>
      {seen && <p>Vendedor {seen.seller_id} · Mercado Livre · {seen.category}{seen.variant !== 'standard' && ` · Variante ${seen.variant}`}</p>}</header>
    {/* A região existe desde o início: leitores de tela só anunciam o que muda dentro dela. */}
    <div role="status" className={view.status === 'ready' || failed ? 'sr-only' : undefined}>
      {view.status === 'loading' && <p>Carregando oferta…</p>}
      {view.status === 'ready' && <p>Oferta carregada.</p>}
      {view.status === 'missing' && <OfferNotice id="offer-missing" icon={<SearchX aria-hidden="true" />} title="Oferta não encontrada" text="Ela pode ter saído da vitrine. Volte para ver as ofertas em vigor." />}
      {view.status === 'expired' && <div className="offer-warning"><strong>Esta oferta venceu</strong><p>{seen && `A validade terminou em ${dayTime(seen.expires_at)}. `}Volte para ver as ofertas em vigor.</p></div>}
    </div>
    {failed && <OfferNotice id="offer-failure" alert icon={<CircleAlert aria-hidden="true" />} title={failed.title} text={failed.text}>
      <FailureAction action={failed.action} onRetry={() => { setView({ status: 'loading' }); setAttempt((value) => value + 1) }} />
    </OfferNotice>}
    {view.status === 'ready' && <OfferContent offer={view.offer} from={saved ? null : from}>
      <FavoriteBlock offer={view.offer} favorites={favorites} list={list} />
    </OfferContent>}
  </main>
}

function Fact({ label, children }: { label: string; children: string }) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>
}

function OfferContent({ offer, from, children }: { offer: OfferDetail; from: OfferSearch | null; children: ReactNode }) {
  const reference = formatMoney(offer.reference_price)
  const previous = formatMoney(offer.previous_price)
  return <div className="offer-detail">
    <div className="offer-detail-facts">
      <section className="offer-price-card" aria-label="Preço">
        <p>Preço informado pela fonte</p>
        <strong className="offer-price">{formatMoney(offer.price)}</strong>
        {offer.condition === 'none' ? <PriceStatusBadge offer={offer} /> : <div className="offer-warning"><strong>{`${formatMoney(offer.price)} ${conditionLabels[offer.condition]}`}</strong><p>{conditionRule(offer.condition)}</p></div>}
        <dl>
          {reference && <Fact label="Referência comercial da fonte">{`${reference}. Não é um preço que observamos.`}</Fact>}
          {previous && <Fact label="Preço anterior observado pelo BestPrice">{previous}</Fact>}
          <Fact label="Frete">{shippingLabels[offer.shipping]}</Fact>
        </dl>
        <StoreLink offer={offer} />
        {children}
      </section>
      <section className="offer-origin" aria-labelledby="offer-origin">
        <h2 id="offer-origin">Procedência e validade</h2>
        <dl>
          <Fact label="Origem">{originLabel(offer.source)}</Fact>
          <Fact label="Observação">{dayTime(offer.observed_at)}</Fact>
          <Fact label="Validade">{`Até ${dayTime(offer.expires_at)}`}</Fact>
          {from && <Fact label="Por que aparece nesta posição?">{positionReason(from, offer.condition)}</Fact>}
        </dl>
        <p>Horários no seu fuso: {timeZoneLabel(offer.observed_at)}.</p>
      </section>
    </div>
    <div className="offer-detail-media">
      <OfferImage src={offer.image_url} labeled />
      <PriceHistory offer={offer} />
    </div>
  </div>
}

function StoreLink({ offer }: { offer: Offer }) {
  const href = storeLink(offer)
  if (!href) return <p className="offer-warning">Não reconhecemos o endereço desta oferta e, por segurança, não vamos abri-lo.</p>
  return <>
    <Button asChild><a href={href} target="_blank" rel="noopener noreferrer" aria-describedby="offer-exit">Abrir no Mercado Livre<ArrowUpRight aria-hidden="true" />{' '}<span className="sr-only">(abre em nova aba)</span></a></Button>
    <p id="offer-exit">Abre em nova aba, fora do BestPrice.{isDemo(offer.source) && ' Esta é uma demonstração: o endereço é fictício e não leva a uma loja.'}</p>
  </>
}

function PriceHistory({ offer }: { offer: OfferDetail }) {
  const [all, setAll] = useState(false)
  const { coverage, explanation } = offer.assessment
  const prices = offer.price_history ?? []
  return <section className="offer-history" aria-labelledby="offer-history">
    <h2 id="offer-history">Histórico de preço</h2>
    {prices.length > 1 && <table>
      <caption className="sr-only">Preços observados pelo BestPrice, do mais antigo ao mais recente</caption>
      <thead className="sr-only"><tr><th scope="col">Observado em</th><th scope="col">Preço</th></tr></thead>
      <tbody>{(all ? prices : prices.slice(-RECENT_PRICES)).map(({ observed_at, price }) => <tr key={observed_at}><td>{dayTime(observed_at)}</td><td>{formatMoney(price)}</td></tr>)}</tbody>
    </table>}
    {!all && prices.length > RECENT_PRICES && <Button variant="outline" onClick={() => setAll(true)}>Ver os {prices.length} preços observados</Button>}
    <p>{explanation}</p>
    {coverage && <p>Comparação feita pelo BestPrice com o que observou de {dayTime(coverage.starts_at)} a {dayTime(coverage.ends_at)}. Um preço praticado entre duas conferências pode não aparecer.</p>}
  </section>
}
