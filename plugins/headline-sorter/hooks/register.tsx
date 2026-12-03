import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'
import type { EngineInterface as Dollar } from 'claude-code'

import type { Row, Sorted } from '../types'

const PANE = 'headline-sorter'
const draft = atom({ plugin: 'headline-sorter', key: 'draft' } as const, '', { shape: 'd1' })
const model = atom({ plugin: 'headline-sorter', key: 'model' } as const, 'haiku', { shape: 'm1' })
const empty: Sorted = { status: '', model: '', rows: [] }
const result = atom({ plugin: 'headline-sorter', key: 'result' } as const, empty, { shape: 'r1' })

// The session runs on Opus; these aliases are cheaper. Haiku is cheapest.
const OPTIONS = [
  { value: 'haiku', label: 'Haiku (הכי זול — מומלץ)' },
  { value: 'sonnet', label: 'Sonnet (זול מ-Opus)' },
]

type Done = { ok: true; model: string; rows: Row[] } | { ok: false; model: string; why: string }

const classifyLines = async ($: Dollar, m: string, lines: string[]): Promise<Done> => {
  const r = await $.model.complete({
    model: m,
    maxTokens: 2048,
    system: 'Classify each headline as "question" or "statement". Reply with JSON only: {"labels":["question"|"statement", ...]} in the same order.',
    prompt: lines.map((l, i) => `${i + 1}. ${l}`).join('\n'),
    schema: {
      type: 'object',
      additionalProperties: false,
      required: ['labels'],
      properties: { labels: { type: 'array', items: { type: 'string', enum: ['question', 'statement'] } } },
    },
  })
  if (!r.isAnswered) {
    return { ok: false, model: m, why: r.reason === 'api-error' ? `שגיאה ${r.status} — ייתכן שהמודל לא זמין אצלך` : r.reason }
  }
  try {
    const j = r.text.match(/\{[\s\S]*\}/)
    const labels: string[] = JSON.parse(j ? j[0] : r.text).labels ?? []
    return {
      ok: true,
      model: r.model ?? m,
      rows: lines.map((l, i) => ({ text: l, kind: labels[i] === 'question' ? 'שאלה' : labels[i] === 'statement' ? 'קביעה' : '?' })),
    }
  } catch {
    return { ok: false, model: r.model ?? m, why: 'תשובה לא קריאה' }
  }
}

export const register: Register = on => {
  // Chat routing: a prompt that only asks to sort headlines goes to the chosen cheap model.
  on('prompt.submit', async ($, e, next) => {
    if (e.command || e.isMeta) return next(e)
    let kind: string | undefined
    try {
      kind = await $.model.classify(e.text, ['sort-headlines-into-questions-and-statements', 'anything-else'], { model: 'haiku' })
    } catch {
      return next(e)
    }
    if (kind !== 'sort-headlines-into-questions-and-statements') {
      $.ui.status('ענה: המודל הרגיל של הסשן')
      return next(e)
    }
    const lines = e.text.split('\n').map(s => s.trim()).filter(s => s && !/מיין|sort/i.test(s))
    if (lines.length === 0) return next(e)
    const m = await read($, model)
    const d = await classifyLines($, m, lines)
    if (!d.ok) {
      $.ui.status(`הניתוב נכשל (${d.why}) — עובר למודל הרגיל`)
      return next(e)
    }
    await update($, result, () => ({ status: 'הושלם (מהצ׳אט)', model: d.model, rows: d.rows }))
    $.ui.status(`ענה: ${d.model}`)
    return { drop: `ענה: ${d.model}\n` + d.rows.map(r => `[${r.kind}] ${r.text}`).join('\n') }
  })

  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'headlines', description: 'פתח את מיין הכותרות' })
    void $.ui.open({ id: PANE, title: 'מיין כותרות' })
    return next(e)
  })

  on('command.run', { command: 'headlines' }, async $ => {
    await $.ui.open({ id: PANE, title: 'מיין כותרות' })
    return { text: 'נפתח.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Input, Select } = $.ui.resolve(e)
    const text = await read($, draft)
    const chosen = await read($, model)
    const res = await read($, result)

    const sort = async () => {
      const lines = (await read($, draft)).split('\n').map(s => s.trim()).filter(Boolean)
      if (lines.length === 0) return
      const m = await read($, model)
      await update($, result, () => ({ status: 'שולח…', model: '', rows: [] }))
      const d = await classifyLines($, m, lines)
      await update($, result, () => (d.ok ? { status: 'הושלם', model: d.model, rows: d.rows } : { status: d.why, model: d.model, rows: [] }))
    }

    return (
      <Box flexDirection="column" gap={1}>
        <Input
          key="headlines"
          label="הדבק כותרות (אחת בכל שורה)"
          rows={6}
          value={text}
          submitLabel="שמור"
          onInput={v => void update($, draft, () => v)}
          onSubmit={v => void update($, draft, () => v)}
        />
        <Select
          key="model"
          label="מודל זול יותר"
          options={OPTIONS}
          value={chosen}
          onSelect={v => void update($, model, () => v)}
        />
        <Button key="sort" onPress={() => void sort()}>מיין כותרות</Button>
        {res.status !== '' && <Text dimColor>{res.status}</Text>}
        {res.model !== '' && <Text bold>ענה: {res.model}</Text>}
        {res.rows.map(row => (
          <Text>[{row.kind}] {row.text}</Text>
        ))}
      </Box>
    )
  })
}
