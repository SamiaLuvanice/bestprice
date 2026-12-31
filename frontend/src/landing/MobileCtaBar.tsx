import { Link } from 'react-router-dom'
import { Button } from '../components/ui/button'
import { BestPriceRobot } from './BestPriceRobot'
import { useDestinations } from './destinations'

/** Barra fixa do quadro mobile (412:2047): só abaixo de 768 px, no lugar do companheiro de rolagem. */
export function MobileCtaBar() {
  const { offers } = useDestinations()
  return <aside className="lp-mobile-bar lp-mobile" aria-label="Ver ofertas" data-figma-mobile="412:2047">
    <BestPriceRobot size={35} className="lp-mobile-bar__robot" />
    <p>Quer ver as ofertas?</p>
    <Button asChild><Link to={offers}>Ver ofertas</Link></Button>
  </aside>
}
