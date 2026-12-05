/* global process, console */
// 0071: recomprime no lugar as imagens versionadas, mantendo nome e formato, para que cada
// evidência fique dentro do limite de harness.yaml (images.max_kb). Rodado manualmente, antes
// do commit; não faz parte do build. Requer `npm ci` em frontend/ (usa o sharp).
//
// Uso (da raiz do repositório):
//   node frontend/scripts/optimize-images.mjs [--lossless] [--min-kb N] [--max-width N] [--quality N]
//     <arquivos ou pastas...>
//
// Modo padrão, com perda (evidência): largura máxima de 1600 px sem ampliar; PNG com paleta
// (quality 80, effort 10, compressionLevel 9); JPEG mozjpeg quality 80; WebP quality 80.
// --max-width N (padrão 1600) e --quality N (padrão 80, de 1 a 100) ajustam o modo com perda,
// para a imagem que ainda passar do limite; --lossless as recusa.
// --lossless: só PNG, compressionLevel 9 com adaptiveFiltering, sem paleta e sem redimensionar.
// É o único modo aceito em __screenshots__ (referências de teste visual): o modo com perda
// recusa esses caminhos e sai com 1. Só grava quando o resultado é menor; pula arquivos abaixo
// de --min-kb (padrão 150).
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { extname, join } from 'node:path'
import sharp from 'sharp'

const KB = 1024
const EXTENSIONS = new Set(['.png', '.jpg', '.jpeg', '.webp'])
const SKIPPED_DIRS = new Set(['.git', 'node_modules', 'dist', '.worktrees', 'test-results', 'playwright-report'])
const SCREENSHOTS = /(^|[\\/])__screenshots__([\\/]|$)/

// Opções numéricas: nome no objeto de opções e faixa aceita.
const NUMERIC_OPTIONS = {
  '--min-kb': { key: 'minKb', min: 0, max: Infinity, integer: false },
  '--max-width': { key: 'maxWidth', min: 1, max: Infinity, integer: true, lossyOnly: true },
  '--quality': { key: 'quality', min: 1, max: 100, integer: true, lossyOnly: true },
}

function parseArgs(argv) {
  const options = { lossless: false, minKb: 150, maxWidth: 1600, quality: 80, targets: [] }
  const lossyOnlyGiven = []
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i]
    const numeric = NUMERIC_OPTIONS[arg]
    if (arg === '--lossless') options.lossless = true
    else if (numeric) {
      const value = Number(argv[i + 1])
      i += 1
      const valid = Number.isFinite(value) && value >= numeric.min && value <= numeric.max
      if (!valid || (numeric.integer && !Number.isInteger(value))) {
        const range = numeric.max === Infinity ? `a partir de ${numeric.min}` : `de ${numeric.min} a ${numeric.max}`
        throw new Error(`${arg} exige um número ${range}`)
      }
      options[numeric.key] = value
      if (numeric.lossyOnly) lossyOnlyGiven.push(arg)
    } else if (arg.startsWith('--')) throw new Error(`opção desconhecida: ${arg}`)
    else options.targets.push(arg)
  }
  if (options.lossless && lossyOnlyGiven.length > 0) {
    throw new Error(`${lossyOnlyGiven.join(' e ')} só vale no modo com perda; --lossless não redimensiona nem muda a qualidade`)
  }
  if (options.targets.length === 0) throw new Error('informe ao menos um arquivo ou pasta')
  return options
}

function collect(target, files) {
  const stat = statSync(target)
  if (stat.isDirectory()) {
    for (const entry of readdirSync(target, { withFileTypes: true })) {
      if (entry.isDirectory() && SKIPPED_DIRS.has(entry.name)) continue
      collect(join(target, entry.name), files)
    }
  } else if (stat.isFile() && EXTENSIONS.has(extname(target).toLowerCase())) {
    files.push(target)
  }
  return files
}

async function encode(input, extension, { lossless, maxWidth, quality }) {
  if (lossless) {
    if (extension !== '.png') return null
    const { depth } = await sharp(input).metadata()
    // Acima de 8 bits por canal a reescrita não seria sem perda.
    if (depth !== 'uchar') return null
    return sharp(input).png({ compressionLevel: 9, adaptiveFiltering: true, palette: false }).toBuffer()
  }
  const image = sharp(input).rotate().resize({ width: maxWidth, withoutEnlargement: true })
  if (extension === '.png') return image.png({ palette: true, quality, effort: 10, compressionLevel: 9 }).toBuffer()
  if (extension === '.webp') return image.webp({ quality }).toBuffer()
  return image.jpeg({ mozjpeg: true, quality }).toBuffer()
}

function kb(bytes) {
  return `${Math.round(bytes / KB)} KB`
}

async function main(argv) {
  const options = parseArgs(argv)
  const files = options.targets.flatMap((target) => collect(target, []))
  if (!options.lossless) {
    const protectedFiles = files.filter((file) => SCREENSHOTS.test(file))
    if (protectedFiles.length > 0) {
      console.error('Referências de teste visual (__screenshots__) só aceitam --lossless. Recusado:')
      for (const file of protectedFiles) console.error(`  - ${file}`)
      return 1
    }
  }

  let before = 0
  let after = 0
  let changed = 0
  for (const file of files) {
    const input = readFileSync(file)
    if (input.length < options.minKb * KB) continue
    const output = await encode(input, extname(file).toLowerCase(), options)
    before += input.length
    if (output && output.length < input.length) {
      writeFileSync(file, output)
      after += output.length
      changed += 1
      console.log(`${file}: ${kb(input.length)} → ${kb(output.length)}`)
    } else {
      after += input.length
      console.log(`${file}: ${kb(input.length)} mantido`)
    }
  }
  console.log(`Total: ${changed} de ${files.length} imagens regravadas; ${kb(before)} → ${kb(after)}`)
  return 0
}

main(process.argv.slice(2))
  .then((code) => {
    process.exitCode = code
  })
  .catch((error) => {
    console.error(`optimize-images: ${error.message}`)
    process.exitCode = 1
  })
