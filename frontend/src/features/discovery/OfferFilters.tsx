import { useEffect, useRef, useState, type FormEvent, type RefObject } from 'react'
import { ArrowLeft } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { formatMoney } from '../../lib/format'
import { targetPriceError } from '../../lib/targetPrice'
import { invertedRange, offerSorts, offersPath, parsePrice, writeSearch, type OfferSearch } from './offerQuery'
import { filtersButtonId, type OffersMemory } from './offersMemory'
import { sortLabels } from './offerText'

type PriceField = 'min_price' | 'max_price'
const priceLabels: Record<PriceField, string> = { min_price: 'Preço mínimo', max_price: 'Preço máximo' }

export function OfferFilters({ query, memory }: { query: OfferSearch; memory: RefObject<OffersMemory> }) {
  const navigate = useNavigate()
  const heading = useRef<HTMLHeadingElement>(null)
  const [category, setCategory] = useState(query.category ?? '')
  const [prices, setPrices] = useState({ min_price: formatMoney(query.min_price ?? null) ?? '', max_price: formatMoney(query.max_price ?? null) ?? '' })
  const [sort, setSort] = useState(query.sort ?? 'recent')
  const [error, setError] = useState<{ field: PriceField; text: string } | null>(null)
  // A API não publica as categorias (0089): vale o que apareceu nesta visita, mais a do endereço.
  const [categories] = useState(() => [...new Set([...memory.current.categories, ...(query.category ? [query.category] : [])])].sort((a, b) => a.localeCompare(b, 'pt-BR')))
  useEffect(() => { memory.current.focusId = filtersButtonId; window.scrollTo(0, 0); heading.current?.focus() }, [memory])

  /** Substitui os filtros no histórico: voltar leva à lista anterior, não a este formulário. */
  function apply(next: OfferSearch) {
    memory.current.scroll = 0
    navigate({ pathname: offersPath, search: writeSearch(next) }, { replace: true })
  }
  function reject(field: PriceField, text: string) {
    setError({ field, text })
    document.getElementById(field)?.focus()
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    const range: Pick<OfferSearch, PriceField> = {}
    for (const field of ['min_price', 'max_price'] as const) {
      if (!prices[field].trim()) continue
      const price = parsePrice(prices[field])
      if (price === null) return reject(field, targetPriceError)
      range[field] = price
    }
    if (invertedRange(range.min_price, range.max_price)) return reject('min_price', 'O preço mínimo não pode superar o máximo.')
    apply({ q: query.q, category: category || undefined, ...range, sort: sort === 'recent' ? undefined : sort })
  }

  return <main id="research-content" className="research-content offers-page">
    <Button variant="link" className="offers-back" onClick={() => navigate(-1)}><ArrowLeft aria-hidden="true" />Voltar para ofertas</Button>
    <header className="offers-heading"><h1 ref={heading} tabIndex={-1}>Filtros de ofertas</h1><p>Selecione o recorte que quer comparar.</p></header>
    <form className="offers-filters" noValidate onSubmit={submit}>
      <div><label htmlFor="category">Categoria</label>
        <select id="category" value={category} aria-describedby="category-hint" onChange={(event) => setCategory(event.target.value)}>
          <option value="">Todas as categorias</option>{categories.map((name) => <option key={name} value={name}>{name}</option>)}
        </select>
        <p id="category-hint">Categorias das ofertas que você já viu nesta visita.</p></div>
      <div className="offers-filters-range">{(['min_price', 'max_price'] as const).map((field) => {
        const invalid = error?.field === field
        return <div key={field}><label htmlFor={field}>{priceLabels[field]}</label>
          <Input id={field} inputMode="decimal" autoComplete="off" placeholder="Em reais" value={prices[field]} aria-invalid={invalid} aria-describedby={invalid ? `${field}-error` : undefined}
            onChange={(event) => { setPrices((old) => ({ ...old, [field]: event.target.value })); setError(null) }} />
          {invalid && <p id={`${field}-error`} role="alert">{error.text}</p>}</div>
      })}</div>
      <div><label htmlFor="sort">Ordenação</label>
        <select id="sort" value={sort} aria-describedby="sort-hint" onChange={(event) => setSort(offerSorts.find((item) => item === event.target.value) ?? 'recent')}>
          {offerSorts.map((item) => <option key={item} value={item}>{sortLabels[item]}</option>)}
        </select>
        <p id="sort-hint">Faixa e ordem por preço usam só valores sem condição, com o frete à parte.</p></div>
      <div className="offers-filters-actions"><Button type="submit">Aplicar filtros</Button><Button type="button" variant="outline" onClick={() => apply({ q: query.q })}>Limpar filtros</Button></div>
    </form>
  </main>
}
