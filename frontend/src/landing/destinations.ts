import { createContext, useContext } from 'react'
import { homePath } from '../navigation/returnTo'

/**
 * Destinos das ações da landing (spec 0099, tabela "Ações"). Ofertas já é o destino padrão depois
 * de entrar (0098), por isso as ações não levam `returnTo`.
 * Sessão ou cadastro ainda em verificação, ou com falha, chegam aqui como false: as ações seguem
 * como "sem sessão" e "cadastro desligado", o caminho que nunca bloqueia o visitante.
 */
export type LandingDestinations = {
  /** "Ver ofertas". */
  offers: string
  /** "Entrar" e "Já tenho conta". */
  login: string
}

export function landingDestinations(authenticated: boolean, signupAvailable: boolean): LandingDestinations {
  if (authenticated) return { offers: homePath, login: homePath }
  return { offers: signupAvailable ? '/cadastro' : '/login', login: '/login' }
}

export const DestinationsContext = createContext<LandingDestinations>(landingDestinations(false, false))

export function useDestinations(): LandingDestinations {
  return useContext(DestinationsContext)
}
