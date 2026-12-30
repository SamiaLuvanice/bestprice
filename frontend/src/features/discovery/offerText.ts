import { ApiFailure } from '../../api'
import { formatDayTime, formatMoney, formatPercentageSize } from '../../lib/format'
import { safeHttpsUrl } from '../../lib/url'
import type { Offer, OfferAssessment, OfferCondition, OfferSort } from './api'
import { comparableOnly, type OfferSearch } from './offerQuery'

export const sortLabels: Record<OfferSort, string> = {
  recent: 'Mais recentes', price_asc: 'Menor preço comparável', price_desc: 'Maior preço comparável', opportunity: 'Maiores quedas observadas',
}
export const conditionLabels: Record<Exclude<OfferCondition, 'none'>, string> = {
  coupon: 'com cupom', pix: 'com Pix', personal: 'com benefício pessoal',
}
const conditionRules: Record<Exclude<OfferCondition, 'none'>, string> = {
  coupon: 'O preço exige cupom.', pix: 'O preço vale só para pagamento por Pix.', personal: 'O preço depende de um benefício da sua conta na loja.',
}
export const conditionRule = (condition: Exclude<OfferCondition, 'none'>) => `${conditionRules[condition]} Confira as regras e o valor final na loja.`
export const shippingLabels: Record<Offer['shipping'], string> = {
  excluded: 'Fora do preço exibido.', separate: 'Cobrado à parte. Consulte na loja.',
}

export const isDemo = (source: string) => source === 'synthetic'
export const originLabel = (source: string) => `Mercado Livre · Fonte de terceiros${isDemo(source) ? ' (simulada)' : ''}`

export const listSummary = (query: OfferSearch) =>
  `${sortLabels[query.sort ?? 'recent']} primeiro${comparableOnly(query) ? ' · Só valores sem condição' : ''}`

/** Por que a oferta aparece onde aparece. A ordem é a da API; o texto não promete vantagem em empates. */
export function positionReason(query: OfferSearch, condition: OfferCondition): string {
  if (query.sort === 'opportunity') return 'Primeiro os novos menores preços observados e, depois, as maiores quedas calculadas pelo BestPrice.'
  if (query.sort) return `${sortLabels[query.sort]} primeiro. Entre preços iguais, a ordem é fixa e não indica vantagem.`
  const reason = 'A posição segue a hora da observação: as mais recentes vêm primeiro.'
  return condition === 'none' ? reason : `${reason} A condição deixa esta oferta fora da ordem por preço.`
}

export type PriceStatus = { variant: 'down' | 'up' | 'secondary'; label: string }

/** Variação sem sinal. Percentual que arredonda para 0% ou 100% enganaria: mostra o valor em reais. */
function changeSize({ percentage_change, absolute_change }: OfferAssessment): string | null {
  const percentage = formatPercentageSize(percentage_change)
  return percentage === '0%' || percentage === '100%' ? formatMoney(absolute_change?.replace('-', '') ?? null) : percentage
}

/** Situação do preço em uma etiqueta. Motivo que a tela não conhece fica só com a explicação da API. */
export function priceStatus({ condition, assessment }: Offer): PriceStatus | null {
  const { reasons, coverage } = assessment
  if (condition !== 'none') return { variant: 'secondary', label: conditionLabels[condition].replace('com', 'Com') }
  const size = changeSize(assessment)
  if (reasons.includes('price_drop') && size) return { variant: 'down', label: `Queda de ${size}` }
  if (reasons.includes('price_increase') && size) return { variant: 'up', label: `Alta de ${size}` }
  if (reasons.includes('no_previous_price')) {
    // O mesmo preço conferido de novo já não é a primeira observação.
    return { variant: 'secondary', label: coverage && coverage.starts_at === coverage.ends_at ? 'Primeira observação' : 'Sem preço anterior' }
  }
  if (reasons.includes('incomplete_history')) return { variant: 'secondary', label: 'Histórico insuficiente' }
  if (reasons.includes('history_not_allowed')) return { variant: 'secondary', label: 'Sem histórico desta fonte' }
  if (reasons.includes('ambiguous_context')) return { variant: 'secondary', label: 'Preço sem comparação' }
  return null
}

/** "15/01/2027 às 07h30" */
export function dayTime(iso: string): string {
  const at = formatDayTime(iso)
  return at ? `${at.day} às ${at.time}` : ''
}

/** Observação e validade no cartão da lista. A data só aparece quando não é a de hoje. */
export function offerMoments({ observed_at, expires_at }: Offer, now: Date): [observed: string, validity: string] {
  const isToday = (iso: string) => formatDayTime(iso)?.day === formatDayTime(now.toISOString())?.day
  const observed = isToday(observed_at) ? `às ${formatDayTime(observed_at)?.time}` : `em ${dayTime(observed_at)}`
  const until = isToday(expires_at) ? formatDayTime(expires_at)?.time : dayTime(expires_at)
  return [`Observada ${observed}`, `Válida até ${until}`]
}

/**
 * Endereço da loja, só quando é reconhecido para a fonte. O cliente já exige https; aqui entra o
 * domínio. A #469 define os endereços da fonte real.
 */
export function storeLink({ source, destination }: Offer): string | null {
  const safe = safeHttpsUrl(destination)
  if (!safe) return null
  const { hostname, username, password, port } = new URL(safe)
  const known = isDemo(source) ? hostname === 'ofertas.invalid' : /(^|\.)mercadolivre\.com\.br$/.test(hostname)
  return known && !username && !password && !port ? safe : null
}

export const sellerLine = (seller: string) => `Vendedor ${seller} · Mercado Livre`
/** Como a oferta é chamada em botões, links e anúncios. Títulos se repetem entre vendedores e variantes. */
export const offerName = ({ title, seller_id, variant }: Pick<Offer, 'title' | 'seller_id' | 'variant'>) =>
  `${title}, vendedor ${seller_id}${variant === 'standard' ? '' : `, variante ${variant}`}`

/** Por que salvar ou remover não deu certo. A marcação anterior continua valendo. */
export function favoriteFailure(failure: unknown, saving: boolean): string {
  const { code, status } = failure instanceof ApiFailure ? failure : new ApiFailure(0, 'unknown', '')
  if (saving && status === 410) return 'Esta oferta venceu e não pode mais ser salva.'
  if (saving && status === 404) return 'Esta oferta saiu da vitrine e não pode mais ser salva.'
  if (code === 'disabled') return 'As ofertas foram desativadas e não podem ser salvas agora.'
  return `Não foi possível ${saving ? 'salvar' : 'remover'} a oferta. ${code === 'network_error' ? 'Confira sua internet e tente novamente.' : 'Tente novamente.'}`
}

export type OfferFailure = { title: string; text: string; action: 'retry' | 'assistant' | 'reset' }

export function describeFailure(failure: unknown, fallback: string): OfferFailure {
  const { code, status, message } = failure instanceof ApiFailure ? failure : new ApiFailure(0, 'unknown', 'Tente novamente em instantes.')
  if (code === 'disabled') {
    return { title: 'As ofertas não estão disponíveis', text: 'A descoberta de ofertas está desativada no momento. Enquanto isso, o Assistente pode ajudar a organizar sua compra.', action: 'assistant' }
  }
  if (code === 'source_unavailable') {
    return { title: 'Fonte de ofertas indisponível', text: 'Não conseguimos consultar as ofertas agora. Tente novamente em alguns minutos.', action: 'retry' }
  }
  if (code === 'network_error') return { title: 'Sem conexão com o BestPrice', text: 'Confira sua internet e tente novamente.', action: 'retry' }
  if (code === 'invalid_response') {
    return { title: 'Resposta inesperada', text: 'Recebemos dados que não reconhecemos e preferimos não mostrá-los.', action: 'retry' }
  }
  if (status === 422) return { title: 'Filtros não aceitos', text: message, action: 'reset' }
  return { title: fallback, text: message, action: 'retry' }
}
