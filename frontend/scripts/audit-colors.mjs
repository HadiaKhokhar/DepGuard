// Fails (exit code 1) if any colour outside black / white / gray is found.
// Checks: source files (js, jsx, css, html) and, if it exists, the compiled CSS in dist/.
// Run:  npm run audit:colors     (run "npm run build" first to include the compiled CSS)
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { extname, join } from 'node:path'

const ROOT = new URL('..', import.meta.url).pathname
const SOURCE_EXT = new Set(['.js', '.jsx', '.css', '.html'])
const FAMILIES = 'red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|zinc|stone'
const NAMES = 'red|orange|yellow|green|blue|purple|pink|cyan|magenta|teal|lime|indigo|violet|brown|gold|navy|maroon|crimson|coral|salmon|aqua|olive'

// The ONLY non-gray colours allowed (the theme's accent and status colours).
const ALLOWED = new Set(['2563eb', '1d4ed8', '3b82f6', '60a5fa', '16a34a', '4ade80', 'dc2626', 'f87171'])
function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) walk(path, out)
    else out.push(path)
  }
  return out
}

function lineOf(text, index) {
  return text.slice(0, index).split('\n').length
}

function snippet(text, index) {
  return text.slice(Math.max(0, index - 25), index + 45).replace(/\s+/g, ' ').trim()
}

function expandHex(hex) {
  const h = hex.length <= 4 ? [...hex].map((c) => c + c).join('') : hex
  return [h.slice(0, 2), h.slice(2, 4), h.slice(4, 6)]
}

function audit(file, text, compiled) {
  const found = []
  const add = (index, kind, why) => found.push({ file, line: lineOf(text, index), kind, why, context: snippet(text, index) })

  for (const m of text.matchAll(/(?<![\w&])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_-])/g)) {
    if (ALLOWED.has(m[1].toLowerCase())) continue
    const [r, g, b] = expandHex(m[1])
    if (r.toLowerCase() !== g.toLowerCase() || g.toLowerCase() !== b.toLowerCase()) add(m.index, 'hex', `#${m[1]} is not a gray`)
  }

  for (const m of text.matchAll(/rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)/g)) {
    const [r, g, b] = [m[1], m[2], m[3]].map(parseFloat)
    if (r !== g || g !== b) add(m.index, 'rgb', `${m[0]} is not a gray`)
  }
  for (const m of text.matchAll(/hsla?\(\s*[\d.]+(?:deg|turn|rad)?[\s,]+([\d.]+)%/g)) {
    if (parseFloat(m[1]) > 0) add(m.index, 'hsl', `${m[0]} has saturation`)
  }
  for (const m of text.matchAll(/oklch\(\s*[\d.]+%?\s+([\d.]+)/g)) {
    if (parseFloat(m[1]) > 0.02) add(m.index, 'oklch', `${m[0]} has chroma`)
  }
  if (!compiled) {
    const klass = new RegExp(`\\b(?:bg|text|border|ring|fill|stroke|from|to|via|outline|divide|shadow|accent|decoration|caret)-(?:${FAMILIES})-\\d{2,3}\\b`, 'g')
    for (const m of text.matchAll(klass)) add(m.index, 'tailwind', `"${m[0]}" is not part of the monochrome theme`)
    const named = new RegExp(`(?:color|fill|stroke|background(?:-?[cC]olor)?|border-?[cC]olor|stop-?[cC]olor)\\s*[:=]\\s*\\{?\\s*['"]?(${NAMES})\\b['"]?`, 'g')
    for (const m of text.matchAll(named)) add(m.index, 'named', `named colour "${m[1]}"`)
  }
  return found
}

const files = []
const src = join(ROOT, 'src')
if (existsSync(src)) for (const f of walk(src)) if (SOURCE_EXT.has(extname(f))) files.push({ f, compiled: false })
if (existsSync(join(ROOT, 'index.html'))) files.push({ f: join(ROOT, 'index.html'), compiled: false })
const dist = join(ROOT, 'dist', 'assets')
const hasDist = existsSync(dist)
if (hasDist) for (const f of walk(dist)) if (extname(f) === '.css') files.push({ f, compiled: true })

let violations = []
for (const { f, compiled } of files) violations = violations.concat(audit(f.replace(ROOT, ''), readFileSync(f, 'utf8'), compiled))

console.log(`Checked ${files.length} file(s)${hasDist ? ' (including compiled CSS)' : ' (no dist/ found: run "npm run build" to include compiled CSS)'}.`)
if (violations.length === 0) {
  console.log('PASS: no colours outside black, white and gray were found.')
} else {
  console.log(`FAIL: ${violations.length} colour problem(s):\n`)
  for (const v of violations) console.log(`  ${v.file}:${v.line} [${v.kind}] ${v.why}\n      ...${v.context}...`)
  process.exitCode = 1
}
