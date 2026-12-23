import { failureFrom, invalidResponse, send } from '../../api'
import { safeHttpsUrl } from '../../lib/url'

/** Consulta de ofertas (contrato da spec 0089). Dinheiro e percentuais são texto decimal; a interface não calcula. */
export type OfferSort = 'recent' | 'price_asc' | 'price_desc' | 'opportunity'
export type OfferQuery = {
  q?: string
  category?: string
  min_price?: string
  max_price?: string
  sort?: OfferSort
  limit?: number
  /** Devolvido intacto, com a mesma ordem e os mesmos filtros. */
  cursor?: string
}
export type OfferCondition = 'none' | 'coupon' | 'pix' | 'personal'
export type OfferAssessment = {
  /** Códigos da spec 0088. A lista pode crescer: um código desconhecido não invalida a resposta. */
  reasons: string[]
  explanation: string
  previous_low: string | null
  absolute_change: string | null
  percentage_change: string | null
  low_difference: string | null
  changed_at: string | null
  coverage: { starts_at: string; ends_at: string } | null
  source_discount: { reference_price: string; amount: string; percentage: string } | null
}
export type Offer = {
  version: 1
  source: string
  id: string
  catalog_id: string | null
  listing_id: string
  seller_id: string
  variant: string
  title: string
  category: string
  image_url: string | null
  destination: string
  currency: 'BRL'
  price: string
  reference_price: string | null
  shipping: 'excluded' | 'separate'
  condition: OfferCondition
  available: boolean
  observed_at: string
  expires_at: string
  evidence: 'third_party'
  comparable_price: string | null
  previous_price: string | null
  assessment: OfferAssessment
}
export type OfferDetail = Offer & { price_history: { observed_at: string; price: string }[] | null }
export type OfferPage = { version: 1; source: string; items: Offer[]; next_cursor: string | null; empty_reason: 'empty' | 'no_match' | null }

type Guard<T> = (value: unknown) => value is T
const record = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const text = (value: unknown): value is string => typeof value === 'string' && value !== ''
const money = (value: unknown): value is string => typeof value === 'string' && /^\d+\.\d{2}$/.test(value)
const signed = (value: unknown): value is string => typeof value === 'string' && /^-?\d+\.\d{2}$/.test(value)
const instant = (value: unknown): value is string => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$/.test(value) && !Number.isNaN(Date.parse(value))
const https = (value: unknown): value is string => typeof value === 'string' && safeHttpsUrl(value) !== null
const nullable = <T>(guard: Guard<T>): Guard<T | null> => (value): value is T | null => value === null || guard(value)
const conditions: unknown[] = ['none', 'coupon', 'pix', 'personal'] satisfies OfferCondition[]

const coverage = (value: unknown): value is NonNullable<OfferAssessment['coverage']> =>
  record(value) && instant(value.starts_at) && instant(value.ends_at)
const sourceDiscount = (value: unknown): value is NonNullable<OfferAssessment['source_discount']> =>
  record(value) && money(value.reference_price) && money(value.amount) && money(value.percentage)

function assessment(value: unknown): value is OfferAssessment {
  return record(value) && Array.isArray(value.reasons) && value.reasons.every(text) && text(value.explanation) &&
    nullable(money)(value.previous_low) && nullable(signed)(value.absolute_change) && nullable(signed)(value.percentage_change) &&
    nullable(signed)(value.low_difference) && nullable(instant)(value.changed_at) &&
    nullable(coverage)(value.coverage) && nullable(sourceDiscount)(value.source_discount)
}

function offer(value: unknown): value is Offer {
  return record(value) && value.version === 1 && text(value.source) && text(value.id) && nullable(text)(value.catalog_id) &&
    text(value.listing_id) && text(value.seller_id) && text(value.variant) && text(value.title) && text(value.category) &&
    nullable(https)(value.image_url) && https(value.destination) && value.currency === 'BRL' && money(value.price) &&
    nullable(money)(value.reference_price) && (value.shipping === 'excluded' || value.shipping === 'separate') && conditions.includes(value.condition) &&
    typeof value.available === 'boolean' && instant(value.observed_at) && instant(value.expires_at) && value.evidence === 'third_party' &&
    nullable(money)(value.comparable_price) && nullable(money)(value.previous_price) &&
    // Preço com condição nunca pode aparecer como comparável.
    (value.condition === 'none' || (value.comparable_price === null && value.previous_price === null)) && assessment(value.assessment)
}

function offerDetail(value: unknown): value is OfferDetail {
  if (!offer(value) || !('price_history' in value)) return false
  const history: unknown = value.price_history
  // Os preços observados só fazem sentido junto do período que cobrem.
  if (history === null || value.assessment.coverage === null) return history === value.assessment.coverage
  return Array.isArray(history) && history.every((point: unknown) => record(point) && instant(point.observed_at) && money(point.price))
}

function offerPage(value: unknown): value is OfferPage {
  return record(value) && value.version === 1 && text(value.source) && Array.isArray(value.items) && value.items.every(offer) &&
    (value.next_cursor === null || (text(value.next_cursor) && value.items.length > 0)) &&
    (value.empty_reason === null || (value.items.length === 0 && (value.empty_reason === 'empty' || value.empty_reason === 'no_match')))
}

/** A descoberta usa erro plano `{code, field, message}`; vira o envelope que o resto da SPA já entende. */
function envelope(body: unknown): unknown {
  if (!record(body) || !text(body.code) || !text(body.message)) return null
  const { code, message, field } = body
  return { error: { code, message, fields: text(field) ? [{ field, code, message }] : [] } }
}

async function read<T>(path: string, valid: Guard<T>): Promise<T> {
  const response = await send(`/discovery/v1/offers${path}`)
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) throw failureFrom(response.status, envelope(body))
  if (!valid(body)) throw invalidResponse(response.status)
  return body
}

export const discoveryApi = {
  offers: (query: OfferQuery = {}) => {
    const params = new URLSearchParams()
    for (const [name, value] of Object.entries(query)) if (value !== undefined) params.set(name, String(value))
    return read(params.size ? `?${params}` : '', offerPage)
  },
  offer: (id: string) =>
    read(`/${encodeURIComponent(id)}`, (value): value is OfferDetail => offerDetail(value) && value.id === id),
}
