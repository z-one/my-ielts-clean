import { chaptersAPI, vocabularyAPI, wordsAPI } from '../api'
import fallbackVocabulary from '../pages/vocabulary/vocabulary'

const CHAPTER_CACHE_KEY = 'vocabulary_chapter_details_cache_v1'
const CHAPTER_CACHE_VERSION = 1
const CHAPTER_CACHE_TTL = 7 * 24 * 60 * 60 * 1000

// 章节词汇缓存
const CHAPTER_WORDS_CACHE_KEY = 'vocabulary_chapter_words_cache_v1'
const CHAPTER_WORDS_CACHE_VERSION = 1
const CHAPTER_WORDS_CACHE_TTL = 30 * 60 * 1000 // 30分钟

const CUSTOM_CHAPTER_NAME = '23 - 自添加生词'

export function normalizeBackendWord(item) {
  return {
    id: item.id,
    spellError: false,
    spellValue: '',
    showSource: false,
    correctCount: 0,
    errorCount: 0,
    focusLevel: 0,
    word: Array.isArray(item.word) && item.word.length ? item.word : [item.word],
    pos: item.pos || '',
    meaning: item.meaning || '',
    example: item.example || '',
    extra: item.extra || '',
    label: item.group_name || '',
    chapterName: item.chapter_name,
    source: item.source,
    metadata: item.metadata || '',
  }
}

export function buildVocabularyFromBackend(words, chapterDetails = []) {
  const detailMap = new Map(chapterDetails.map(item => [item.chapter_name, item]))
  const vocabulary = {}
  const groupIndexes = new Map()

  for (const rawWord of words) {
    const word = normalizeBackendWord(rawWord)
    const chapterName = word.chapterName
    const detail = detailMap.get(chapterName)

    if (!vocabulary[chapterName]) {
      vocabulary[chapterName] = {
        label: detail?.label || chapterName,
        audio: detail?.audio || '',
        groupCount: 0,
        wordCount: 0,
        words: [],
      }
      groupIndexes.set(chapterName, new Map())
    }

    const groupName = rawWord.group_name || `${chapterName} 默认组`
    const chapterGroups = groupIndexes.get(chapterName)
    let groupIndex = chapterGroups.get(groupName)

    if (groupIndex === undefined) {
      groupIndex = vocabulary[chapterName].words.length
      chapterGroups.set(groupName, groupIndex)
      const group = []
      group.label = groupName
      vocabulary[chapterName].words.push(group)
    }

    vocabulary[chapterName].words[groupIndex].push(word)
    vocabulary[chapterName].wordCount += 1
  }

  for (const chapter of Object.values(vocabulary))
    chapter.groupCount = chapter.words.length

  return vocabulary
}

function isAuthenticated() {
  return !!localStorage.getItem('access_token')
}

function readChapterCache() {
  try {
    const rawCache = localStorage.getItem(CHAPTER_CACHE_KEY)
    if (!rawCache)
      return null

    const cache = JSON.parse(rawCache)
    if (
      cache.version !== CHAPTER_CACHE_VERSION
      || !Array.isArray(cache.data)
      || Date.now() - cache.savedAt > CHAPTER_CACHE_TTL
    ) {
      localStorage.removeItem(CHAPTER_CACHE_KEY)
      return null
    }

    return cache.data
  }
  catch (error) {
    console.warn('读取章节缓存失败，已忽略缓存:', error)
    localStorage.removeItem(CHAPTER_CACHE_KEY)
    return null
  }
}

function writeChapterCache(data) {
  try {
    localStorage.setItem(CHAPTER_CACHE_KEY, JSON.stringify({
      version: CHAPTER_CACHE_VERSION,
      savedAt: Date.now(),
      data,
    }))
  }
  catch (error) {
    console.warn('写入章节缓存失败，已忽略:', error)
  }
}

export function clearVocabularyChapterCache() {
  localStorage.removeItem(CHAPTER_CACHE_KEY)
}

// ========== 章节词汇缓存 ==========

function readChapterWordsCache(chapterName) {
  try {
    const rawCache = localStorage.getItem(CHAPTER_WORDS_CACHE_KEY)
    if (!rawCache)
      return null

    const cache = JSON.parse(rawCache)
    if (
      cache.version !== CHAPTER_WORDS_CACHE_VERSION
      || !cache.data
      || !cache.data[chapterName]
      || Date.now() - cache.savedAt > CHAPTER_WORDS_CACHE_TTL
    ) {
      return null
    }

    return cache.data[chapterName]
  }
  catch (error) {
    console.warn('读取章节词汇缓存失败:', error)
    return null
  }
}

function writeChapterWordsCache(chapterName, words) {
  try {
    const rawCache = localStorage.getItem(CHAPTER_WORDS_CACHE_KEY)
    let cache = { version: CHAPTER_WORDS_CACHE_VERSION, savedAt: Date.now(), data: {} }

    if (rawCache) {
      try {
        const existing = JSON.parse(rawCache)
        if (existing.version === CHAPTER_WORDS_CACHE_VERSION) {
          cache = existing
          cache.savedAt = Date.now()
        }
      }
      catch {
        // ignore
      }
    }

    cache.data[chapterName] = words
    localStorage.setItem(CHAPTER_WORDS_CACHE_KEY, JSON.stringify(cache))
  }
  catch (error) {
    console.warn('写入章节词汇缓存失败:', error)
  }
}

export function clearChapterWordsCache(chapterName = null) {
  if (chapterName) {
    // 只清除指定章节
    try {
      const rawCache = localStorage.getItem(CHAPTER_WORDS_CACHE_KEY)
      if (rawCache) {
        const cache = JSON.parse(rawCache)
        if (cache.data && cache.data[chapterName]) {
          delete cache.data[chapterName]
          localStorage.setItem(CHAPTER_WORDS_CACHE_KEY, JSON.stringify(cache))
        }
      }
    }
    catch {
      localStorage.removeItem(CHAPTER_WORDS_CACHE_KEY)
    }
  }
  else {
    // 清除全部
    localStorage.removeItem(CHAPTER_WORDS_CACHE_KEY)
  }
}

// ========== 按章节加载词汇 ==========

export async function loadChapterWords(chapterName, chapterDetails = []) {
  if (!chapterName)
    throw new Error('chapterName is required before loading vocabulary words')

  // 1. 检查缓存
  // Fetch fresh contents so administrator maintenance is visible after reload.

  // 2. 从后端加载
  const words = await vocabularyAPI.getWords({ chapterName })
  const normalized = words.map(normalizeBackendWord)

  // 3. 按组组织
  const detailMap = new Map(chapterDetails.map(item => [item.chapter_name, item]))
  const detail = detailMap.get(chapterName)

  const groupIndexes = new Map()
  const groups = []

  for (const rawWord of normalized) {
    const groupName = rawWord.label || `${chapterName} 默认组`
    let groupIndex = groupIndexes.get(groupName)

    if (groupIndex === undefined) {
      groupIndex = groups.length
      groupIndexes.set(groupName, groupIndex)
      const group = []
      group.label = groupName
      groups.push(group)
    }

    groups[groupIndex].push(rawWord)
  }

  const result = {
    label: detail?.label || chapterName,
    audio: detail?.audio || '',
    groupCount: groups.length,
    wordCount: normalized.length,
    words: groups,
  }

  // 4. 写入缓存
  writeChapterWordsCache(chapterName, result)

  return result
}

export async function loadChapterDetailsWithCache() {
  // Directory counts can change through the management console.

  const chapterDetails = await vocabularyAPI.getChapterDetails()
  writeChapterCache(chapterDetails)
  return chapterDetails
}

function normalizeWordProgress(progress) {
  return {
    spellValue: progress.spell_value || '',
    spellError: progress.spell_error || false,
    correctCount: progress.correct_count || 0,
    errorCount: progress.error_count || 0,
    showSource: progress.show_source || false,
    focusLevel: progress.focus_level ?? 0,
  }
}

export function applyVocabularyProgress(vocabulary, wordProgressList = []) {
  const progressMap = new Map(wordProgressList.map(progress => [progress.word_id, normalizeWordProgress(progress)]))

  for (const chapter of Object.values(vocabulary)) {
    for (const group of chapter.words || []) {
      for (const word of group) {
        const progress = progressMap.get(word.id)
        if (progress)
          Object.assign(word, progress)
      }
    }
  }

  return vocabulary
}

export function buildChapterStatusMap(progressList = []) {
  return progressList.reduce((result, item) => {
    result[item.chapter_name] = item.status
    return result
  }, {})
}

export async function loadBackendVocabulary({ includeProgress = isAuthenticated(), chapterName = null } = {}) {
  try {
    const chapterDetails = await loadChapterDetailsWithCache()

    // 按章节加载词汇
    const chapterNames = chapterName
      ? [chapterName]
      : chapterDetails.map(ch => ch.chapter_name)

    if (chapterNames.length === 0) {
      return {
        vocabulary: {},
        chapterStatus: {},
        fromFallback: false,
      }
    }

    const wordsArrays = await Promise.all(
      chapterNames.map(name => vocabularyAPI.getWords({ chapterName: name })),
    )
    const words = wordsArrays.flat()

    let chapterProgress = []
    let wordProgress = []

    if (includeProgress) {
      const progressArrays = await Promise.all(
        chapterNames.map(name => wordsAPI.getAllProgress(name)),
      )
      wordProgress = progressArrays.flat()

      chapterProgress = await chaptersAPI.getAllProgress()
    }

    const vocabulary = applyVocabularyProgress(buildVocabularyFromBackend(words, chapterDetails), wordProgress)
    const chapterStatus = buildChapterStatusMap(chapterProgress)

    for (const detail of chapterDetails) {
      if (vocabulary[detail.chapter_name])
        vocabulary[detail.chapter_name].status = chapterStatus[detail.chapter_name]
    }

    return {
      vocabulary,
      chapterStatus,
      fromFallback: false,
    }
  }
  catch (error) {
    console.error('加载后端词库失败，使用静态词库兜底:', error)
    return {
      vocabulary: structuredClone(fallbackVocabulary),
      chapterStatus: {},
      fromFallback: true,
    }
  }
}

export async function searchBackendVocabulary(query) {
  const words = await vocabularyAPI.search(query)
  return words.map(normalizeBackendWord)
}

// ========== 仅加载章节列表（不加载词汇） ==========

export async function loadChapterList() {
  const chapterDetails = await loadChapterDetailsWithCache()
  return chapterDetails.map(ch => ch.chapter_name)
}

export async function createBackendCustomWords({ words, pos, meaning, example }) {
  const created = []
  const existing = []
  const groupName = `自定义组 ${new Date().toISOString().slice(0, 10)}`

  for (const word of words) {
    let result
    try {
      result = await vocabularyAPI.createCustomWord({
      chapter_name: CUSTOM_CHAPTER_NAME,
      group_name: groupName,
      word: [word],
      word_variants: [word],
      pos,
      meaning,
      example: example || '',
      extra: '',
      metadata: JSON.stringify({ source: 'frontend-custom-word' }),
      })
    }
    catch (error) {
      if (created.length || existing.length)
        return { created, existing, error: error.message }
      throw error
    }
    const normalized = normalizeBackendWord(result.word || result)
    if (result.already_exists)
      existing.push(normalized)
    else
      created.push(normalized)
  }

  return { created, existing }
}

export { CUSTOM_CHAPTER_NAME }

// 重点词和进度一次返回，不经过全量词库、目录或内容缓存。
export async function loadImportantVocabulary() {
  const words = await vocabularyAPI.getImportantWords()
  return words.map(item => ({ ...normalizeBackendWord(item), ...normalizeWordProgress(item) }))
}
