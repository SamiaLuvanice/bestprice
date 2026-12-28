import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiFailure } from '../../api'
import { discoveryApi } from './api'
import { favoriteFailure } from './offerText'

type Mark = { id: string; favorite: boolean }
export type Favorites = {
  isSaved: (offer: Mark) => boolean
  isPending: (id: string) => boolean
  failure: (id: string) => string | undefined
  /** Salva ou remove. `name` identifica a oferta no anúncio do resultado. */
  toggle: (offer: Mark, name: string) => void
  /** Chame ao iniciar uma consulta e entregue ao retorno as ofertas recebidas. */
  track: () => (offers: Mark[]) => void
  /** Ordem da última oferta salva. Se mudar depois de uma consulta a Salvas, falta uma oferta nela. */
  lastSave: number
  spoken: { turn: number; text: string }
}

const without = <T,>(map: ReadonlyMap<string, T>, ids: string[]) => {
  const next = new Map(map)
  for (const id of ids) next.delete(id)
  return next
}

/**
 * O que se sabe dos favoritos desta conta, comum a lista, detalhe e Salvas. Vive no `ResearchArea`, que
 * é recriado por conta: um envio que termina em outra tela, mesmo fora de Ofertas, não se perde.
 *
 * Cada consulta e cada confirmação recebem um número de ordem. A resposta de uma consulta iniciada
 * antes da confirmação chega com o estado antigo e não a desfaz.
 */
export function useFavorites(onUnauthenticated: (text: string) => void): Favorites {
  const [known, setKnown] = useState<ReadonlyMap<string, { saved: boolean; turn: number }>>(new Map())
  const [pending, setPending] = useState<ReadonlySet<string>>(new Set())
  const [failures, setFailures] = useState<ReadonlyMap<string, { text: string; turn: number }>>(new Map())
  const [lastSave, setLastSave] = useState(0)
  const [spoken, setSpoken] = useState({ turn: 0, text: '' })
  const turn = useRef(0)
  // Trava síncrona: dois cliques no mesmo quadro ainda não viram a nova renderização.
  const sending = useRef(new Set<string>())
  const active = useRef(true)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])

  const track = useCallback(() => {
    turn.current += 1
    const started = turn.current
    return (offers: Mark[]) => {
      setKnown((old) => {
        const next = new Map(old)
        for (const { id, favorite } of offers) if ((next.get(id)?.turn ?? 0) < started) next.set(id, { saved: favorite, turn: started })
        return next
      })
      // A consulta posterior à falha diz como a oferta ficou: o aviso antigo pode contradizê-la.
      setFailures((old) => without(old, offers.map(({ id }) => id).filter((id) => (old.get(id)?.turn ?? started) < started)))
    }
  }, [])

  const isSaved = ({ id, favorite }: Mark) => known.get(id)?.saved ?? favorite

  function toggle(offer: Mark, name: string) {
    const { id } = offer
    if (sending.current.has(id)) return
    const saving = !isSaved(offer)
    sending.current.add(id)
    setPending(new Set(sending.current))
    setFailures((old) => without(old, [id]))
    const settle = () => {
      sending.current.delete(id)
      if (active.current) setPending(new Set(sending.current))
      return active.current
    }
    void (saving ? discoveryApi.saveFavorite(id) : discoveryApi.removeFavorite(id)).then(() => {
      if (!settle()) return
      turn.current += 1
      const confirmed = turn.current
      setKnown((old) => new Map(old).set(id, { saved: saving, turn: confirmed }))
      if (saving) setLastSave(confirmed)
      setSpoken({ turn: confirmed, text: `Oferta ${saving ? 'salva nos' : 'removida dos'} favoritos: ${name}.` })
    }, (failure: unknown) => {
      if (!settle()) return
      if (failure instanceof ApiFailure && failure.status === 401) { onUnauthenticated(failure.message); return }
      turn.current += 1
      const failed = turn.current
      setFailures((old) => new Map(old).set(id, { text: favoriteFailure(failure, saving), turn: failed }))
    })
  }

  return { isSaved, isPending: (id) => pending.has(id), failure: (id) => failures.get(id)?.text, toggle, track, lastSave, spoken }
}
