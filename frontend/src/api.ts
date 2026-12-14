import { isDecimal } from './lib/decimal'

export type User = { id: string; email: string }
export type Product = {
  id: string
  external_id: string
  title: string
  image_url: string | null
  canonical_url: string
  currency: string
  price_context: string
  current_price: string | null
  previous_price: string | null
  min_price: string | null
  max_price: string | null
  absolute_change: string | null
  percentage_change: string | null
  availability: string
  last_confirmed_availability: string | null
  last_confirmed_availability_at: string | null
  lookup_status: string
  last_attempt_status: string
  last_attempt_at: string | null
  last_success_at: string | null
  last_price_observed_at: string | null
  price_changed_at: string | null
  stale: boolean
}
export type Alert = { id: string; target_price: string; enabled: boolean; condition: string }
export type TrackedProduct = { id: string; active: boolean; active_since: string; product: Product; alert: Alert | null }
export type Dashboard = {
  summary: { tracked_count: number; price_drop_count: number; active_alert_count: number; target_reached_count: number }
  opportunities: TrackedProduct[]
  tracked_products: { items: TrackedProduct[]; next_cursor: string | null }
  recent_updates: RecentUpdate[]
}
export type RecentUpdate = {
  id: string
  tracked_product_id: string
  type: 'price_changed' | 'availability_changed'
  previous_value: string
  current_value: string
  currency: string | null
  observed_at: string
}
export type HistoryEntry = { id: string; price: string; currency: string; captured_at: string }
export type Notification = { id: string; tracked_product_id: string; product_title: string; observed_price: string; target_price: string; created_at: string; read_at: string | null }

/** Erro por campo do envelope da API (`error.fields`), com `code` estável. */
export type FieldError = { field: string; code: string; message: string }
export type SignupStatus = { enabled: boolean }

export class ApiFailure extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly trackedProductId: string | null = null,
    readonly retryAfterSeconds: number | null = null,
    readonly fields: FieldError[] = [],
  ) { super(message) }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function string(value: unknown): value is string { return typeof value === 'string' }
function nullableString(value: unknown): value is string | null { return value === null || string(value) }
// Dinheiro e percentuais chegam como strings decimais em notação simples (NUMERIC serializado pelo backend).
function decimal(value: unknown): value is string { return string(value) && isDecimal(value) }
function nullableDecimal(value: unknown): value is string | null { return value === null || decimal(value) }

function user(value: unknown): value is User {
  return record(value) && string(value.id) && string(value.email)
}

function fieldError(value: unknown): value is FieldError {
  return record(value) && string(value.field) && string(value.code) && string(value.message)
}

function signupStatus(value: unknown): value is SignupStatus {
  return record(value) && typeof value.enabled === 'boolean'
}

function product(value: unknown): value is Product {
  return record(value) && string(value.id) && string(value.external_id) && string(value.title) &&
    nullableString(value.image_url) && string(value.canonical_url) && string(value.currency) && string(value.price_context) &&
    nullableDecimal(value.current_price) && nullableDecimal(value.previous_price) &&
    nullableDecimal(value.min_price) && nullableDecimal(value.max_price) && nullableDecimal(value.absolute_change) &&
    nullableDecimal(value.percentage_change) && string(value.availability) &&
    nullableString(value.last_confirmed_availability) && nullableString(value.last_confirmed_availability_at) &&
    string(value.lookup_status) && string(value.last_attempt_status) &&
    nullableString(value.last_attempt_at) && nullableString(value.last_success_at) &&
    nullableString(value.last_price_observed_at) && nullableString(value.price_changed_at) && typeof value.stale === 'boolean'
}

function alert(value: unknown): value is Alert {
  return record(value) && string(value.id) && decimal(value.target_price) && typeof value.enabled === 'boolean' && string(value.condition)
}

function notification(value: unknown): value is Notification {
  return record(value) && string(value.id) && string(value.tracked_product_id) && string(value.product_title) &&
    decimal(value.observed_price) && decimal(value.target_price) && string(value.created_at) && nullableString(value.read_at)
}

function notificationPage(value: unknown): value is { items: Notification[]; next_cursor: string | null } {
  return record(value) && Array.isArray(value.items) && value.items.every(notification) && nullableString(value.next_cursor)
}

function tracked(value: unknown): value is TrackedProduct {
  return record(value) && string(value.id) && typeof value.active === 'boolean' && string(value.active_since) &&
    product(value.product) && (value.alert === null || alert(value.alert))
}

function trackedPage(value: unknown): value is { items: TrackedProduct[]; next_cursor: string | null } {
  return record(value) && Array.isArray(value.items) && value.items.every(tracked) && nullableString(value.next_cursor)
}

function recentUpdate(value: unknown): value is RecentUpdate {
  return record(value) && string(value.id) && string(value.tracked_product_id) &&
    (value.type === 'price_changed' || value.type === 'availability_changed') &&
    string(value.previous_value) && string(value.current_value) && nullableString(value.currency) && string(value.observed_at)
}

function dashboard(value: unknown): value is Dashboard {
  if (!record(value) || !record(value.summary) || !record(value.tracked_products)) return false
  const summary = value.summary
  const list = value.tracked_products
  return ['tracked_count', 'price_drop_count', 'active_alert_count', 'target_reached_count'].every((key) => typeof summary[key] === 'number') &&
    Array.isArray(value.opportunities) && value.opportunities.every(tracked) &&
    Array.isArray(list.items) && list.items.every(tracked) && nullableString(list.next_cursor) &&
    Array.isArray(value.recent_updates) && value.recent_updates.every(recentUpdate)
}

const genericFailureMessage = 'Não foi possível concluir a operação. Tente novamente.'
const invalidResponseMessage = 'A API respondeu com dados inválidos.'

export function failureFrom(status: number, body: unknown): ApiFailure {
  const error = record(body) && record(body.error) ? body.error : null
  const retryAfter = error?.retry_after_seconds
  // Lista malformada não é parcialmente aproveitada: sem campos confiáveis, a interface usa o alerta geral.
  const fields = error && Array.isArray(error.fields) && error.fields.every(fieldError) ? error.fields : []
  return new ApiFailure(
    status,
    error && string(error.code) && string(error.message) ? error.code : 'api_error',
    error && string(error.code) && string(error.message) ? error.message : genericFailureMessage,
    error && string(error.tracked_product_id) ? error.tracked_product_id : null,
    typeof retryAfter === 'number' && Number.isInteger(retryAfter) && retryAfter >= 0 ? retryAfter : null,
    fields,
  )
}

/** Falha de conexão (status 0): o cliente mantém o envio para repetir com o mesmo `request_id`. */
export function networkFailure(): ApiFailure {
  return new ApiFailure(0, 'network_error', 'Não foi possível conectar ao BestPrice. Tente novamente.')
}

/**
 * 0068: dado inválido depois de o stream abrir (200). O servidor pode ter concluído e salvo, então
 * a falha usa status 0, como a de conexão, para o reenvio manter o `request_id` (idempotência).
 */
export function brokenStream(): ApiFailure {
  return new ApiFailure(0, 'invalid_response', invalidResponseMessage)
}

/** Resposta 2xx fora do contrato: nunca exibida como sucesso. */
export function invalidResponse(status: number): ApiFailure {
  return new ApiFailure(status, 'invalid_response', invalidResponseMessage)
}

export async function send(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(`/api${path}`, { credentials: 'same-origin', ...init })
  } catch {
    throw networkFailure()
  }
}

async function readJson(response: Response): Promise<unknown> {
  try { return await response.json() } catch { return null }
}

async function requestWithStatus<T>(path: string, valid: (value: unknown) => value is T, init?: RequestInit): Promise<{ status: number; body: T }> {
  const response = await send(path, init)
  const body = await readJson(response)
  if (!response.ok) throw failureFrom(response.status, body)
  if (!valid(body)) throw new ApiFailure(response.status, 'invalid_response', invalidResponseMessage)
  return { status: response.status, body }
}

export async function request<T>(path: string, valid: (value: unknown) => value is T, init?: RequestInit): Promise<T> {
  return (await requestWithStatus(path, valid, init)).body
}

export type TrackOutcome = 'created' | 'resumed'

// 201 = novo monitoramento; 200 = vínculo interrompido retomado. Outro 2xx não é sucesso conhecido do contrato.
async function track(url: string): Promise<{ tracked: TrackedProduct; outcome: TrackOutcome }> {
  const { status, body } = await requestWithStatus('/tracked-products', tracked, json('POST', { url }))
  if (status === 201) return { tracked: body, outcome: 'created' }
  if (status === 200) return { tracked: body, outcome: 'resumed' }
  throw new ApiFailure(status, 'invalid_response', invalidResponseMessage)
}

// 0048: só 201 cria a conta e a sessão; outro 2xx não é sucesso conhecido do contrato.
async function signup(email: string, password: string): Promise<User> {
  const { status, body } = await requestWithStatus('/auth/signup', user, json('POST', { email, password }))
  if (status !== 201) throw new ApiFailure(status, 'invalid_response', invalidResponseMessage)
  return body
}

/**
 * 0068: abre uma resposta `text/event-stream`. Status diferente de 200 segue o mesmo caminho de
 * erro das rotas JSON; 200 sem o tipo SSE é resposta inválida. Quem chama lê o corpo.
 */
export async function requestStream(path: string, init: RequestInit): Promise<ReadableStream<Uint8Array>> {
  const response = await send(path, init)
  if (!response.ok) throw failureFrom(response.status, await readJson(response))
  const type = response.headers.get('content-type') ?? ''
  // Um 2xx ilegível pode corresponder a uma tentativa já salva. Preservar a chave no reenvio.
  if (response.status !== 200 || !/^text\/event-stream\s*(;|$)/i.test(type) || !response.body) throw brokenStream()
  return response.body
}

/**
 * Evento `error` de um stream: mesmo envelope dos erros JSON, com o `status` HTTP equivalente.
 * Envelope fora do contrato é falha de leitura depois do 200 (status 0, ver `brokenStream`).
 */
export function streamFailure(data: unknown): ApiFailure {
  const status = record(data) && record(data.error) ? data.error.status : undefined
  if (typeof status !== 'number' || !Number.isInteger(status) || status < 400 || status > 599) return brokenStream()
  return failureFrom(status, data)
}

export async function requestVoid(path: string, init: RequestInit): Promise<void> {
  const response = await send(path, init)
  if (response.status === 204) return
  throw failureFrom(response.status, await readJson(response))
}

export function json(method: string, body: object): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

export const api = {
  me: () => request('/auth/me', user),
  login: (email: string, password: string) => request('/auth/login', user, json('POST', { email, password })),
  logout: () => requestVoid('/auth/logout', { method: 'POST' }),
  signupStatus: () => request('/auth/signup', signupStatus),
  signup,
  dashboard: () => request('/dashboard', dashboard),
  tracked: (cursor?: string) => request(`/tracked-products${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`, trackedPage),
  track,
  detail: (id: string) => request(`/tracked-products/${encodeURIComponent(id)}`, tracked),
  refresh: (id: string) => request(`/tracked-products/${encodeURIComponent(id)}/refresh`, tracked, { method: 'POST' }),
  stop: (id: string) => requestVoid(`/tracked-products/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  history: (id: string, cursor?: string) => request(`/tracked-products/${encodeURIComponent(id)}/history${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`,
    (value): value is { items: HistoryEntry[]; next_cursor: string | null } => record(value) && Array.isArray(value.items) &&
      value.items.every((entry: unknown) => record(entry) && string(entry.id) && string(entry.price) && string(entry.currency) && string(entry.captured_at)) && nullableString(value.next_cursor)),
  createAlert: (id: string, target_price: string) => request(`/tracked-products/${encodeURIComponent(id)}/alert`, alert, json('POST', { target_price })),
  updateAlert: (id: string, update: { target_price?: string; enabled?: boolean }) => request(`/tracked-products/${encodeURIComponent(id)}/alert`, alert, json('PATCH', update)),
  deleteAlert: (id: string) => requestVoid(`/tracked-products/${encodeURIComponent(id)}/alert`, { method: 'DELETE' }),
  readNotification: (id: string) => request(`/notifications/${encodeURIComponent(id)}`, notification, json('PATCH', { read: true })),
  notifications: (cursor?: string) => request(`/notifications${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`, notificationPage),
  // Não há contagem no contrato (lacuna 2 da 0012): o contador do sino é derivado desta página única.
  unreadNotifications: () => request('/notifications?unread_only=true&limit=100', notificationPage),
}
