import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { formatMoney } from '../../lib/format'
import type { Offer } from './api'
import { FavoriteFailure, FavoriteHeart } from './FavoriteButton'
import { OfferImage, PriceStatusBadge } from './offerParts'
import { offersPath } from './offerQuery'
import { offerMoments, offerName, sellerLine } from './offerText'
import type { Favorites } from './useFavorites'

/** Oferta em vigor, na vitrine e em Salvas. `state` diz ao detalhe para onde voltar; `titleId`, que o título recebe foco. */
export function OfferCard({ offer, now, favorites, linkId, titleId, state, onOpen, onToggle }: {
  offer: Offer; now: Date; favorites: Favorites; linkId: string; titleId?: string
  state: { list: string; saved?: true }; onOpen?: () => void; onToggle?: () => void
}) {
  const name = offerName(offer)
  return <li className="offer-card">
    <OfferImage src={offer.image_url} />
    <div className="offer-card-text"><h3 id={titleId} tabIndex={titleId ? -1 : undefined}>{offer.title}</h3><p>{sellerLine(offer.seller_id)}</p>{offerMoments(offer, now).map((text) => <p key={text}>{text}</p>)}</div>
    <div className="offer-card-price"><strong>{formatMoney(offer.price)}</strong><PriceStatusBadge offer={offer} /></div>
    <Link id={linkId} className="offer-card-link" to={`${offersPath}/${offer.id}`} state={state} onClick={onOpen}
      aria-label={`Ver oferta: ${name}`}><ChevronRight aria-hidden="true" /><span>Ver oferta</span></Link>
    <FavoriteHeart id={offer.id} favorite={offer.favorite} {...{ name, favorites, onToggle }} />
    <FavoriteFailure id={offer.id} favorites={favorites} />
  </li>
}
