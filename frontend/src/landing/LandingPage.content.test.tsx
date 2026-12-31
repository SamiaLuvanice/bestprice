import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { LandingPage } from './LandingPage'
import { stubLandingEnvironment } from './landingTestEnv'

// 0050/AC01: o texto renderizado de cada seção contém os textos do quadro do Figma (snapshot
// conferido por hash em designsystem/landing/; quadros aprovados na spec 0099).
type Section = { section: string; nodeId: string; texts: string[] }
type Snapshot = {
  faqAnswers: Record<string, string>
  desktop: { sections: Section[] }
  mobile: { sections: Section[] }
  mobileMenu: { texts: string[] }
}
const snapshot = JSON.parse(readFileSync(join(process.cwd(), '../designsystem/landing/figma-landing-texts-2026-12.json'), 'utf-8')) as Snapshot

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const normalize = (text: string) => text.replace(/\s+/g, ' ').trim()

function occurrences(haystack: string, needle: string) {
  return haystack.split(needle).length - 1
}

/** Texto visível de um quadro: tira as versões da outra largura e inclui os placeholders. */
function renderedText(attribute: 'data-figma-desktop' | 'data-figma-mobile', nodeId: string, hide: string) {
  return Array.from(document.querySelectorAll(`[${attribute}="${nodeId}"]`)).map((root) => {
    const copy = root.cloneNode(true) as Element
    copy.querySelectorAll(hide).forEach((element) => element.remove())
    const placeholders = Array.from(copy.querySelectorAll('[placeholder]'), (element) => element.getAttribute('placeholder'))
    return normalize(`${copy.textContent ?? ''} ${placeholders.join(' ')}`)
  }).join(' ')
}

function missingTexts(sections: Section[], attribute: 'data-figma-desktop' | 'data-figma-mobile', hide: string) {
  const missing: string[] = []
  for (const section of sections) {
    const text = renderedText(attribute, section.nodeId, hide)
    const expected = new Map<string, number>()
    for (const raw of section.texts) {
      const value = normalize(raw)
      expected.set(value, (expected.get(value) ?? 0) + 1)
    }
    for (const [value, count] of expected) {
      if (occurrences(text, value) < count) missing.push(`${section.section}: "${value}" (${count}×)`)
    }
  }
  return missing
}

function renderLanding() {
  render(<MemoryRouter><LandingPage /></MemoryRouter>)
}

it.each([
  ['desktop (412:754)', false, 'data-figma-desktop', '.lp-mobile'],
  ['mobile (412:1705)', true, 'data-figma-mobile', '.lp-desktop'],
] as const)('a landing %s segue a ordem do quadro e os textos aprovados', (_frame, mobile, attribute, hide) => {
  stubLandingEnvironment({ mobile })
  renderLanding()
  const sections = mobile ? snapshot.mobile.sections : snapshot.desktop.sections
  const order = [...new Set(Array.from(document.querySelectorAll(`[${attribute}]`), (element) => element.getAttribute(attribute)))]
  expect(order).toEqual(sections.map((section) => section.nodeId))
  expect(missingTexts(sections, attribute, hide)).toEqual([])
})

it('as respostas da FAQ são as do snapshot', async () => {
  stubLandingEnvironment()
  renderLanding()
  const user = userEvent.setup()
  for (const [question, answer] of Object.entries(snapshot.faqAnswers)) {
    const trigger = screen.getByRole('button', { name: question })
    if (trigger.getAttribute('aria-expanded') !== 'true') await user.click(trigger)
    expect(screen.getByText(answer)).toBeVisible()
  }
})

it('o menu aberto do mobile mostra os itens do quadro 412:2208', async () => {
  stubLandingEnvironment({ mobile: true })
  renderLanding()
  await userEvent.setup().click(screen.getByRole('button', { name: 'Abrir menu' }))
  const menu = await screen.findByRole('dialog')
  const text = normalize(menu.textContent ?? '')
  expect(snapshot.mobileMenu.texts.filter((value) => !text.includes(value))).toEqual([])
})

it('o título da aba é o da spec 0099 e a marca é "BestPrice", sem "AI"', () => {
  document.title = 'BestPrice'
  stubLandingEnvironment()
  renderLanding()
  expect(document.title).toBe('Ofertas do Mercado Livre com preço em contexto · BestPrice')
  expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Veja a oferta. Entenda o preço.')
  expect(screen.getByRole('link', { name: 'BestPrice — Início' })).toBeInTheDocument()
  expect(document.body.textContent).not.toMatch(/BestPrice AI\b/)
})

const unsupportedPriceClaim = /menor preço (do|garantido|da internet)|melhor preço|consultas? (contínua|automática|periódica)|24 horas|todas as ofertas d[oa]|sempre atualizad/i

it.each(['O menor preço do mercado', 'Menor preço garantido', 'Consultas automáticas e periódicas', 'Veja todas as ofertas do Mercado Livre'])('a verificação de afirmações recusa "%s"', (claim) => {
  expect(claim).toMatch(unsupportedPriceClaim)
})

// 0099/AC03 e AC05: nenhuma promessa do produto anterior nem afirmação que a fonte não sustenta,
// incluindo textos só para leitores de tela (rótulos e alternativas).
it.each([false, true])('a landing não oferece monitoramento nem afirma fonte ou cobertura (menu móvel aberto: %s)', async (mobile) => {
  stubLandingEnvironment({ mobile })
  renderLanding()
  const user = userEvent.setup()
  const texts: string[] = []
  for (const trigger of screen.getAllByRole('button', { name: /\?$/ })) {
    if (trigger.getAttribute('aria-expanded') !== 'true') await user.click(trigger)
    texts.push(document.querySelector('#perguntas')?.textContent ?? '')
  }
  if (mobile) await user.click(screen.getByRole('button', { name: 'Abrir menu' }))
  const labels = Array.from(document.querySelectorAll('[aria-label], [alt]'), (element) => `${element.getAttribute('aria-label') ?? ''} ${element.getAttribute('alt') ?? ''}`)
  const all = normalize([document.body.textContent, ...texts, ...labels].join(' '))
  expect(all).not.toMatch(unsupportedPriceClaim)
  expect(all).not.toMatch(/monitor|acompanh|vigi|alerta|preço-alvo|\balvo\b|\bavis|notifica|\bcole\b|API oficial|tempo real|todos os dias|scraping/i)
  expect(document.querySelector('.lp input, .lp textarea, .lp form')).toBeNull()
})

it.each(['.lp-product-card', '#problema', '#como-funciona', '#demonstracao', '#assistente'])('o exemplo em %s se identifica como ilustrativo', (selector) => {
  stubLandingEnvironment()
  renderLanding()
  for (const hide of ['.lp-mobile', '.lp-desktop']) {
    const copy = document.querySelector(selector)!.cloneNode(true) as Element
    copy.querySelectorAll(hide).forEach((element) => element.remove())
    expect(copy.textContent).toMatch(/ilustrativ/i)
  }
})
