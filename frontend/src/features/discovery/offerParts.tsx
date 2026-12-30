import { useState, type ReactNode } from 'react'
import { ImageOff } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge } from '../../components/ui/badge'
import { Button } from '../../components/ui/button'
import { safeHttpsUrl } from '../../lib/url'
import type { Offer } from './api'
import { priceStatus, type OfferFailure } from './offerText'

/** Imagem decorativa: o título está ao lado. Ausente ou com falha, vira um marcador neutro. */
export function OfferImage({ src, labeled = false }: { src: string | null; labeled?: boolean }) {
  const [failed, setFailed] = useState(false)
  const safe = safeHttpsUrl(src)
  if (safe && !failed) return <img className="offer-image" src={safe} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)} />
  return <span className="offer-image offer-image-missing" aria-hidden={labeled ? undefined : true}><ImageOff aria-hidden="true" />{labeled && 'Sem imagem'}</span>
}

export function PriceStatusBadge({ offer }: { offer: Offer }) {
  const status = priceStatus(offer)
  return status && <Badge variant={status.variant}>{status.label}</Badge>
}

/** Cartão de estado no lugar do conteúdo: vazio, sem resultado ou falha. */
export function OfferNotice({ id, icon, title, text, alert = false, children }: {
  id: string; icon: ReactNode; title: string; text: string; alert?: boolean; children?: ReactNode
}) {
  return <section className="offer-notice" aria-labelledby={id}>
    {icon}
    <div role={alert ? 'alert' : undefined}><h2 id={id} tabIndex={-1}>{title}</h2><p>{text}</p></div>
    {children && <div className="offer-notice-actions">{children}</div>}
  </section>
}

export function AssistantLink() {
  return <Button asChild variant="outline"><Link to="/app/assistant">Conversar com o Assistente</Link></Button>
}

export function FailureAction({ action, onRetry, onReset }: { action: OfferFailure['action']; onRetry: () => void; onReset?: () => void }) {
  if (action === 'assistant') return <AssistantLink />
  if (action === 'reset' && onReset) return <Button variant="outline" onClick={onReset}>Limpar busca e filtros</Button>
  return <Button variant="outline" onClick={onRetry}>Tentar novamente</Button>
}
