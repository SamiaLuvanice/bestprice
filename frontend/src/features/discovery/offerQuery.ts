import { compareDecimal } from '../../lib/decimal'
import { normalizeTargetPrice } from '../../lib/targetPrice'
import type { OfferQuery, OfferSort } from './api'

/** Busca, filtros e ordem de uma lista. Ficam no endereço da página, com os nomes da API. */
export type OfferSearch = Omit<OfferQuery, 'limit' | 'cursor'>

export const offersPath = '/app/ofertas'
export const savedPath = `${offersPath}/salvas`
export const offerSorts: OfferSort[] = ['recent', 'price_asc', 'price_desc', 'opportunity']
// Mesma forma do dinheiro no contrato 0084: até dez dígitos inteiros, duas casas e maior que zero.
const contractPrice = /^(0\.(0[1-9]|[1-9]\d)|[1-9]\d{0,9}\.\d{2})$/

/** Lê o endereço. O que não serve para a API é ignorado, porque qualquer pessoa pode editá-lo. */
export function readSearch(search: string): OfferSearch {
  const params = new URLSearchParams(search)
  const text = (name: string, max: number) => {
    const value = params.get(name)?.trim()
    return value && value.length <= max ? value : undefined
  }
  const price = (name: string) => {
    const value = params.get(name)
    return value !== null && contractPrice.test(value) ? value : undefined
  }
  const sort = offerSorts.find((item) => item === params.get('sort'))
  return {
    q: text('q', 200), category: text('category', 80), min_price: price('min_price'), max_price: price('max_price'),
    sort: sort === 'recent' ? undefined : sort,
  }
}

/** Texto canônico da consulta: a mesma lista tem sempre o mesmo endereço. */
export function writeSearch(query: OfferSearch): string {
  const params = new URLSearchParams()
  for (const name of ['q', 'category', 'min_price', 'max_price', 'sort'] as const) {
    const value = query[name]
    if (value !== undefined) params.set(name, value)
  }
  return params.size ? `?${params}` : ''
}

export const hasFilters = ({ category, min_price, max_price, sort }: OfferSearch) =>
  [category, min_price, max_price, sort].some((value) => value !== undefined)

/** Com faixa ou ordem por preço, a API deixa de fora os preços com condição. */
export const comparableOnly = ({ min_price, max_price, sort }: OfferSearch) =>
  [min_price, max_price, sort].some((value) => value !== undefined)

/** Preço digitado no formato brasileiro → texto do contrato; nulo se inválido. */
export function parsePrice(typed: string): string | null {
  const price = normalizeTargetPrice(typed)
  return price !== null && contractPrice.test(price) ? price : null
}

export const invertedRange = (min: string | undefined, max: string | undefined) =>
  min !== undefined && max !== undefined && compareDecimal(min, max) === 1
