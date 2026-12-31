import { useRef, type CSSProperties } from 'react'
import { Heart, Search } from 'lucide-react'
import { BestPriceRobot } from '../BestPriceRobot'
import { Responsive } from '../Responsive'
import { sample } from '../content'
import { useInView, useScrollProgress } from '../motion'

/**
 * 03 · Como funciona (412:881; mobile 412:1793). Os traços curtos de 01, 02 e 03 se preenchem em
 * sequência conforme a rolagem (`--progress`), como pede a nota 238:757; cada passo mostra seus
 * detalhes ao entrar na área visível, e o robô assume uma pose por passo: ler (neutro), procurar (escaneando), guardar (salva).
 */
export function HowItWorks() {
  const steps = useRef<HTMLDivElement>(null)
  const shown = useInView(steps)
  useScrollProgress(steps)
  return <section id="como-funciona" className="lp-how lp-night" aria-labelledby="lp-how-title" data-figma-desktop="412:881" data-figma-mobile="412:1793" data-companion="como-funciona">
    <div className="lp-container">
      <header className="lp-section-head">
      <p className="lp-eyebrow lp-eyebrow--green">Como funciona</p>
      <h2 id="lp-how-title" className="lp-title lp-title--how">Da busca à loja em três passos.</h2>
      <p className="lp-lead"><Responsive desktop="Você escolhe o que procurar. O BestPrice mostra o contexto. Exemplos ilustrativos." mobile="Você escolhe. O BestPrice mostra o contexto. Exemplos ilustrativos." /></p>
      </header>
      <div ref={steps} className="lp-steps" data-shown={shown || undefined}>
        <ol className="lp-steps__list">
        <li className="lp-step" style={{ '--at': 0 } as CSSProperties}>
          <div className="lp-step__art" aria-hidden="true">
            <BestPriceRobot state="neutral" size={104} />
            <span className="lp-step__checks lp-mono"><span>busca ✓</span> <span>filtros ✓</span> <span>ordem ✓</span></span>
            <span className="lp-step__search lp-mono"><Search />Buscar: smartphone</span>
          </div>
          <p className="lp-step__meta lp-mono"><span className="lp-step__number">01</span><span className="lp-step__rule" /><span className="lp-step__label">você</span></p>
          <h3>Encontre</h3>
          <p>Busque, filtre e ordene as ofertas disponíveis.</p>
        </li>
        <li className="lp-step" style={{ '--at': 0.5 } as CSSProperties}>
          <div className="lp-step__art" aria-hidden="true">
            <BestPriceRobot state="scanning" size={104} />
            <span className="lp-step__timeline">{Array.from({ length: 7 }, (_, index) => <span key={index} className="lp-step__tick" />)}</span>
            <span className="lp-pill lp-pill--down lp-step__change">↓ variação observada</span>
          </div>
          <p className="lp-step__meta lp-mono"><span className="lp-step__number">02</span><span className="lp-step__rule" /><span className="lp-step__label">BestPrice</span></p>
          <h3>Entenda</h3>
          <p>Veja preço, condições, origem e quando ele foi observado. Havendo base comparável, veja também a variação.</p>
        </li>
        <li className="lp-step" style={{ '--at': 1 } as CSSProperties}>
          <div className="lp-step__art" aria-hidden="true">
            <BestPriceRobot state="saved" size={104} />
            <span className="lp-step__saved"><Heart /><span><strong>Oferta salva</strong><span className="lp-mono">{`Smartphone Exemplo · ${sample.price}`}</span></span></span>
          </div>
          <p className="lp-step__meta lp-mono"><span className="lp-step__number lp-step__number--pink">03</span><span className="lp-step__rule lp-step__rule--pink" /><span className="lp-step__label">você</span></p>
          <h3>Decida</h3>
          <p>Salve para rever depois ou siga para o Mercado Livre. A compra acontece lá.</p>
        </li>
        </ol>
      </div>
    </div>
  </section>
}
