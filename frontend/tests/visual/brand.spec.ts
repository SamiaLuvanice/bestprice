import { expect, test, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { writeFile } from 'node:fs/promises'

const user = { id: 'user-1', email: 'pessoa@example.com' }
const failure = { error: { code: 'unavailable', message: 'Serviço temporariamente indisponível.', fields: [] } }

async function session(page: Page, state: 'guest' | 'ready' | 'loading' | 'error') {
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/auth/me' && state === 'loading') return
    // 0072: no erro, o despertar da 0062 não pode "acordar" a API e reabrir a janela (spec 0064).
    if (path === '/api/health' && state === 'error') return route.abort()
    const status = path === '/api/auth/me' ? state === 'guest' ? 401 : state === 'error' ? 503 : 200 : 200
    const body = path === '/api/auth/me' ? status === 200 ? user : failure : path === '/api/dashboard'
      ? { summary: { tracked_count: 0, price_drop_count: 0, active_alert_count: 0, target_reached_count: 0 }, tracked_products: { items: [], next_cursor: null }, opportunities: [], recent_updates: [] }
      : { items: [], next_cursor: null }
    await route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  })
}

// 0072: com 503 a 0061 espera a API acordar por até 60 s; o erro (role="alert") só vem ao fim da
// janela. O relógio simulado atravessa a janela sem espera real.
async function sessionError(page: Page) {
  await expect(page.getByRole('status')).toContainText('Não conseguimos falar com o servidor agora.')
  await page.clock.runFor(59_000)
  await expect(page.getByRole('alert')).toHaveCount(0)
  await page.clock.runFor(1_000)
  await expect(page.getByRole('alert')).toHaveText(failure.error.message)
}

// 0050: a landing nova também tem a marca no rodapé (quadro 238:736) e no menu aberto (239:856);
// a identidade observada é a do cabeçalho ou, com o menu aberto, a do menu que cobre a página.
async function observe(page: Page, selector = '.brand, .masthead:not(:has(.brand))') {
  return page.locator(selector).evaluateAll((elements) => elements
    .filter((element) => element.getBoundingClientRect().width > 0 && element.getBoundingClientRect().height > 0)
    .map((element) => {
      const text = element.querySelector('span') ?? element
      const image = element.querySelector('img')
      const style = getComputedStyle(text)
      const box = element.getBoundingClientRect()
      const imageBox = image?.getBoundingClientRect()
      return { text: text.textContent, font: style.fontFamily, weight: style.fontWeight, tracking: style.letterSpacing, size: style.fontSize,
        x: box.x, y: box.y, width: box.width, height: box.height, image: image && { complete: image.complete, naturalWidth: image.naturalWidth,
          width: imageBox?.width, height: imageBox?.height, x: imageBox?.x, y: imageBox?.y,
          uncovered: imageBox && element.contains(document.elementFromPoint(imageBox.x + imageBox.width / 2, imageBox.y + imageBox.height / 2)) } }
    }))
}

const scenarios = [
  ['landing', '/', 'guest'], ['login', '/login', 'guest'], ['inicio', '/app/monitoring', 'ready'],
  ['produtos', '/produtos', 'ready'], ['detalhe-erro', '/produtos/tracking-1', 'ready'],
  ['alertas', '/alertas', 'ready'], ['nao-encontrada', '/nao-existe', 'guest'],
  ['sessao-carregando', '/produtos', 'loading'], ['sessao-erro', '/produtos', 'error'],
] as const

for (const [name, path, state] of scenarios) {
  test(`marca ${name}: identidade e logo persistem`, async ({ page, context }, testInfo) => {
    const scope = name === 'landing' ? '.lp-header .brand' : undefined
    const errors: string[] = []
    const consoleErrors: string[] = []
    const imageResponses: { url: string; status: number }[] = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    page.on('response', (response) => { if (response.url().includes('logo-bestprice')) imageResponses.push({ url: response.url(), status: response.status() }) })
    await session(page, state)
    if (state === 'error') await page.clock.install()
    await page.goto(path, { waitUntil: 'domcontentloaded' })
    if (state === 'loading') await expect(page.getByRole('status')).toHaveText('Carregando sua conta…')
    else if (state === 'error') await sessionError(page)
    else await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await page.locator('img[src*="logo-bestprice"]').first().waitFor({ state: 'attached' })
    await page.waitForFunction(() => Array.from(document.images).filter((image) => image.src.includes('logo-bestprice')).every((image) => image.complete))
    const observations = [await observe(page, scope)]
    const steps = ['abertura']
    if ((page.viewportSize()?.width ?? 0) <= 390) {
      await page.reload({ waitUntil: 'domcontentloaded' })
      if (state === 'loading') await expect(page.getByRole('status')).toHaveText('Carregando sua conta…')
      else if (state === 'error') await sessionError(page)
      else await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await page.waitForFunction(() => Array.from(document.images).filter((image) => image.src.includes('logo-bestprice')).every((image) => image.complete))
      observations.push(await observe(page, scope))
      steps.push('recarregamento')
      if (state === 'ready') {
        // 0063: a página única não tem navegação interna; chega aos alertas por "Ver alertas".
        if (path.startsWith('/app')) await page.getByRole('link', { name: 'Ver alertas' }).click()
        else await page.getByRole('navigation', { name: 'Principal', exact: true }).getByRole('link', { name: path === '/alertas' ? 'Produtos' : 'Alertas' }).click()
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        observations.push(await observe(page, scope))
        steps.push('navegacao')
        await page.goBack()
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        observations.push(await observe(page, scope))
        steps.push('retorno')
      } else if (name === 'landing') {
        await page.getByRole('button', { name: 'Abrir menu' }).click()
        await expect(page.getByRole('dialog')).toBeVisible()
        // O menu desliza do topo (sheet); a observação espera a entrada terminar.
        await page.getByRole('dialog').evaluate((dialog) => Promise.all(dialog.getAnimations({ subtree: true }).map((animation) => animation.finished)))
        observations.push(await observe(page, '[role="dialog"] .brand'))
        steps.push('menu-aberto')
        // 0050: a ação principal do menu leva ao login (cadastro indisponível nesta simulação).
        await page.getByRole('dialog').getByRole('link', { name: /^Começar a monitorar/ }).click()
        await expect(page.getByRole('heading', { name: 'Entrar na sua conta' })).toBeVisible()
        observations.push(await observe(page))
        steps.push('login')
        await page.goBack()
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        observations.push(await observe(page, scope))
        steps.push('retorno')
      }
      const other = await context.newPage()
      await other.goto('about:blank')
      await other.bringToFront()
      await page.bringToFront()
      await other.close()
      observations.push(await observe(page, scope))
      steps.push('troca-de-aba')
    }
    await page.screenshot({ path: testInfo.outputPath(`${name}.png`), fullPage: true, animations: 'disabled' })
    const evidence = JSON.stringify({ steps, observations, errors, consoleErrors, imageResponses }, null, 2)
    await writeFile(testInfo.outputPath('observations.json'), evidence)
    await testInfo.attach('observations', { body: evidence, contentType: 'application/json' })
    for (const observation of observations) {
      expect(observation).toHaveLength(1)
      const brand = observation[0]
      expect(brand.text).toBe('BestPrice')
      expect(brand.weight).toBe('600')
      expect(brand.font).toBe('"SF Pro Display", "SF Pro Icons", "Helvetica Neue", Helvetica, Arial, sans-serif')
      expect(Number.parseFloat(brand.tracking)).toBeCloseTo(Number.parseFloat(brand.size) * -.011, 3)
      expect(brand.image?.naturalWidth).toBeGreaterThan(0)
      expect(brand.image?.width).toBeGreaterThanOrEqual(34)
      expect(brand.image?.height).toBe(brand.image?.width)
      expect(brand.image?.uncovered).toBe(true)
      expect(brand.x).toBeGreaterThanOrEqual(0)
      expect(brand.x + brand.width).toBeLessThanOrEqual(page.viewportSize()!.width)
    }
    // 0050: na landing a marca do rodapé é outra apresentação; a conferida aqui é a do cabeçalho.
    const brandRoot = name === 'landing' ? page.getByRole('banner') : page
    const brand = brandRoot.getByRole('img', { name: 'BestPrice', exact: true })
      .or(brandRoot.getByRole('link', { name: 'BestPrice — Início', exact: true }))
      .or(brandRoot.getByRole('link', { name: 'BestPrice AI — Início', exact: true }))
      .or(brandRoot.getByRole('link', { name: 'BestPrice AI — Dashboard', exact: true }))
      // Shell interno (ResearchArea, desde fb46498): a marca leva ao assistente.
      .or(brandRoot.getByRole('link', { name: 'BestPrice IA — Assistente', exact: true })).filter({ visible: true })
    await expect(brand).toHaveCount(1)
    await expect(brand).toBeVisible()
    expect(await brand.evaluate((element) => {
      const image = element instanceof HTMLImageElement ? element : element.querySelector('img')!
      const box = image.getBoundingClientRect()
      return element.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2))
    })).toBe(true)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    const collision = await page.locator('header').evaluateAll((headers) => headers.some((header) => {
      const brand = header.querySelector('.brand')?.getBoundingClientRect()
      if (!brand) return false
      return Array.from(header.querySelectorAll('button, nav, .header-actions')).some((control) => {
        const box = control.getBoundingClientRect()
        return box.width > 0 && box.height > 0 && box.left < brand.right && box.right > brand.left && box.top < brand.bottom && box.bottom > brand.top
      })
    }))
    expect(collision).toBe(false)
    const accessibility = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()
    expect(accessibility.violations.map(({ id }) => id)).toEqual([])
    expect(errors).toEqual([])
  })
}
