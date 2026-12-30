import { readFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

// Specs 0090 e 0091. Exemplos publicados no contrato da 0091; nenhuma rede externa.
const example = (name: string) => JSON.parse(readFileSync(new URL(`../../../specs/0091-favoritos-privados-de-ofertas/examples/v1/${name}.json`, import.meta.url), 'utf-8'))
const list = example('list')
const detail = example('detail')
const favorites = example('favorites')
const [a, , b, d] = list.items
const longTitle = 'Fone azul sem fio com almofadas macias e estojo compacto para viagens e uso diário'
const many = Array.from({ length: 20 }, (_, index) => ({ ...a, id: `10000000-0000-0000-0000-${String(index).padStart(12, '0')}`, title: `Oferta ${index + 1}` }))

type Reply = { status?: number; json: unknown } | 'pending'
async function api(page: Page, answer: (url: URL, method: string) => Reply | undefined = () => undefined, writable = false) {
  await page.route('https://ofertas.invalid/**', (route) => route.abort())
  await page.route('**/api/**', async (route) => {
    const url = new URL(route.request().url())
    const method = route.request().method()
    if (!writable) expect(method).toBe('GET')
    if (url.pathname === '/api/auth/me') return route.fulfill({ json: { id: 'u1', email: 'pessoa@example.com' } })
    if (url.pathname === '/api/auth/signup') return route.fulfill({ json: { enabled: false } })
    const custom = answer(url, method)
    if (custom === 'pending') return
    if (custom) return route.fulfill(custom)
    if (url.pathname.startsWith('/api/discovery/v1/favorites/')) return route.fulfill({ status: 204 })
    if (url.pathname === '/api/discovery/v1/favorites') return route.fulfill({ json: favorites })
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
  ['salvas', '/app/ofertas/salvas', async (page) => { await expect(page.getByRole('heading', { level: 2, name: '3 ofertas salvas' })).toBeVisible() }],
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
  ['salvas-carregando', 'pending', 'Carregando ofertas salvas…', '/app/ofertas/salvas'],
  ['salvas-vazia', { json: { ...favorites, items: [] } }, 'Nenhuma oferta salva', '/app/ofertas/salvas'],
  ['salvas-falha', failure(503, 'source_unavailable'), 'Não foi possível carregar as ofertas salvas', '/app/ofertas/salvas'],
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

test('página principal: ordem do menu, marca e atalho para o conteúdo (0098)', async ({ page }) => {
  await api(page)
  await page.goto('/app')
  await expect(page).toHaveURL(/\/app\/ofertas$/)
  await expect(page.getByRole('heading', { level: 1, name: 'Ofertas' })).toBeFocused()
  const wide = (page.viewportSize()?.width ?? 0) >= 960
  const menu = page.getByRole('navigation', { name: wide ? 'Espaço de compras' : 'Atalhos móveis' })
  await expect(menu.getByRole('link')).toHaveText(['Ofertas', wide ? 'Assistente IA' : 'Assistente', 'Histórico'])
  await expect(page.getByRole('link', { name: 'BestPrice IA — Ofertas' }).filter({ visible: true })).toHaveAttribute('href', '/app/ofertas')
  if (!wide) {
    const toggle = page.locator('#research-menu-toggle')
    await toggle.click()
    await expect(page.getByRole('navigation', { name: 'Espaço de compras' }).getByRole('link').first()).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(toggle).toBeFocused()
  }
  const skip = page.getByRole('link', { name: 'Pular para o conteúdo' })
  await skip.focus()
  await expect(skip).toBeInViewport()
  await skip.press('Enter')
  await expect(page).toHaveURL(/#research-content$/)
  await expect(page.locator('#research-content')).toBeInViewport()
  await fit(page)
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
  // Ordem do handoff: busca → filtros → ordenação → resultados. Salvas entrou no fim da barra (0091).
  const focused = () => page.evaluate(() => document.activeElement?.getAttribute('aria-label') ?? document.activeElement?.textContent)
  const order: (string | null | undefined)[] = []
  for (let step = 0; step < 7; step += 1) { await page.keyboard.press('Tab'); order.push(await focused()) }
  expect(order).toEqual(['Buscar ofertas', 'Filtros', 'Ordenar por preço', 'Limpar busca', 'Salvas', 'Ver oferta: Oferta 1, vendedor loja-1, variante azul', 'Remover dos favoritos: Oferta 1, vendedor loja-1, variante azul'])
  // Dois controles por cartão: do coração da primeira ao link da 15ª.
  for (let step = 0; step < 27; step += 1) await page.keyboard.press('Tab')
  const card = page.getByRole('link', { name: 'Ver oferta: Oferta 15, vendedor loja-1, variante azul' })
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

test('o coração salva sem abrir, e o resto do cartão continua abrindo (0091)', async ({ page }) => {
  const writes: string[] = []
  await api(page, (url, method) => {
    if (method !== 'GET') writes.push(`${method} ${url.pathname}`)
    return url.pathname === `/api/discovery/v1/offers/${b.id}`
      ? { json: { ...b, favorite: writes.length > 0, price_history: [{ observed_at: b.observed_at, price: b.price }] } } : undefined
  }, true)
  await page.goto('/app/ofertas')
  const heart = page.getByRole('button', { name: `Salvar nos favoritos: ${b.title}, vendedor ${b.seller_id}, variante ${b.variant}` })
  await heart.click()
  const saved = page.getByRole('button', { name: `Remover dos favoritos: ${b.title}, vendedor ${b.seller_id}, variante ${b.variant}` })
  await expect(saved).toBeFocused()
  await expect(page).toHaveURL(/\/app\/ofertas$/)
  expect(writes).toEqual([`PUT /api/discovery/v1/favorites/${b.id}`])
  const card = await page.getByRole('listitem').filter({ has: saved }).boundingBox()
  if (!card) throw new Error('cartão sem caixa')
  await page.mouse.click(card.x + 100, card.y + 12)
  await expect(page).toHaveURL(new RegExp(`/app/ofertas/${b.id}$`))
  await expect(page.getByRole('button', { name: 'Remover dos favoritos' })).toBeVisible()
})

test('falha ao salvar e textos longos em Salvas cabem e passam no axe (0091)', async ({ page }, info) => {
  const past = { ...favorites.items[1], offer: { ...favorites.items[1].offer, title: 'Fone'.repeat(50), seller_id: 'loja'.repeat(16) } }
  const current = { ...favorites.items[2], offer: { ...favorites.items[2].offer, title: longTitle, price: '9999999999.99' } }
  await api(page, (url, method) => method !== 'GET' ? failure(503, 'source_unavailable')
    : url.pathname === '/api/discovery/v1/favorites' ? { json: { ...favorites, items: [favorites.items[0], past, current] } } : undefined, true)
  await page.goto('/app/ofertas')
  await page.getByRole('button', { name: /^Salvar nos favoritos/ }).first().click()
  await expect(page.getByRole('alert')).toHaveText('Não foi possível salvar a oferta. Tente novamente.')
  await check(page, info.project.name, (file) => info.outputPath(file), 'lista-falha-ao-salvar')
  await page.goto('/app/ofertas/salvas')
  await expect(page.getByRole('heading', { level: 3, name: longTitle })).toBeVisible()
  await page.getByRole('button', { name: /^Remover dos favoritos/ }).last().click()
  await expect(page.getByRole('alert')).toBeVisible()
  await check(page, info.project.name, (file) => info.outputPath(file), 'salvas-longa')
})

test('Salvas só com teclado: remover, seguir para a próxima e voltar à lista (0091)', async ({ page }) => {
  await api(page, () => undefined, true)
  await page.goto('/app/ofertas')
  await expect(page.getByRole('heading', { level: 2, name: '4 ofertas' })).toBeVisible()
  await page.getByRole('link', { name: 'Salvas' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Ofertas salvas' })).toBeFocused()
  await expect(page.getByRole('heading', { level: 2, name: '3 ofertas salvas' })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: /oferta salva em/ })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 2, name: '2 ofertas salvas' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 3, name: b.title })).toBeFocused()
  await page.goBack()
  await expect(page.getByRole('link', { name: 'Salvas' })).toBeFocused()
})

test('Tab mantido percorre os cartões sem parar no coração (0091)', async ({ page }) => {
  await api(page, (url) => url.pathname === '/api/discovery/v1/offers' ? { json: { ...list, items: many } } : undefined)
  await page.goto('/app/ofertas')
  await page.getByRole('link', { name: 'Ver oferta: Oferta 1, vendedor loja-1, variante azul' }).focus()
  // Sem soltar a tecla, o navegador marca cada novo toque como repetição.
  for (let press = 0; press < 5; press += 1) await page.keyboard.down('Tab')
  await page.keyboard.up('Tab')
  await expect(page.getByRole('button', { name: /favoritos: Oferta 3,/ })).toBeFocused()
})

test('Enter mantido no coração remove uma só, e o foco vai ao título da seguinte (0091)', async ({ page }) => {
  const writes: string[] = []
  const items = Array.from({ length: 8 }, (_, index) => {
    const id = `10000000-0000-0000-0000-${String(index).padStart(12, '0')}`
    return { offer_id: id, saved_at: '2027-01-15T10:30:00Z', status: 'active', offer: { ...favorites.items[2].offer, id, title: `Oferta ${index + 1}` } }
  })
  await api(page, (url, method) => {
    if (method !== 'GET') writes.push(method)
    return url.pathname === '/api/discovery/v1/favorites' ? { json: { ...favorites, items } } : undefined
  }, true)
  await page.goto('/app/ofertas/salvas')
  await page.getByRole('button', { name: /^Remover dos favoritos/ }).first().focus()
  for (let press = 0; press < 20; press += 1) { await page.keyboard.down('Enter'); await page.waitForTimeout(33) }
  await page.keyboard.up('Enter')
  await expect(page.getByRole('heading', { level: 2, name: '7 ofertas salvas' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 3, name: 'Oferta 2' })).toBeFocused()
  expect(writes).toEqual(['DELETE'])
})

test('lista, detalhe e Salvas: voltar duas vezes devolve a posição da lista (0091)', async ({ page }) => {
  const items = Array.from({ length: 15 }, (_, index) => ({ ...a, id: `20000000-0000-0000-0000-${String(index).padStart(12, '0')}`, title: `Oferta ${index + 1}`, favorite: true }))
  await api(page, (url) => {
    if (url.pathname === '/api/discovery/v1/offers') return { json: { ...list, items } }
    const offer = items.find(({ id }) => url.pathname.endsWith(id))
    return offer && { json: { ...detail, ...offer } }
  })
  await page.goto('/app/ofertas')
  const link = page.getByRole('link', { name: `Ver oferta: Oferta 15, vendedor ${a.seller_id}, variante ${a.variant}` })
  await link.scrollIntoViewIfNeeded()
  await link.focus()
  await page.keyboard.press('Enter')
  await page.getByRole('link', { name: 'Ver ofertas salvas' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Ofertas salvas' })).toBeVisible()
  await page.goBack()
  await expect(page.getByRole('heading', { level: 1, name: 'Oferta 15' })).toBeVisible()
  await page.goBack()
  await expect(link).toBeFocused()
  await expect(link).toBeInViewport()
  await page.goForward()
  await page.getByRole('link', { name: 'Ver ofertas salvas' }).click()
  await page.getByRole('link', { name: 'Voltar para ofertas' }).click()
  await expect(page.getByRole('link', { name: 'Salvas', exact: true })).toBeFocused()
  await expect(page.getByRole('link', { name: 'Salvas', exact: true })).toBeInViewport()
})
