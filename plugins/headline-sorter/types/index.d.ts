export type Row = { text: string; kind: string }
export type Sorted = { status: string; model: string; rows: Row[] }

declare module 'claude-code' {
  interface PluginState {
    'headline-sorter': {
      draft: Shaped<string>
      model: Shaped<string>
      result: Shaped<Sorted>
    }
  }
}
