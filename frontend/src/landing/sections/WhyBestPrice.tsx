import { Clock, History, ShieldCheck, Heart, type LucideIcon } from 'lucide-react'
import { BestPriceRobot } from '../BestPriceRobot'
import { benefits } from '../content'

const icons: Record<(typeof benefits)[number]['icon'], LucideIcon> = { clock: Clock, history: History, shield: ShieldCheck, heart: Heart }

/** 05 · Por que BestPrice (412:1034; mobile 412:1901): lista com divisores, não cards (nota 238:767). */
export function WhyBestPrice() {
  return <section id="por-que" className="lp-why" aria-labelledby="lp-why-title" data-figma-desktop="412:1034" data-figma-mobile="412:1901" data-companion="por-que">
    <div className="lp-container lp-why__grid">
      <div className="lp-why__intro">
        <p className="lp-eyebrow">Por que BestPrice</p>
        <h2 id="lp-why-title" className="lp-title">Menos dúvida. Mais clareza na compra.</h2>
      </div>
      <ul className="lp-why__list">
        {benefits.map((benefit) => {
          const Icon = icons[benefit.icon]
          return <li key={benefit.title}>
            <span className="lp-why__icon" aria-hidden="true"><Icon /></span>
            <span><h3>{benefit.title}</h3><p>{benefit.text}</p></span>
          </li>
        })}
      </ul>
      <figure className="lp-why__quote">
        <BestPriceRobot size={123} className="lp-why__robot" />
        <figcaption className="lp-bubble"><span>Não compro nada por você.</span> <span>Só mostro o contexto.</span></figcaption>
      </figure>
    </div>
  </section>
}
