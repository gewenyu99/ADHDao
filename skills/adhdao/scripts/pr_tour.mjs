import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import { tmpdir } from 'node:os'
import { delimiter, dirname, join } from 'node:path'
import { pathToFileURL } from 'node:url'

const hash = data => createHash('sha256').update(data).digest('hex')
const read = file => fs.readFileSync(file, 'utf8')
const nonempty = value => typeof value === 'string' && value.trim().length > 0

async function renderer() {
  const bin = process.env.PRTOUR || (process.env.PATH || '').split(delimiter)
    .filter(Boolean).map(dir => join(dir, 'prtour')).find(fs.existsSync)
  assert(bin, 'Set PRTOUR to a local prtour executable')
  const cli = fs.realpathSync(bin)
  const root = dirname(dirname(cli))
  const pkg = JSON.parse(read(join(root, 'package.json')))
  assert(pkg.name === 'prtour', 'Expected the prtour package')
  const patchModule = join(root, 'src/patch.mjs')
  const { splitPatch } = fs.existsSync(patchModule) ? await import(pathToFileURL(patchModule)) : {}
  assert(typeof splitPatch === 'function', 'Unsupported prtour: src/patch.mjs must export splitPatch')
  return { cli, splitPatch }
}

function validate(patch, tour, splitPatch) {
  assert(tour.sha256 === hash(patch), 'Stale or missing diff.patch sha256')
  assert(Array.isArray(tour.chapters) && Array.isArray(tour.notes), 'Expected chapters and notes arrays')
  assert(!tour.parts && !tour.hidden?.length && !tour.skipped, 'No stacks or hidden files')
  assert(!tour.number || Number.isSafeInteger(tour.number), 'Expected numeric PR number')
  for (const section of [tour, ...tour.chapters]) {
    assert(!section.images?.length && !section.mermaid, 'Offline tours exclude media and Mermaid')
    for (const node of section.diagram?.nodes ?? [])
      assert(node.chapter == null || Number.isSafeInteger(node.chapter), 'Invalid diagram chapter')
  }
  const text = new TextDecoder('utf8', { fatal: true }).decode(patch)
  assert(text.startsWith('diff --git '), 'Expected a unified git diff')
  const files = splitPatch(text)
  const paths = files.map(f => f.path)
  assert(new Set(paths).size === paths.length, 'Duplicate patch path')
  assert.deepEqual(tour.chapters.flatMap(c => c.files).sort(), paths.sort(),
    'List each full file once using literal paths')

  const missing = new Set()
  for (const file of files) {
    assert(!file.binary && file.hunks.length, 'Manual review required for ' + file.path)
    for (const h of file.hunks) {
      let old = h.oldStart, next = h.newStart
      for (const row of h.text.replace(/\n$/, '').split('\n').slice(1)) {
        if (row.startsWith('-')) missing.add(file.path + ':old:' + old++)
        else if (row.startsWith('+')) missing.add(file.path + ':new:' + next++)
        else if (row.startsWith(' ')) { old++; next++ }
        else assert(row.startsWith('\\ No newline'), 'Malformed hunk')
      }
      const [, a = '1', b = '1'] = h.header.match(/^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@/)
      assert(old - h.oldStart === +a && next - h.newStart === +b, 'Truncated hunk in ' + file.path)
    }
  }
  const count = missing.size
  assert(count > 0, 'No changed lines')
  for (const note of tour.notes) {
    const { file, side, line, end, checked, body } = note
    assert(nonempty(body) && nonempty(checked), 'Every note needs body and checked evidence')
    assert(nonempty(file) && ['old', 'new'].includes(side), 'Expected file and old/new side')
    assert(Number.isSafeInteger(line) && Number.isSafeInteger(end) && line > 0 && end >= line, 'Invalid range')
    for (let i = line; i <= end; i++) {
      const key = file + ':' + side + ':' + i
      assert(missing.delete(key), 'Unchanged or repeated line ' + key)
    }
  }
  assert(!missing.size, 'Uncovered line ' + missing.values().next().value)
  return count
}

function run(dir, render, { cli, splitPatch }) {
  const patch = fs.readFileSync(join(dir, 'diff.patch'))
  const tour = JSON.parse(read(join(dir, 'tour.json')))
  const count = validate(patch, tour, splitPatch)
  for (const n of tour.notes)
    n.title = [n.side + ' ' + n.line + (n.end === n.line ? '' : '–' + n.end), n.title].filter(Boolean).join(' · ')

  const stage = fs.mkdtempSync(join(dir, '.prtour-'))
  try {
    fs.writeFileSync(join(stage, 'diff.patch'), patch)
    fs.writeFileSync(join(stage, 'tour.json'), JSON.stringify(tour,
      (key, value) => ['checked', 'icon', 'url', 'images'].includes(key) ? undefined : value))
    const invoke = cmd => execFileSync(process.execPath, [cli, cmd, stage], { encoding: 'utf8' })
    const report = invoke('check').trim()
    assert(report.endsWith('0 hidden files, 0 partial; review ' + count + '/' + count + ' lines'), report)
    if (render) {
      invoke('render')
      const file = join(stage, 'index.html')
      const policy = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"
      const html = read(file).replace(/<link\b[^>]*>/gi, '')
        .replace('<head>', '<head><meta http-equiv="Content-Security-Policy" content="' + policy + '">')
        .replace('<meta name="prtour-id" content="', '<meta name="prtour-id" content="' + tour.sha256 + ':')
      assert(html.includes('name="prtour-id" content="' + tour.sha256 + ':'), 'Missing revision key')
      assert(html.includes(policy) && !/<script[^>]*\bsrc=|<link\b/i.test(html), 'Unexpected HTML resources')
      fs.writeFileSync(file, html)
      fs.renameSync(file, join(dir, 'index.html'))
    }
    console.log(report)
  } finally { fs.rmSync(stage, { recursive: true, force: true }) }
}

function selfTest(tool) {
  const dir = fs.mkdtempSync(join(tmpdir(), 'tour test-'))
  try {
    const patch = 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1,2 +1,3 @@\n a\n-b\n+B\n+\n' +
      'diff --git a/ünïcode.md b/ünïcode.md\ndeleted file mode 100644\n--- a/ünïcode.md\n+++ /dev/null\n@@ -1 +0,0 @@\n-y\n'
    const note = (file, side, line, end) => ({ file, side, line, end, checked: 'private evidence', body: 'Read the patch.' })
    const notes = [note('x', 'old', 2, 2), note('x', 'new', 2, 3), note('ünïcode.md', 'old', 1, 1)]
    const tour = { sha256: hash(patch), chapters: [{ title: 'Edit', files: ['x', 'ünïcode.md'] }], notes }
    fs.writeFileSync(join(dir, 'diff.patch'), patch)
    const test = changes => {
      fs.writeFileSync(join(dir, 'tour.json'), JSON.stringify({ ...tour, ...changes }))
      run(dir, !changes, tool)
    }
    test()
    const html = read(join(dir, 'index.html'))
    assert(html.includes('prtour-id" content="' + tour.sha256 + ':'))
    assert.match(html, /new 2–3/)
    assert.doesNotMatch(html, /private evidence|fonts\.google|<link\b/)
    assert.throws(() => test({ sha256: '' }), /sha256/)
    assert.throws(() => test({ notes: notes.slice(1) }), /Uncovered/)
    assert.throws(() => test({ notes: [{ ...notes[0], checked: ' ' }] }), /evidence/)
    assert.throws(() => test({ hidden: [{}] }), /hidden/)
    assert.throws(() => test({ chapters: [{ files: ['x'] }] }), /literal paths/)
    console.log('Self-test passed')
  } finally { fs.rmSync(dir, { recursive: true, force: true }) }
}

try {
  const [, , cmd, dir] = process.argv
  if (cmd === 'self-test') selfTest(await renderer())
  else if (['check', 'render'].includes(cmd) && dir) run(dir, cmd === 'render', await renderer())
  else throw Error('Usage: node pr_tour.mjs check DIR | render DIR | self-test')
} catch (error) {
  console.error(error.stdout || error.message)
  process.exitCode = 1
}
