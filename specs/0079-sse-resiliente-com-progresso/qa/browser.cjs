// Executado por flow.py a partir de frontend/, com dependências locais e sessão sintética.
const { createRequire } = require('node:module')
const { pathToFileURL } = require('node:url')
const { resolve } = require('node:path')
const assert = require('node:assert/strict')
const local = createRequire(resolve('package.json'))
const { chromium } = local('@playwright/test')

async function scenario(browser, url, cookie, cases) {
  const page = await browser.newPage()
  page.setDefaultTimeout(12000)
  await page.context().addCookies([{ name: 'bestprice_session', value: cookie, url, httpOnly: true }])
  const responses = []
  page.on('response', response => {
    if (response.url().includes('/api/ai/chat/requests/')) responses.push(response.status())
  })
  for (const [index, mode] of cases.entries()) {
    responses.length = 0
    if (!index) await page.goto(url + '/app/assistant')
    if (mode === 'headers') {
      // Servidor recebeu o envio, mas o navegador perde até os cabeçalhos.
      await page.route('**/api/ai/chat/stream', async route => {
        await route.fetch()
        await route.abort('connectionreset')
      }, { times: 1 })
    }
    const input = page.getByLabel('Sua mensagem')
    await input.fill('Notebook para estudar ' + mode)
    await page.getByRole('button', { name: 'Enviar mensagem' }).click()
    const text = value => page.getByText(value, { exact: true }).first()
    if (mode === 'normal') {
      for (const stage of ['Gerando resposta…', 'Verificando resposta…']) {
        await text(stage).waitFor()
        assert.equal(await page.locator('article.ai-message').count(), 0)
      }
    } else {
      await text('Recuperando resposta…').waitFor()
    }
    const result = 'Recomendo um notebook com SSD. Teste ' + mode
    async function verifyAnswer() {
      const answer = page.locator('article.ai-message').filter({ hasText: result })
      await answer.getByText(result, { exact: true }).waitFor()
      const sources = answer.getByRole('region', { name: 'Fontes da pesquisa na web' })
      if (mode === 'during' || mode === 'saved') {
        await sources.getByText('Não verificado', { exact: true }).waitFor()
        assert.equal(await sources.getByRole('link', { name: /Loja X/ }).getAttribute('href'), 'https://loja.example/notebook')
        await sources.frameLocator('iframe').getByText('Sugestão notebook').waitFor()
      } else {
        assert.equal(await sources.count(), 0)
      }
    }
    await verifyAnswer()
    await page.waitForURL(/assistant\/[0-9a-f-]+$/)
    assert.deepEqual(responses, mode === 'normal' ? [] : mode === 'during' ? [202, 200] : [200])
    await page.reload()
    await verifyAnswer()
    assert.equal(await page.locator('article.ai-message').count(), index + 1)
    console.log(mode, 'GET', responses, 'histórico OK')
  }
  await page.close()
}

async function main() {
  const { createServer } = await import(pathToFileURL(local.resolve('vite')).href)
  const server = await createServer({ configLoader: 'native', server: { host: '127.0.0.1', port: 5179, strictPort: true } })
  await server.listen()
  try {
    const browser = await chromium.launch()
    try {
      const url = 'http://127.0.0.1:5179'
      const [first, second] = JSON.parse(process.env.QA_COOKIES)
      await scenario(browser, url, first, ['normal', 'saved'])
      await scenario(browser, url, second, ['during', 'headers'])
    } finally {
      await browser.close()
    }
  } finally {
    await server.close()
  }
}

main().catch(error => { console.error(error); process.exitCode = 1 })
