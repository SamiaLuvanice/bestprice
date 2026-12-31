import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowDown, ArrowRight, CalendarDays, History, ShieldCheck } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { BestPriceRobot } from '../BestPriceRobot'
import { Responsive } from '../Responsive'
import { StepChart } from '../StepChart'
import { heroSteps, recentObservations, sample } from '../content'
import { useDestinations } from '../destinations'

/** 01 · Hero, com o robô e uma oferta ilustrativa (412:755; mobile 412:1706). */
export function Hero() {
  const { offers } = useDestinations()
  const [found, setFound] = useState(false)

  return <section id="inicio" className="lp-hero" aria-labelledby="lp-hero-title" data-figma-desktop="412:755" data-figma-mobile="412:1706" data-companion="inicio">
    <div className="lp-hero__backdrop" aria-hidden="true" />
    <div className="lp-container lp-hero__grid">
      <div className="lp-hero__copy">
        <p className="lp-live"><span className="lp-live__dot" aria-hidden="true" />
          Ofertas do Mercado Livre</p>
        <h1 id="lp-hero-title" className="lp-hero__title">Veja a oferta. Entenda o preço.</h1>
        <p className="lp-hero__kicker">Ofertas do Mercado Livre com o que já observamos sobre cada preço.</p>
        <div className="lp-hero__actions">
          <Button asChild size="lg"><Link to={offers}>Ver ofertas<ArrowRight aria-hidden="true" /></Link></Button>
          <Button asChild variant="outline" className="lp-hero__more"><a href="#como-funciona">Como funciona</a></Button>
        </div>
        <ul className="lp-proofs">
          <li><ShieldCheck aria-hidden="true" />Origem identificada</li>
          <li><CalendarDays aria-hidden="true" />Data da observação</li>
          <li><History aria-hidden="true" />A compra é na loja</li>
        </ul>
      </div>

      <div className="lp-hero__stage">
        <div className="lp-hero__robot" onPointerEnter={() => setFound(true)} onPointerLeave={() => setFound(false)}>
          <BestPriceRobot state={found ? 'found' : 'scanning'} size={185} badge="menor observado" floating lazy={false}
            alt="Robô do BestPrice mostrando uma oferta" />
          <p className="lp-bubble lp-hero__bubble">Olha o que eu achei.</p>
        </div>
        <article className="lp-product-card" aria-label="Exemplo ilustrativo de oferta">
          <div className="lp-product-card__head">
            <span className="lp-phone" aria-hidden="true" />
            <span className="lp-product-card__name"><strong>Smartphone Exemplo</strong><span className="lp-mono">Exemplo ilustrativo</span></span>
            <span className="lp-pill lp-pill--down"><ArrowDown aria-hidden="true" />5,1%</span>
          </div>
          <p className="lp-product-card__price"><strong>{sample.price}</strong><s className="lp-mono">{sample.previous}</s></p>
          <StepChart steps={heroSteps} min={1820} max={2020} draw="load" className="lp-hero__chart" />
          <div className="lp-product-card__foot">
            <span className="lp-mono"><span className="lp-dot" aria-hidden="true" />Observado em 28 nov, 10:42</span>
          </div>
        </article>
        <div className="lp-toast">
          <span className="lp-toast__icon" aria-hidden="true"><ArrowDown /></span>
          <span><strong>Menor preço observado</strong>
            <span className="lp-mono"><Responsive desktop={`Smartphone Exemplo · ${sample.price}`} mobile={sample.price} /></span></span>
        </div>
        <div className="lp-checks lp-desktop">
          <p className="lp-label">Observações recentes</p>
          <ul>{recentObservations.map((check) => <li key={check.when} className="lp-mono">
            <span>{check.when}</span><strong>{check.price}</strong><span className={check.down ? 'lp-down' : undefined}>{check.change}</span>
          </li>)}</ul>
        </div>
      </div>
    </div>
  </section>
}
