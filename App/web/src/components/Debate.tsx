import { CheckIcon, HandIcon, MinusIcon, OctagonXIcon } from "lucide-react"
import type { Disagreement, View } from "@/lib/api"
import { sentence } from "@/lib/format"
import { cn } from "@/lib/utils"

const look: Record<View, { word: string; Icon: typeof CheckIcon; tone: string }> = {
  good: { word: "Good", Icon: CheckIcon, tone: "bg-success-soft text-success" },
  careful: { word: "Careful", Icon: HandIcon, tone: "bg-warning-soft text-warning" },
  block: { word: "Block", Icon: OctagonXIcon, tone: "bg-danger-soft text-destructive" },
  "no strong view": { word: "No strong view", Icon: MinusIcon, tone: "bg-muted text-muted-foreground" },
}

export function Debate({ items }: { items: Disagreement[] }) {
  const list = [...items].sort((a, b) => Number(b.changed_plan) - Number(a.changed_plan) || b.posts - a.posts)
  return (
    <section aria-labelledby="debate" className="flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h2 id="debate">Where the agents disagreed</h2>
        <p className="max-w-[65ch] text-muted-foreground">
          {list.length ? "Each agent judges every creator from its own numbers. These are the creators they could not agree on, and how the planner settled it."
            : "Nowhere this time. No creator got a good word from one agent and a warning from another."}
        </p>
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
            <p className="max-w-[72ch]"><strong className="font-semibold">Settled:</strong> {d.settled}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}
