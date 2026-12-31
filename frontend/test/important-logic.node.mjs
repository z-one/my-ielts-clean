// Run with: node --test test/important-logic.node.mjs
// Exercise the actual page script with lightweight Vue state stubs; no DOM coverage.
import { readFileSync } from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import { test } from 'node:test'

const source = readFileSync(new URL('../src/pages/vocabulary/important.vue', import.meta.url), 'utf8')
  .match(/<script setup>([\s\S]*?)<\/script>/)[1].replace(/^import .*$/gm, '')

function page(words = [], update = async () => ({}), authenticated = true) {
  let loads = 0
  const context = vm.createContext({
    ref: value => ({ value }), reactive: value => value,
    computed: get => ({ get value() { return get() } }),
    watch() {}, onMounted() {},
    localStorage: { getItem: () => null, setItem() {} },
    useAuthStore: () => ({ isAuthenticated: authenticated }),
    loadImportantVocabulary: async () => { loads++; return words },
    wordsAPI: { updateProgress: update }, console: { log() {}, error() {} },
  })
  vm.runInContext(source + `
this.page = {
    loadImportantWords, toggleShowSource, checkSpell, removeSingleWord,
    allImportantWords, filteredImportantWords, currentWords, currentPage,
    isHideMastered, isOnlyErrorProne, pendingSaves, loaded, loadError,
  }`, context)
  return { ...context.page, loads: () => loads }
}
const word = id => ({ id, chapterName: 'chapter', word: ['hello'], focusLevel: 2,
  spellValue: '', spellError: false, correctCount: 2, errorCount: 0, showSource: false })
async function drain(p) { await Promise.all([...p.pendingSaves.values()]) }

test('one load returns words and progress; filters and pagination still work', async () => {
  const words = Array.from({ length: 12 }, (_, i) => word(i + 1))
  words[0].correctCount = 10
  words[1].errorCount = 3
  const p = page(words)
  await p.loadImportantWords()
  assert.equal(p.loads(), 1)
  assert.equal(p.allImportantWords.value.length, 12)
  assert.equal(p.currentWords.value.length, 10)
  p.currentPage.value = 2
  assert.equal(p.currentWords.value.length, 2)
  p.isHideMastered.value = true
  assert.equal(p.filteredImportantWords.value.length, 11)
  p.isOnlyErrorProne.value = true
  assert.equal(p.filteredImportantWords.value.length, 1)
})

test('spelling, reveal, and clear only patch the changed word and fields', async () => {
  const calls = []
  const a = word(1), b = word(2)
  const p = page([a, b], async (id, payload) => calls.push({ id, ...payload }))
  await p.loadImportantWords()
  p.checkSpell(a, { value: 'HELLO' })
  await drain(p)
  assert.equal(a.correctCount, 3)
  assert.equal(a.spellError, false)
  p.checkSpell(a, { value: 'wrong' })
  await drain(p)
  assert.equal(a.errorCount, 1)
  assert.equal(a.spellError, true)
  p.toggleShowSource(a)
  await drain(p)
  assert.deepEqual(calls.at(-1), { id: 1, chapter_name: 'chapter', show_source: true })
  p.removeSingleWord(a)
  await drain(p)
  assert.deepEqual(calls.at(-1), { id: 1, chapter_name: 'chapter', spell_value: '', spell_error: false })
  assert.equal(a.focusLevel, 2)
  assert.equal(b.correctCount, 2)
  assert.ok(calls.every(call => call.id === 1 && !('focus_level' in call)))
})

test('same-word writes stay ordered while different words can save independently', async () => {
  const calls = [], releases = []
  const p = page([], (id, payload) => {
    calls.push({ id, ...payload })
    return new Promise(resolve => releases.push(resolve))
  })
  const a = word(1), b = word(2)
  p.toggleShowSource(a)
  p.toggleShowSource(a)
  p.toggleShowSource(b)
  await Promise.resolve()
  assert.deepEqual(calls.map(c => c.id), [1, 2])
  releases.shift()()
  await new Promise(resolve => setImmediate(resolve))
  assert.deepEqual(calls.map(c => c.id), [1, 2, 1])
  assert.equal(calls[2].show_source, false)
  for (const release of releases) release()
  await drain(p)
  assert.equal(p.pendingSaves.size, 0)
})

test('guest does not download the vocabulary', async () => {
  const p = page([], undefined, false)
  await p.loadImportantWords()
  assert.equal(p.loads(), 0)
  assert.equal(p.loaded.value, true)
})
