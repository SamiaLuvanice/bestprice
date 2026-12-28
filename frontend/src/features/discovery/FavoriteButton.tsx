import type { KeyboardEvent } from 'react'
import { Heart } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '../../components/ui/button'
import type { Offer } from './api'
import { savedPath } from './offerQuery'
import { offerName } from './offerText'
import type { Favorites } from './useFavorites'

const failureId = (id: string) => `favorite-failure-${id}`
const buttonProps = (id: string, favorites: Favorites) => ({
  'aria-busy': favorites.isPending(id),
  'aria-describedby': favorites.failure(id) && failureId(id),
  // Enter mantido repete o clique: salvaria e removeria sem parar. As demais teclas, como Tab, seguem.
  onKeyDown: (event: KeyboardEvent) => { if (event.repeat && event.key === 'Enter') event.preventDefault() },
})
const label = (saved: boolean) => saved ? 'Remover dos favoritos' : 'Salvar nos favoritos'

/** Motivo da falha, logo depois do botão que a causou. */
export function FavoriteFailure({ id, favorites }: { id: string; favorites: Favorites }) {
  const text = favorites.failure(id)
  return text && <p id={failureId(id)} role="alert" className="offer-favorite-failure">{text}</p>
}

/** Coração do cartão. Fica acima da área de clique que abre a oferta. */
export function FavoriteHeart({ id, favorite, name, favorites, onToggle }: {
  id: string; favorite: boolean; name: string; favorites: Favorites; onToggle?: () => void
}) {
  const saved = favorites.isSaved({ id, favorite })
  return <Button {...buttonProps(id, favorites)} variant="ghost" size="icon" className="offer-favorite" data-saved={saved} aria-label={`${label(saved)}: ${name}`}
    onClick={() => { onToggle?.(); favorites.toggle({ id, favorite }, name) }}><Heart aria-hidden="true" fill={saved ? 'currentColor' : 'none'} /></Button>
}

/** Bloco Favoritos do detalhe (Figma 357:423 e 357:3397; mobile 357:2129 e 357:3629). */
export function FavoriteBlock({ offer, favorites, list }: { offer: Offer; favorites: Favorites; list: string }) {
  const saved = favorites.isSaved(offer)
  return <div className="offer-favorites">
    <h2>Favoritos</h2>
    <Button {...buttonProps(offer.id, favorites)} variant="outline" onClick={() => favorites.toggle(offer, offerName(offer))}>{label(saved)}</Button>
    <FavoriteFailure id={offer.id} favorites={favorites} />
    {saved ? <Link className="offers-back" to={savedPath} state={{ list }}>Ver ofertas salvas</Link> : <p>Salva a oferta para consultar depois.</p>}
  </div>
}
