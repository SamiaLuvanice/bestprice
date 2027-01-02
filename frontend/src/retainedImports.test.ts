import { readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { expect, it } from 'vitest'

// 0101/AC03–AC04: as telas mantidas não importam o monitoramento (dashboard/), que sai na #535.
const sourceRoot = join(process.cwd(), 'src')
const monitoring = join(sourceRoot, 'dashboard')

/** App monta as rotas das duas partes; o catálogo de desenvolvimento ainda exibe o gráfico de preços. */
const allowed = ['App.tsx', 'dev/DesignSystemCatalog.tsx']

function sourceFiles(directory: string): string[] {
  return readdirSync(directory).flatMap((name) => {
    const path = join(directory, name)
    if (path === monitoring || path === join(sourceRoot, 'test')) return []
    if (statSync(path).isDirectory()) return sourceFiles(path)
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : []
  })
}

function importsMonitoring(file: string, source: string): boolean {
  return [...source.matchAll(/(?:from|import)\s*\(?\s*['"]([^'"]+)['"]/g)].some(([, target]) => {
    const path = target.startsWith('@/') ? join(sourceRoot, target.slice(2)) : resolve(dirname(file), target)
    return !relative(monitoring, path).startsWith('..')
  })
}

it('reconhece import relativo, por alias e dinâmico', () => {
  const file = join(sourceRoot, 'auth', 'Exemplo.tsx')
  expect(importsMonitoring(file, "import { X } from '../dashboard/X'")).toBe(true)
  expect(importsMonitoring(file, "import { X } from '@/dashboard/X'")).toBe(true)
  expect(importsMonitoring(file, "const X = lazy(() => import('../dashboard/X'))")).toBe(true)
  expect(importsMonitoring(file, "import { X } from '../components/X'; import 'react'")).toBe(false)
})

it('só o App e o catálogo de desenvolvimento importam o monitoramento', () => {
  const files = sourceFiles(sourceRoot)
  expect(files.length).toBeGreaterThan(50)
  const offenders = files.filter((file) => importsMonitoring(file, readFileSync(file, 'utf8')))
    .map((file) => relative(sourceRoot, file).replaceAll('\\', '/')).sort()
  expect(offenders).toEqual(allowed)
})
