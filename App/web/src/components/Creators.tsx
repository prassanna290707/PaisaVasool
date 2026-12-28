import { ChevronDownIcon, ExternalLinkIcon, TriangleAlertIcon } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import type { Creator, Plan } from "@/lib/api"
import { localise, rupees, sentence, views } from "@/lib/format"
import { cn } from "@/lib/utils"

const tints = ["bg-primary", "bg-primary/85", "bg-primary/70", "bg-primary/60", "bg-primary/50", "bg-primary/40"]

export function Creators({ plan, onRemove }: { plan: Plan; onRemove: (u: string) => void }) {
  const [open, setOpen] = useState<string | null>(null)
  const lo = Math.log(Math.max(1, Math.min(...plan.picks.map((c) => c.low)))) - 0.3
  const hi = Math.log(Math.max(...plan.picks.map((c) => c.high))) + 0.3
  const at = (n: number) => (100 * (Math.log(Math.max(n, 1)) - lo)) / (hi - lo)
  const show = (u: string) => {
    setOpen(u)
    requestAnimationFrame(() => document.getElementById(`c-${u}`)?.scrollIntoView({ block: "center", behavior: "smooth" }))
  }

  return (
    <section aria-labelledby="who" className="flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h2 id="who">Who gets the money</h2>
        <p className="max-w-[65ch] text-muted-foreground">Chosen from {plan.considered} creators who fit the brief and posted at least 3 Shorts in the last 28 days. Figures for each creator are for normal Shorts.</p>
      </div>

      <div className="flex h-14 gap-0.5 overflow-hidden rounded-lg">
        {plan.picks.map((c, i) => (
          <button key={c.username} type="button" onClick={() => show(c.username)} style={{ flexGrow: c.spend }} aria-label={`${c.username}, ${rupees(c.spend)}. Show reasons`}
            className={cn("min-w-1.5 basis-0 overflow-hidden px-2.5 text-left text-sm leading-tight text-primary-foreground outline-none hover:brightness-90 focus-visible:ring-[3px] focus-visible:ring-goal focus-visible:ring-inset",
              tints[Math.min(i, 5)], i > 1 && "text-foreground")}>
            {c.spend / plan.budget > 0.14 && <span className="hidden truncate font-semibold sm:block">{c.username}</span>}
            {c.spend / plan.budget > 0.07 && <span className="num block truncate">{Math.round((100 * c.spend) / plan.budget)}%</span>}
          </button>
        ))}
        {plan.budget > plan.spent && <div style={{ flexGrow: plan.budget - plan.spent }} className="basis-0 bg-muted" title="Not spent" />}
      </div>

      <ul className="flex flex-col">
        {plan.picks.map((c) => (
          <Row key={c.username} c={c} at={at} open={open === c.username} onOpen={(o) => setOpen(o ? c.username : null)} onRemove={() => onRemove(c.username)} />
        ))}
      </ul>
      <p className="text-sm text-muted-foreground">Bars show the likely range for one post (8 in 10 land inside) and the dot shows a typical post. All bars share one scale, where each step to the right multiplies the views.</p>
    </section>
  )
}

function Row({ c, at, open, onOpen, onRemove }: { c: Creator; at: (n: number) => number; open: boolean; onOpen: (o: boolean) => void; onRemove: () => void }) {
  return (
    <li id={`c-${c.username}`} className="border-t last:border-b">
      <Collapsible open={open} onOpenChange={onOpen}>
        <CollapsibleTrigger className="group grid w-full grid-cols-[1fr_auto] items-center gap-x-5 gap-y-3 py-4 text-left outline-none focus-visible:ring-[3px] focus-visible:ring-ring md:grid-cols-[minmax(9rem,1.3fr)_7.5rem_minmax(9rem,1.5fr)_1.25rem]">
          <span className="min-w-0">
            <span className="flex items-center gap-2 text-lg leading-snug font-semibold">
              <span className="truncate">{c.username}</span>
              {c.problem && <TriangleAlertIcon className="size-4 shrink-0 text-warning" aria-label="Needs checking" />}
            </span>
            <span className="block text-sm text-muted-foreground">{views(c.subscribers)} followers</span>
          </span>
          <span className="num text-right md:text-left">
            <span className="block text-lg leading-snug font-semibold">{rupees(c.spend)}</span>
            <span className="block text-sm text-muted-foreground">{c.posts} {c.posts === 1 ? "post" : "posts"}</span>
          </span>
          <span className="col-span-2 md:col-span-1">
            <span className="relative block h-3 rounded-full bg-muted">
              <span className="absolute inset-y-0 rounded-full bg-primary/45" style={{ left: `${at(c.low)}%`, width: `${at(c.high) - at(c.low)}%` }} />
              <span className="absolute top-1/2 size-3.5 -translate-1/2 rounded-full border-2 border-background bg-primary" style={{ left: `${at(c.typical)}%` }} />
            </span>
            <span className="num mt-1.5 block text-sm text-muted-foreground">{views(c.low)} to {views(c.high)} a post</span>
          </span>
          <ChevronDownIcon className="hidden size-5 text-muted-foreground transition-transform group-data-[state=open]:rotate-180 md:block" aria-hidden />
        </CollapsibleTrigger>
        <CollapsibleContent className="overflow-hidden data-[state=closed]:animate-collapsible-up data-[state=open]:animate-collapsible-down">
          <div className="flex flex-col gap-4 pb-6">
            <Reasons list={c.reasons} />
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={onRemove}>Remove from the plan</Button>
              <Button variant="ghost" size="sm" asChild><a href={c.url} target="_blank" rel="noreferrer">Open on YouTube<ExternalLinkIcon data-icon="inline-end" aria-hidden /></a></Button>
            </div>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </li>
  )
}

export function Reasons({ list }: { list: string[] }) {
  return (
    <dl className="grid gap-x-6 gap-y-2.5 rounded-lg bg-card p-4 sm:grid-cols-[9.5rem_1fr]">
      {list.map((r, i) => {
        const cut = r.indexOf(": "), who = r.slice(0, cut), again = i > 0 && list[i - 1].startsWith(who + ":")
        return (
          <div key={r} className="contents">
            <dt className={cn("font-semibold", again && "max-sm:hidden sm:invisible")}>{who}</dt>
            <dd className="max-w-[62ch] max-sm:-mt-2">{sentence(localise(r.slice(cut + 2)))}</dd>
          </div>
        )
      })}
    </dl>
  )
}
