import NumberFlow from "@number-flow/react"
import { useMemo } from "react"
import { Area, AreaChart, ReferenceArea, ReferenceLine, ResponsiveContainer, XAxis } from "recharts"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import type { AdEffect, Plan } from "@/lib/api"
import { chance, rupees, views } from "@/lib/format"

/** How often each total came up in the 40,000 simulated runs, rebuilt from their quantiles. */
function shape(q: number[], top: number) {
  const bins = 72, w = top / bins
  const share = (a: number, b: number) => chance(q, a) - chance(q, b)
  const raw = Array.from({ length: bins }, (_, i) => share(i * w, (i + 1) * w))
  const at = (i: number) => raw[Math.min(Math.max(i, 0), bins - 1)]
  const smooth = raw.map((_, i) => (at(i - 3) + 2 * at(i - 2) + 3 * at(i - 1) + 4 * at(i) + 3 * at(i + 1) + 2 * at(i + 2) + at(i + 3)) / 16)
  return [{ x: 0, y: 0 }, ...smooth.map((y, i) => ({ x: (i + 0.5) * w, y })), { x: top, y: smooth[bins - 1] }]
}

type Props = { plan: Plan; goal: number; onGoal: (n: number) => void; ad: boolean; effect: AdEffect; onAd: (x: boolean) => void; children?: React.ReactNode }

export function Outcome({ plan, goal, onGoal, ad, effect, onAd, children }: Props) {
  const fewer = (x: number) => Math.round(100 * (1 - x))
  const top = useMemo(() => Math.max(plan.quantiles[188], goal * 1.02), [plan, goal])
  const data = useMemo(() => shape(plan.quantiles, top), [plan, top])
  const p = Math.round(100 * chance(plan.quantiles, goal))
  const step = 10 ** Math.max(3, Math.floor(Math.log10(plan.quantiles[188])) - 2)
  const cut = `${Math.min(100, (100 * goal) / top)}%`
  const crore = plan.expected >= 9_950_000

  return (
    <section aria-labelledby="outcome" className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <h1 id="outcome" className="headline max-w-[21ch]">
          <span className="whitespace-nowrap">₹<NumberFlow value={plan.spent} locales="en-IN" /></span> buys about{" "}
          <span className="whitespace-nowrap">
            <NumberFlow value={plan.expected / (crore ? 1e7 : 1e5)} locales="en-IN" format={{ minimumFractionDigits: crore ? 2 : 1, maximumFractionDigits: crore ? 2 : 1 }} />
            {crore ? " crore" : " lakh"} views
          </span>
        </h1>
        <p className="max-w-[62ch] text-lg text-muted-foreground">
          {plan.brand}: most likely it lands between {views(plan.low)} and {views(plan.high)}: 8 of every 10 simulated campaigns did.
          {plan.budget - plan.spent > 0 && ` ${rupees(plan.budget - plan.spent)} of the budget is left over.`}
        </p>
        {plan.close_matches !== null && (
          <p className="max-w-[62ch] rounded-md bg-warning-soft px-4 py-3 text-warning">
            {plan.close_matches === 0 ? "No creator in our data closely matches" : plan.close_matches === 1 ? "Only 1 creator in our data closely matches" : `Only ${plan.close_matches} creators in our data closely match`} this
            brief, so the plan also considers others in the same channel categories. Check that each one suits your product.
          </p>
        )}
      </div>

      {children}

      <div className="rounded-xl bg-card px-4 pt-6 pb-7 sm:px-7">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <p className="num text-5xl leading-none font-bold [font-stretch:112%]" aria-live="polite"><NumberFlow value={p} suffix="%" /></p>
          <p className="text-lg">chance of passing <strong className="num font-bold underline decoration-goal decoration-[3px] underline-offset-4">{views(goal)}</strong> views</p>
        </div>
        <div className="relative mt-4 h-44" aria-hidden>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
              <defs>
                <linearGradient id="won" x1="0" x2="1" y1="0" y2="0">
                  <stop offset={cut} stopColor="var(--primary)" stopOpacity={0.2} />
                  <stop offset={cut} stopColor="var(--primary)" stopOpacity={0.92} />
                </linearGradient>
              </defs>
              <XAxis dataKey="x" type="number" domain={[0, top]} hide />
              <ReferenceArea x1={plan.low} x2={Math.min(plan.high, top)} fill="var(--primary)" fillOpacity={0.07} />
              <Area dataKey="y" type="monotone" stroke="none" fill="url(#won)" fillOpacity={1} isAnimationActive={false} />
              <ReferenceLine x={goal} stroke="var(--goal)" strokeWidth={4} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <Slider aria-label="Views goal" aria-valuetext={`${views(goal)} views, ${p}% chance`} min={step} max={Math.round(plan.quantiles[188] / step) * step} step={step}
          value={[Math.min(goal, plan.quantiles[188])]} onValueChange={([n]) => onGoal(n)}
          className="-mt-1 [&_[data-slot=slider-range]]:bg-transparent [&_[data-slot=slider-thumb]]:size-6 [&_[data-slot=slider-thumb]]:border-[5px] [&_[data-slot=slider-thumb]]:border-goal" />
        <div className="num mt-2 flex justify-between text-sm text-muted-foreground"><span>0</span><span>{views(top)} views</span></div>
        <p className="mt-3 max-w-[70ch] text-[0.95rem] text-muted-foreground">
          Drag the marker to your goal. The dark area is every simulated campaign that passed it. The tinted band is the likely range.
        </p>
        {effect && (
          <div className="mt-6 flex items-start gap-3 border-t pt-5">
            <Switch id="ad" checked={ad} onCheckedChange={onAd} className="mt-1" aria-describedby="ad-note" />
            <div>
              <label htmlFor="ad" className="cursor-pointer text-lg font-semibold">These posts will be labelled as ads</label>
              <p id="ad-note" className="max-w-[66ch] text-[0.95rem] text-muted-foreground">
                {ad ? `The figures above are now cut by ${fewer(effect.times_normal)}%.` : "The figures above are for a creator's normal Shorts."} In our data, labelled ads
                got about {fewer(effect.times_normal)}% fewer views than expected, and the true drop is probably between {fewer(effect.high)}% and {fewer(effect.low)}%.
                That comes from {effect.ads} ads by {effect.creators} creators. It does not change who is picked.
              </p>
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
