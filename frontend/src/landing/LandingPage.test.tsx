import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LandingPage } from './LandingPage'
import { stubLandingEnvironment } from './landingTestEnv'

function Where() {
  const location = useLocation()
  return <p data-testid="where">{location.pathname + location.search}</p>
}

type Props = { authenticated?: boolean; signupAvailable?: boolean }

function renderLanding(props: Props = {}) {
  return render(<MemoryRouter initialEntries={['/']}>
    <Routes>
      <Route path="/" element={<><LandingPage {...props} /><Where /></>} />
      <Route path="*" element={<Where />} />
    </Routes>
  </MemoryRouter>)
}

const fetchSpy = vi.fn()

beforeEach(() => {
  stubLandingEnvironment()
  vi.stubGlobal('fetch', fetchSpy)
  fetchSpy.mockReset()
  window.sessionStorage.clear()
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.sessionStorage.clear()
})

// 0099/AC04: tabela "Ações". Sessão e cadastro indeterminados (carregando ou com falha) chegam à
// landing como false (0050), por isso viram a linha "desligado". Ofertas é o destino padrão (0098).
const matrix: [string, Props, string, string][] = [
  ['sem sessão, cadastro ligado', { authenticated: false, signupAvailable: true }, '/cadastro', '/login'],
  ['sem sessão, cadastro desligado', { authenticated: false, signupAvailable: false }, '/login', '/login'],
  ['sem sessão, cadastro carregando ou com falha (props omitidas)', {}, '/login', '/login'],
  ['com sessão, cadastro ligado', { authenticated: true, signupAvailable: true }, '/app/ofertas', '/app/ofertas'],
  ['com sessão, cadastro desligado', { authenticated: true, signupAvailable: false }, '/app/ofertas', '/app/ofertas'],
]

describe.each(matrix)('destinos — %s', (_case, props, offersTarget, loginTarget) => {
  it('as ações "Ver ofertas" levam ao destino da tabela', () => {
    renderLanding(props)
    // Cabeçalho, hero, assistente, CTA final e barra móvel.
    const links = screen.getAllByRole('link', { name: /^Ver ofertas/ })
    expect(links).toHaveLength(5)
    for (const link of links) expect(link).toHaveAttribute('href', offersTarget)
  })

  it('Entrar e Já tenho conta levam ao destino da tabela, sem returnTo', () => {
    renderLanding(props)
    const loginLinks = [...screen.getAllByRole('link', { name: /^Entrar$/ }), ...screen.getAllByRole('link', { name: /^Já tenho conta$/ })]
    expect(loginLinks.length).toBeGreaterThanOrEqual(3)
    for (const link of loginLinks) expect(link).toHaveAttribute('href', loginTarget)
  })

  it('usar a landing não guarda link para o monitoramento nem consulta a API', async () => {
    renderLanding(props)
    await userEvent.setup().click(screen.getAllByRole('link', { name: /^Ver ofertas/ })[0])
    expect(screen.getByTestId('where')).toHaveTextContent(offersTarget)
    expect(window.sessionStorage).toHaveLength(0)
    expect(fetchSpy).not.toHaveBeenCalled()
  })
})

it('âncoras do cabeçalho e do rodapé rolam até a seção, sem sair da página', () => {
  renderLanding()
  const nav = screen.getByRole('navigation', { name: 'Navegação principal' })
  const anchors: [string, string][] = [['Como funciona', '#como-funciona'], ['Demonstração', '#demonstracao'], ['Assistente', '#assistente'], ['Perguntas', '#perguntas']]
  for (const [name, href] of anchors) {
    expect(within(nav).getByRole('link', { name })).toHaveAttribute('href', href)
    expect(document.querySelector(href)).not.toBeNull()
  }
  const footer = screen.getByRole('contentinfo')
  for (const [name, href] of [['Como funciona', '#como-funciona'], ['Assistente', '#assistente'], ['Perguntas', '#perguntas']]) {
    expect(within(footer).getByRole('link', { name })).toHaveAttribute('href', href)
  }
})

it('"Como funciona" no hero rola até a seção', () => {
  renderLanding()
  const hero = document.querySelector<HTMLElement>('#inicio')!
  expect(within(hero).getByRole('link', { name: 'Como funciona' })).toHaveAttribute('href', '#como-funciona')
})
