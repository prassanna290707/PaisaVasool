import { CheckIcon, HandIcon, MinusIcon, OctagonXIcon } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Spinner } from "@/components/ui/spinner"
import { type Ask, type Disagreement, type Ruling, settle, type View } from "@/lib/api"
import { sentence } from "@/lib/format"
import { cn } from "@/lib/utils"

const look: Record<View, { word: string; Icon: typeof CheckIcon; tone: string }> = {
  good: { word: "Good", Icon: CheckIcon, tone: "bg-success-soft text-success" },
  careful: { word: "Careful", Icon: HandIcon, tone: "bg-warning-soft text-warning" },
  block: { word: "Block", Icon: OctagonXIcon, tone: "bg-danger-soft text-destructive" },
  "no strong view": { word: "No strong view", Icon: MinusIcon, tone: "bg-muted text-muted-foreground" },
}

const verdict = { buy: "Buy", "leave out": "Leave out", "ask a person": "Ask a person first" }
const keyOf = (d: Disagreement) => `${d.username}|${d.posts > 0}|${d.opinions.map((o) => o.evidence).join()}`

type Props = {
  items: Disagreement[]; ask: Ask; ready: boolean; rulings: Record<string, Ruling>
  onRuling: (key: string, r: Ruling) => void; onRemove: (u: string) => void; onCheck: () => void
}

export function Debate({ items, ask, ready, rulings, onRuling, onRemove, onCheck }: Props) {
  const [now, setNow] = useState("")
  const [error, setError] = useState("")
  const list = [...items].sort((a, b) => Number(b.changed_plan) - Number(a.changed_plan) || b.posts - a.posts)
  const waiting = list.filter((d) => !rulings[keyOf(d)])
  const decide = async () => {
    setError("")
    try { for (const d of waiting) { setNow(d.username); onRuling(keyOf(d), await settle(ask, d.username)) } }
    catch (e) { setError((e as Error).message); onCheck() } finally { setNow("") }
  }
  return (
    <section aria-labelledby="debate" className="flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h2 id="debate">Where the agents disagreed</h2>
        <p className="max-w-[65ch] text-muted-foreground">
          {list.length ? "Each agent judges every creator from its own numbers. These are the creators they could not agree on. The planner settles each one by calculation. The language model can then weigh the findings and give its own decision."
            : "Nowhere this time. No creator got a good word from one agent and a warning from another."}
        </p>
        {waiting.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button variant="outline" onClick={decide} disabled={!ready || !!now}>{now && <Spinner data-icon="inline-start" />}{now ? `Weighing ${now}` : "Weigh the findings"}</Button>
            {!ready && <span className="text-sm text-muted-foreground">The language model is off.</span>}
          </div>
        )}
        {error && <p role="alert" className="mt-2 text-destructive">{error}</p>}
      </div>
      <ul className="flex flex-col gap-10">
        {list.map((d) => (
          <li key={d.username} className="flex flex-col gap-3">
            <h3 className="text-lg">{d.username} <span className="font-normal text-muted-foreground">{d.posts ? `bought, ${d.posts} ${d.posts === 1 ? "post" : "posts"}` : "not bought"}</span></h3>
            <div className="grid gap-0.5 overflow-hidden rounded-lg md:grid-cols-3">
              {d.opinions.map((o) => {
                const { word, Icon, tone } = look[o.view]
                return (
                  <div key={o.agent} className={cn("flex flex-col gap-1 p-4", tone)}>
                    <p className="flex items-center gap-1.5 text-lg leading-tight font-bold"><Icon className="size-4.5" aria-hidden />{word}</p>
                    <p className="text-sm font-semibold">{o.agent}</p>
                    <p className="text-[0.95rem] leading-snug text-foreground">{sentence(o.evidence)}</p>
                  </div>
                )
              })}
            </div>
            <p className="max-w-[72ch]"><strong className="font-semibold">By calculation:</strong> {d.settled}</p>
            <Decision r={rulings[keyOf(d)]} bought={d.posts > 0} onRemove={() => onRemove(d.username)} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Decision({ r, bought, onRemove }: { r?: Ruling; bought: boolean; onRemove: () => void }) {
  if (!r) return null
  return (
    <div className="flex max-w-[72ch] flex-col items-start gap-2" aria-live="polite">
      <p><strong className="font-semibold">{r.by_model ? "Language model's decision" : "Decision by the fixed rule"}: {verdict[r.decision]}.</strong> {r.by_model ? `${sentence(r.reason)} Decided by ${r.decided_by}.` : "The language model's reason did not pass the number check, so the planner's rule was used."}</p>
      {bought && r.decision !== "buy" && <Button variant="secondary" size="sm" onClick={onRemove}>Take them out of the plan</Button>}
    </div>
  )
}
