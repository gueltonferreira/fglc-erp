/**
 * Protecção contra regressões: nenhum ficheiro de UI deve formatar área de lote
 * directamente com template `${...} m²` quando existem helpers centralizados.
 */
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

const ROOT = join(process.cwd(), 'src')
const ALLOWED_DIRECT_AREA = new Set([
  'lib/lot-utils.ts',
  'lib/lot-utils.test.ts',
  'lib/lot-display-regression.test.ts',
  'pages/LotsPage.tsx', // formulário de entrada manual
])

function walk(dir: string, acc: string[] = []): string[] {
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry)
    const rel = full.slice(ROOT.length + 1)
    if (statSync(full).isDirectory()) {
      if (entry === 'node_modules') continue
      walk(full, acc)
      continue
    }
    if (/\.(tsx|ts)$/.test(entry)) acc.push(rel)
  }
  return acc
}

describe('lot display regression guard', () => {
  it('UI components do not hardcode lot area as `${lot.area} m²`', () => {
    const offenders: string[] = []

    for (const file of walk(ROOT)) {
      if (ALLOWED_DIRECT_AREA.has(file)) continue
      const content = readFileSync(join(ROOT, file), 'utf8')
      if (/\$\{[^}]*\.area[^}]*\}\s*m²/.test(content)) {
        offenders.push(file)
      }
      if (/`\$\{[^}]*area[^}]*\}\s*m²`/.test(content)) {
        offenders.push(file)
      }
    }

    expect(offenders, `Use formatLotArea/formatLotDimensions from @/lib/lot-utils:\n${offenders.join('\n')}`).toEqual([])
  })
})
