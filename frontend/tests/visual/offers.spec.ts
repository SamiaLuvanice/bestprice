import { readFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

// Spec 0090. Exemplos publicados no contrato da 0089; nenhuma rede externa.
const example = (name: string) => JSON.parse(readFileSync(new URL(`../../../specs/0089-api-lista-e-detalhe-de-ofertas/examples/v1/${name}.json`, import.meta.url), 'utf-8'))
const list = example('list')
const detail = example('detail')
const [a, , b, d] = list.items
const longTitle = 'Fone azul sem fio com almofadas macias e estojo compacto para viagens e uso diário'
const many = Array.from({ length: 20 }, (_, index) => ({ ...a, id: `10000000-0000-0000-0000-${String(index).padStart(12, '0')}`, title: `Oferta ${index + 1}` }))

type Reply = { status?: number; json: unknown } | 'pending'
async function api(page: Page, answer: (url: URL) => Reply | undefined = () => undefined) {
  await page.route('https://ofertas.invalid/**', (route) => route.abort())
  await page.route('**/api/**', async (route) => {
    const url = new URL(route.request().url())
    expect(route.request().method()).toBe('GET')
    if (url.pathname === '/api/auth/me') return route.fulfill({ json: { id: 'u1', email: 'pessoa@example.com' } })
    if (url.pathname === '/api/auth/signup') return route.fulfill({ json: { enabled: false } })
    const custom = answer(url)
    if (custom === 'pending') return
    if (custom) return route.fulfill(custom)
    if (url.pathname === '/api/discovery/v1/offers') return route.fulfill({ json: list })
    const offer = [...list.items, ...many].find(({ id }) => url.pathname.endsWith(id))
    if (offer) return route.fulfill({ json: offer.id === detail.id ? detail : { ...offer, price_history: offer.assessment.coverage && [{ observed_at: offer.observed_at, price: offer.price }] } })
    return route.fulfill({ status: 404, json: { code: 'not_found', field: null, message: 'Oferta não encontrada.' } })
  })
}

async function fit(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
  const small = await page.locator('main button, main a, main input, main select, .research-topbar button, .research-bottom-nav a').evaluateAll((elements) => elements.filter((element) => {
    const box = element.getBoundingClientRect()
    return box.width > 0 && box.height > 0 && (box.width < 44 || box.height < 44)
  }).map((element) => element.outerHTML.slice(0, 160)))
  expect(small).toEqual([])
}

/** Largura, alvos e axe no viewport do projeto; no de 1280, também 1440 e o equivalente a 200% (640). */
async function check(page: Page, project: string, path: (name: string) => string, name: string) {
  const sizes = project === 'viewport-1280' ? [[640, 520], [1440, 1040], [1280, 640]] : project === 'viewport-390' ? [[390, 844]] : [null]
  for (const size of sizes) {
    if (size) await page.setViewportSize({ width: size[0], height: size[1] })
    await fit(page)
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
    await page.screenshot({ path: path(`${name}-${page.viewportSize()?.width}.png`), fullPage: true })
  }
}

const screens: [name: string, path: string, ready: (page: Page) => Promise<void>][] = [
  ['lista', '/app/ofertas', async (page) => { await expect(page.getByRole('heading', { level: 2, name: '4 ofertas' })).toBeVisible() }],
  ['lista-filtrada', '/app/ofertas?q=fone&category=%C3%81udio&min_price=80.00&max_price=100.00&sort=price_asc', async (page) => {
    await expect(page.getByRole('list', { name: 'Filtros aplicados' })).toBeVisible()
    await expect(page.getByRole('list', { name: 'Ofertas' })).toBeVisible()
  }],
  ['filtros', '/app/ofertas?min_price=200.00&max_price=100.00', async (page) => {
    await page.getByRole('button', { name: 'Filtros' }).click()
    await page.getByRole('button', { name: 'Aplicar filtros' }).click()
    await expect(page.getByRole('alert')).toBeVisible()
  }],
  ...([['queda', a], ['primeira', b], ['cupom', d]] as const).map(([name, offer]): (typeof screens)[number] => [`detalhe-${name}`, `/app/ofertas/${offer.id}`, async (page) => {
    await expect(page.getByRole('link', { name: /Abrir no Mercado Livre/ })).toBeVisible()
    if (name === 'primeira') await expect(page.locator('main img')).toHaveCount(0)
  }]),
]
for (const [name, path, ready] of screens) {
  test(`${name} cabe, tem alvos de toque e passa no axe`, async ({ page }, info) => {
    await api(page)
    await page.goto(path)
    await ready(page)
    await check(page, info.project.name, (file) => info.outputPath(file), name)
  })
}

const failure = (status: number, code: string): Reply => ({ status, json: { code, field: null, message: 'x' } })
const states: [name: string, reply: Reply, text: string, path?: string][] = [
  ['carregando', 'pending', 'Carregando ofertas…'],
  ['vazia', { json: { ...list, items: [], empty_reason: 'empty' } }, 'Ainda não há ofertas'],
  ['sem-resultado', { json: { ...list, items: [], empty_reason: 'no_match' } }, 'Nenhuma oferta encontrada', '/app/ofertas?q=Microfone&sort=price_asc'],
  ['desligada', failure(503, 'disabled'), 'As ofertas não estão disponíveis'],
  ['falha', failure(503, 'source_unavailable'), 'Fonte de ofertas indisponível'],
  ['vencida', failure(410, 'expired'), 'Esta oferta venceu', `/app/ofertas/${b.id}`],
]
for (const [name, reply, text, path = '/app/ofertas'] of states) {
  test(`estado ${name} cabe e passa no axe`, async ({ page }, info) => {
    await api(page, (url) => url.pathname.startsWith('/api/discovery/') ? reply : undefined)
    await page.goto(path)
    await expect(page.getByText(text).last()).toBeVisible()
    await check(page, info.project.name, (file) => info.outputPath(file), name)
  })
}

test('título longo, sem espaços e sem imagem não cria rolagem horizontal', async ({ page }, info) => {
  const items = [{ ...a, title: longTitle }, { ...b, title: 'Fone'.repeat(50), seller_id: 'loja'.repeat(16), category: 'Categoria'.repeat(8), price: '9999999999.99' }]
  await api(page, (url) => url.pathname === '/api/discovery/v1/offers' ? { json: { ...list, items } }
    : url.pathname.endsWith(b.id) ? { json: { ...items[1], price_history: [{ observed_at: b.observed_at, price: b.price }] } } : undefined)
  await page.goto('/app/ofertas')
  await expect(page.getByRole('heading', { level: 3, name: longTitle })).toBeVisible()
  await check(page, info.project.name, (file) => info.outputPath(file), 'lista-longa')
  await page.goto(`/app/ofertas/${b.id}`)
  await expect(page.getByRole('link', { name: /Abrir no Mercado Livre/ })).toBeVisible()
  await check(page, info.project.name, (file) => info.outputPath(file), 'detalhe-longo')
})

test('só com teclado: buscar, abrir, voltar à posição e ao foco', async ({ page }) => {
  await api(page, (url) => url.pathname === '/api/discovery/v1/offers' ? { json: { ...list, items: many } } : undefined)
  await page.goto('/app/ofertas')
  await expect(page.getByRole('heading', { level: 2, name: '20 ofertas' })).toBeVisible()
  await page.getByRole('searchbox').focus()
  await page.keyboard.type('oferta')
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\?q=oferta$/)
  await expect(page.getByRole('heading', { level: 2, name: '20 ofertas' })).toBeVisible()
  // Ordem do handoff: busca → filtros → ordenação → resultados.
  const focused = () => page.evaluate(() => document.activeElement?.getAttribute('aria-label') ?? document.activeElement?.textContent)
  const order: (string | null | undefined)[] = []
  for (let step = 0; step < 5; step += 1) { await page.keyboard.press('Tab'); order.push(await focused()) }
  expect(order).toEqual(['Buscar ofertas', 'Filtros', 'Ordenar por preço', 'Limpar busca', 'Ver oferta: Oferta 1, vendedor loja-1'])
  for (let step = 0; step < 14; step += 1) await page.keyboard.press('Tab')
  const card = page.getByRole('link', { name: 'Ver oferta: Oferta 15, vendedor loja-1' })
  await expect(card).toBeFocused()
  const position = await page.evaluate(() => scrollY)
  expect(position).toBeGreaterThan(500)
  for (const goBack of [() => page.keyboard.press('Shift+Tab').then(() => page.keyboard.press('Enter')), () => page.goBack()]) {
    await page.keyboard.press('Enter')
    const title = page.getByRole('heading', { level: 1, name: 'Oferta 15' })
    await expect(title).toBeFocused()
    await expect(page.getByRole('status')).toHaveText('Oferta carregada.')
    await expect(page.getByRole('link', { name: /Abrir no Mercado Livre/ })).toBeVisible()
    expect(await page.evaluate(() => scrollY)).toBe(0)
    await goBack()
    await expect(card).toBeFocused()
    expect(Math.abs(await page.evaluate(() => scrollY) - position)).toBeLessThanOrEqual(1)
  }
  // Avançar e voltar de novo, sem passar pelo clique que guardou a posição.
  await page.goForward()
  await expect(page.getByRole('heading', { level: 1, name: 'Oferta 15' })).toBeFocused()
  await page.goBack()
  await expect(card).toBeFocused()
  expect(Math.abs(await page.evaluate(() => scrollY) - position)).toBeLessThanOrEqual(1)
})
