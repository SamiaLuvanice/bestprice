/** Página principal da área logada (0098): destino do login, do cadastro, de `/app` e da marca. */
export const homePath = '/app/ofertas'

/** A URL de retorno é só um caminho conhecido, sem query ou fragmento. */
export function safeReturnTo(value: string | null): string {
  if (!value || /[%\\?#]/.test(value) ||
    Array.from(value).some((char) => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)) return '/'
  if (value === '/' || value === '/produtos' || value === '/alertas') return value
  if (['/app', '/app/dashboard', '/app/assistant', '/app/compare', '/app/history', '/app/ofertas', '/app/monitoring', '/app/monitoring/alerts', '/app/monitoring/overview'].includes(value)) return value
  if (/^\/app\/(assistant|compare|monitoring|ofertas)\/[a-zA-Z0-9-]+$/.test(value)) return value
  if (/^\/produtos\/[a-zA-Z0-9-]+$/.test(value)) return value
  return '/'
}
