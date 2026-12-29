import type { Style, StyleCard } from "@/lib/api"
import { views } from "@/lib/format"
import { cn } from "@/lib/utils"

const words: Record<Style, { name: string; what: string; same: string }> = {
  safe: { name: "Safe", what: "Best result if things go badly", same: "Same plan as Balanced. No plan found does better on a bad day." },
  balanced: { name: "Balanced", what: "Most views on average", same: "" },
  bold: { name: "Bold", what: "Best result if things go well", same: "Same plan as Balanced. No plan found does better on a great day." },
}

/** Three plans on one scale. The bar is the likely range, the notch is the middle result. */
export function RiskChoice({ items, value, onChange }: { items: StyleCard[]; value: Style; onChange: (s: Style) => void }) {
  const top = Math.max(...items.map((s) => s.high)) * 1.02
  const at = (n: number) => `${(100 * n) / top}%`
  return (
    <fieldset className="flex flex-col gap-4">
      <legend className="mb-4 text-xl font-semibold">How much risk do you want to take?</legend>
      <div className="grid gap-3 md:grid-cols-3">
        {items.map((s) => {
          const on = s.id === value, w = words[s.id]
          return (
            <label key={s.id} className={cn("flex cursor-pointer flex-col gap-3 rounded-lg border-2 p-4 transition-colors has-focus-visible:ring-[3px] has-focus-visible:ring-ring",
              on ? "border-primary bg-card" : "border-border hover:border-input")}>
              <span className="flex items-start gap-2.5">
                <input type="radio" name="risk" value={s.id} checked={on} onChange={() => onChange(s.id)} className="mt-1.5 size-4 shrink-0 accent-primary outline-none" />
                <span><span className="block text-lg leading-tight font-semibold">{w.name}</span><span className="text-[0.95rem] text-muted-foreground">{w.what}</span></span>
              </span>
              <span className="relative block h-3 rounded-sm bg-secondary" aria-hidden>
                <span className={cn("absolute inset-y-0 rounded-sm", on ? "bg-primary" : "bg-primary/45")} style={{ left: at(s.low), width: at(s.high - s.low) }} />
                <span className="absolute -inset-y-1 w-0.5 bg-foreground" style={{ left: at(s.middle) }} />
              </span>
              <span className="num grid grid-cols-[1fr_auto] gap-x-3 text-[0.95rem]">
                <span className="text-muted-foreground">Bad case</span><span className="text-right font-semibold">{views(s.low)}</span>
                <span className="text-muted-foreground">Middle result</span><span className="text-right font-semibold">{views(s.middle)}</span>
                <span className="text-muted-foreground">Great case</span><span className="text-right font-semibold">{views(s.high)}</span>
              </span>
              {s.same && <span className="text-sm text-muted-foreground">{w.same}</span>}
            </label>
          )
        })}
      </div>
      <p className="text-[0.95rem] text-muted-foreground">1 in 10 simulated campaigns did worse than the bad case, and 1 in 10 did better than the great case.</p>
    </fieldset>
  )
}
