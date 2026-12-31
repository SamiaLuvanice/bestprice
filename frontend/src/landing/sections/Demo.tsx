import { useRef } from 'react'
import { ArrowDown, ArrowRight, History } from 'lucide-react'
import { BestPriceRobot } from '../BestPriceRobot'
import { Responsive } from '../Responsive'
import { StepChart } from '../StepChart'
import { demoChanges, demoMonths, demoSteps, sample } from '../content'
import { useScrollProgress } from '../motion'

/**
 * 04 · Demonstração (412:944; mobile 412:1854). Dados ilustrativos e fixos. O gráfico em degraus se
 * desenha conforme a rolagem e o robô pousa no último ponto com a dica do menor preço observado.
 */
export function Demo() {
  const chart = useRef<HTMLDivElement>(null)
  useScrollProgress(chart)
  return <section id="demonstracao" className="lp-demo lp-night" aria-labelledby="lp-demo-title" data-figma-desktop="412:944" data-figma-mobile="412:1854" data-companion="demonstracao">
    <div className="lp-container">
      <header className="lp-section-head">
      <p className="lp-eyebrow lp-eyebrow--green">Demonstração</p>
      <h2 id="lp-demo-title" className="lp-title">Uma oferta, com o preço em contexto.</h2>
      <p className="lp-lead lp-desktop">Exemplo ilustrativo de como o BestPrice apresenta uma oferta com observações anteriores.</p>
      </header>
      <article className="lp-demo__panel" aria-label="Exemplo ilustrativo de oferta com observações anteriores">
        <div className="lp-demo__summary">
          <div className="lp-demo__product">
            <span className="lp-phone lp-phone--night" aria-hidden="true" />
            <span><strong>Smartphone Exemplo 128 GB</strong>
              <Responsive
                desktop={<><span className="lp-mono lp-demo__id">Exemplo ilustrativo</span><span className="lp-demo__available"><span className="lp-dot" aria-hidden="true" />Disponível</span></>}
                mobile={<span className="lp-mono lp-demo__id">Exemplo ilustrativo</span>} /></span>
          </div>
          <p className="lp-label lp-desktop">Preço observado</p>
          <p className="lp-demo__price">{sample.price}</p>
          <p className="lp-demo__badges">
            <span className="lp-pill lp-pill--down"><ArrowDown aria-hidden="true" /><Responsive desktop="5,1% vs. anterior" mobile="5,1%" /></span>
            <span className="lp-pill lp-pill--target"><span className="lp-dot lp-dot--night" aria-hidden="true" />menor observado</span>
          </p>
          <dl className="lp-demo__stats">
            <div><dt>Anterior</dt><dd>{sample.previous}</dd></div>
            <div><dt>Menor observado</dt><dd className="lp-down">{sample.price}</dd></div>
            <div><dt>Maior observado</dt><dd>{sample.highest}</dd></div>
            <div><dt>Condição</dt><dd className="lp-target">Sem cupom</dd></div>
            <div className="lp-desktop"><dt>Observado em</dt><dd>28 nov, 10:42</dd></div>
            <div className="lp-desktop"><dt>Mudança anterior</dt><dd>24 nov, 08:15</dd></div>
          </dl>
          <p className="lp-demo__listing lp-desktop">Ver oferta no Mercado Livre<ArrowRight aria-hidden="true" /></p>
        </div>
        <div className="lp-demo__history">
          <div className="lp-desktop lp-demo__history-head">
            <h3>Preços observados</h3>
            <span className="lp-pill lp-pill--night"><History aria-hidden="true" />Desde a 1ª observação</span>
          </div>
          <div ref={chart} className="lp-demo__chart">
            <StepChart steps={demoSteps} min={1780} max={2240} draw="scroll" height={170}>
              <span className="lp-demo__lander"><BestPriceRobot state="found" size={44} /></span>
              <span className="lp-demo__tip">
                <strong>Menor preço observado</strong>
                <span className="lp-mono"><Responsive desktop={`28 nov, 10:42 · ${sample.price}`} mobile="28 nov, 10:42" /></span>
              </span>
            </StepChart>
            <p className="lp-demo__months lp-mono lp-desktop" aria-hidden="true">{demoMonths.map((month) => <span key={month}>{month}</span>)}</p>
          </div>
          <ul className="lp-demo__changes lp-desktop">
            {demoChanges.map((item) => <li key={item.when} className="lp-mono"><span>{item.when}</span><strong>{item.change}</strong></li>)}
          </ul>
        </div>
      </article>
      <p className="lp-footnote"><Responsive
        desktop="Dados ilustrativos. O histórico mostra só o que o BestPrice observou, não todo o passado do anúncio."
        mobile="Dados ilustrativos. O histórico mostra só o que o BestPrice observou." /></p>
    </div>
  </section>
}
