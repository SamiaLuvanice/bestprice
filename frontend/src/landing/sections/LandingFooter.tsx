import { Link } from 'react-router-dom'
import { Brand } from '../../components/Brand'
import { useDestinations } from '../destinations'

/** 09 · Rodapé (412:1195; mobile 412:2040). "Perguntas" só aparece no quadro desktop. */
export function LandingFooter() {
  const { login } = useDestinations()
  return <footer className="lp-footer lp-night" data-figma-desktop="412:1195" data-figma-mobile="412:2040">
    <div className="lp-container lp-footer__inner">
      <div>
        <Brand className="lp-footer__brand" />
        <p>Ofertas do Mercado Livre Brasil, com o preço em contexto.</p>
      </div>
      <nav aria-label="Rodapé" className="lp-footer__links">
        <a href="#como-funciona">Como funciona</a>
        <a href="#assistente">Assistente</a>
        <a href="#perguntas" className="lp-desktop">Perguntas</a>
        <Link to={login}>Entrar</Link>
      </nav>
    </div>
  </footer>
}
