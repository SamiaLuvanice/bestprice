import { useRef, useState, type CSSProperties } from 'react'
import { AppWindow, ArrowDown, ArrowUp, CircleHelp, Ticket } from 'lucide-react'
import { BestPriceRobot } from '../BestPriceRobot'
import { Responsive } from '../Responsive'
import { sample } from '../content'
import { useInView } from '../motion'

const tabs = ['Smartphone Exemplo 128…', 'Smartphone Exemplo 128…', 'Fone Bluetooth X…', 'Smartphone Exemplo 128…']

const scenes = [
  { title: 'Muitas abas abertas', text: 'Você compara anúncios e continua sem saber se o preço é bom.' },
  { title: 'Desconto sobre qual preço?', text: 'O percentual anunciado nem sempre diz quanto o produto custava antes.' },
  { title: 'Condições escondidas', text: 'Cupom e forma de pagamento mudam o valor final.' },
] as const

/**
 * Mobile (412:1753): as três cenas viram um carrossel horizontal com scroll-snap. A faixa é uma
 * região rotulada e focável (setas rolam pelo teclado); os indicadores acompanham a posição e são
 * decorativos, porque a lista já diz quantas cenas há. A página nunca rola para o lado.
 */
function SceneCarousel() {
  const [active, setActive] = useState(0)
  const chips = [
    { icon: <AppWindow />, label: '12 abas abertas' },
    { icon: <CircleHelp />, label: 'Ontem estava mais barato?' },
    { icon: <Ticket />, label: sample.withCouponCompact },
  ]
  return <div className="lp-carousel lp-mobile">
    <div className="lp-carousel__track" role="region" aria-label="Dúvidas antes de comprar" tabIndex={0}
      onScroll={(event) => {
        const track = event.currentTarget
        const card = track.firstElementChild?.firstElementChild as HTMLElement | null
        const step = (card?.offsetWidth ?? track.clientWidth) + 12
        // No fim da faixa a última cena pode não alinhar ao início: o indicador vai para ela.
        const atEnd = track.scrollLeft >= track.scrollWidth - track.clientWidth - 2
        setActive(atEnd ? scenes.length - 1 : Math.min(scenes.length - 1, Math.max(0, Math.round(track.scrollLeft / step))))
      }}>
      <ul>{scenes.map((scene, index) => <li key={scene.title} className="lp-carousel__card">
        <span className="lp-chip"><span className="lp-chip__icon" aria-hidden="true">{chips[index].icon}</span><span>{chips[index].label}</span></span>
        <h3>{scene.title}</h3>
        <p>{scene.text}</p>
      </li>)}</ul>
    </div>
    <p className="lp-carousel__dots" aria-hidden="true">{scenes.map((scene, index) => <span key={scene.title} data-active={index === active || undefined} />)}</p>
  </div>
}

/** 02 · Problema → virada (412:812; mobile 412:1753). */
export function Problem() {
  const scenesRef = useRef<HTMLOListElement>(null)
  const shown = useInView(scenesRef)
  return <section id="problema" className="lp-problem" aria-labelledby="lp-problem-title" data-figma-desktop="412:812" data-figma-mobile="412:1753" data-companion="problema">
    <div className="lp-container lp-problem__inner">
      <header className="lp-section-head">
        <p className="lp-eyebrow"><Responsive desktop="Antes de comprar · Exemplos ilustrativos" mobile="Exemplos ilustrativos" /></p>
        <h2 id="lp-problem-title" className="lp-title">Um desconto sozinho não conta a história toda.</h2>
      </header>
      <ol ref={scenesRef} className="lp-scenes lp-desktop" data-shown={shown || undefined}>
        <li className="lp-scene" style={{ '--i': 0 } as CSSProperties}>
          <div className="lp-scene__art lp-tabs" aria-hidden="true">
            <span className="lp-tabs__stack">{tabs.map((tab, index) => <span key={index} className={`lp-tab lp-tab--${index}`}>
              <span className="lp-tab__icon" /><span className="lp-tab__name">{tab}</span><span className="lp-tab__close">×</span></span>)}</span>
            <span className="lp-tabs__count">12 abas abertas</span>
          </div>
          <h3>{scenes[0].title}</h3>
          <p>{scenes[0].text}</p>
        </li>
        <li className="lp-scene" style={{ '--i': 1 } as CSSProperties}>
          <div className="lp-scene__art lp-doubts" aria-hidden="true">
            <span className="lp-doubt"><CircleHelp /><span>Ontem estava mais barato?</span></span>
            <span className="lp-doubt lp-doubt--second"><CircleHelp /><span>Esse desconto é de verdade?</span></span>
          </div>
          <h3>{scenes[1].title}</h3>
          <p>{scenes[1].text}</p>
        </li>
        <li className="lp-scene" style={{ '--i': 2 } as CSSProperties}>
          <div className="lp-scene__art lp-moment" aria-hidden="true">
            <span className="lp-moment__card"><span className="lp-mono">Com cupom</span><strong>{sample.price}</strong></span>
            <span className="lp-moment__card lp-moment__card--late"><span className="lp-mono">Sem cupom</span><strong>{sample.withoutCoupon}</strong>
              <span className="lp-pill lp-pill--up"><ArrowUp />10,8%</span></span>
          </div>
          <h3>{scenes[2].title}</h3>
          <p>{scenes[2].text}</p>
        </li>
      </ol>
      <SceneCarousel />
      <div className="lp-turn">
        <BestPriceRobot size={109} className="lp-turn__robot" />
        <div className="lp-turn__text">
          <p className="lp-turn__title">Eu organizo.</p>
          <p className="lp-turn__lead"><Responsive desktop="O preço, as condições e o que já observei ficam no mesmo lugar." mobile="Preço, condições e observações no mesmo lugar." /></p>
        </div>
        <a className="lp-turn__next lp-desktop" href="#como-funciona" aria-label="Ir para Como funciona"><ArrowDown aria-hidden="true" /></a>
      </div>
    </div>
  </section>
}
