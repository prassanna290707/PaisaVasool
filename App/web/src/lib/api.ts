export type Sample = { id: string; brand: string; goal: string; audience: string; avoid_note: string; topics: string[]; categories: string[] }
export type Limits = { min_creators: number; max_big: number; max_posts: number; max_share: number }
export type Track = { ours: number; most_followed: number; plain: number; dates: number } | null
export type AdEffect = { times_normal: number; low: number; high: number; creators: number; ads: number } | null
export type RangeProof = { plans: number; inside: number; left_out: number } | null
export type Options = { samples: Sample[]; topics: string[]; categories: string[]; limits: Limits; date: string; track: Track; sponsored: AdEffect; range: RangeProof }
export type Brief = { sample: string | null; brand: string; goal: string; audience: string; categories: string[]; topics: string[]; avoid: string }
export type Ask = { brief: Brief; budget: number; limits: Limits; banned: string[]; sponsored: boolean; style: Style }
export type Style = "safe" | "balanced" | "bold"
export type StyleCard = { id: Style; low: number; middle: number; high: number; spent: number; same: boolean }
export type Creator = {
  username: string; url: string; category: string; subscribers: number; price: number; posts: number; spend: number
  usual: number; expected: number; typical: number; low: number; high: number; trust: number; problem: string
  main_topic: string; fit: number; value_rank: number; reasons: string[]
}
export type View = "good" | "careful" | "block" | "no strong view"
export type Disagreement = { username: string; posts: number; changed_plan: boolean; settled: string; opinions: { agent: string; view: View; evidence: string }[] }
export type Plan = {
  brand: string; date: string; budget: number; spent: number; expected: number; low: number; high: number; middle: number
  close_matches: number | null; style: Style; styles: StyleCard[]; quantiles: number[]; fits: number; considered: number; seconds: number; language_model_cost: number
  picks: Creator[]; left_out: { username: string; expected: number; price: number; why: string; would_change_if: string }[]
  disagreements: Disagreement[]; creators: string[]
}
export type Why = Partial<Creator> & { status: "in" | "out" | "unfit" | "unknown"; username: string; why?: string; would_change_if?: string }

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal } : { signal })
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e
    throw new Error(["127.0.0.1", "localhost"].includes(location.hostname) ? "The app's server is not answering. Check that python app.py is still running, then try again."
      : "The app is not answering. Check your internet connection, then try again.")
  }
  if (r.ok) return r.json()
  const d = await r.json().catch(() => null)
  throw new Error(typeof d?.detail === "string" ? d.detail : "Those values could not be used. Check the budget and limits.")
}

export const getOptions = () => call<Options>("/api/options")
export const getPlan = (a: Ask, signal?: AbortSignal) => call<Plan>("/api/plan", a, signal)
export const getWhy = (a: Ask, creator: string) => call<Why>("/api/why", { ...a, creator })
export type Cost = { seconds: number; tokens: number }
export type Language = { ready: boolean; name: string; problem: string; online: boolean }
export type Change = Omit<Ask, "brief">
export type Answer = Cost & { answer: string; by_model: boolean; facts: string[]; change: Change | null }
export type Ruling = Cost & { username: string; decision: "buy" | "leave out" | "ask a person"; decided_by: string; reason: string; by_model: boolean }
export type ReadBrief = Cost & Omit<Brief, "sample"> & { budget: number | null; limits: Partial<Limits>; style: Style | null }

export const getLanguage = () => call<Language>("/api/language")
export const readBrief = (text: string) => call<ReadBrief>("/api/brief", { text })
export const askPlan = (a: Ask, message: string, last: { question: string; answer: string } | null) => call<Answer>("/api/ask", { ...a, message, last })
export const settle = (a: Ask, creator: string) => call<Ruling>("/api/settle", { ...a, creator })

export const approve = (a: Ask, approved_by: string, note: string, decisions: object[]) =>
  call<{ saved: string; approved_at: string; record: object | null }>("/api/approve", { ...a, approved_by, note, decisions })
