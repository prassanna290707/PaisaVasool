import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { Toaster } from "sonner"
import { ApproveBar } from "@/components/ApproveBar"
import { AskPlan, type Turn } from "@/components/AskPlan"
import { BriefPanel } from "@/components/BriefPanel"
import { Creators } from "@/components/Creators"
import { Debate } from "@/components/Debate"
import { LeftOut } from "@/components/LeftOut"
import { Outcome } from "@/components/Outcome"
import { RiskChoice } from "@/components/RiskChoice"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { type Ask, type Brief, type Cost, getLanguage, getOptions, getPlan, type Language, type Options, type Plan, type Ruling } from "@/lib/api"
import { roundGoal, views } from "@/lib/format"
import { cn } from "@/lib/utils"

const blank: Brief = { sample: null, brand: "", goal: "", audience: "", categories: [], topics: [], avoid: "" }

export default function App() {
  const [options, setOptions] = useState<Options | null>(null)
  const [ask, setAsk] = useState<Ask | null>(null)
  const [own, setOwn] = useState<Brief>(blank)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [goal, setGoal] = useState<number | null>(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState("")
  const [approved, setApproved] = useState<string | null>(null)
  const [round, setRound] = useState(0)
  const [ad, setAd] = useState(false)
  const [language, setLanguage] = useState<Language | null>(null)
  const [turns, setTurns] = useState<Turn[]>([])
  const [rulings, setRulings] = useState<Record<string, Ruling>>({})
  const [used, setUsed] = useState<Cost>({ seconds: 0, tokens: 0 })
  const shown = useRef("")
  const check = useCallback(() => getLanguage().then(setLanguage).catch((e) => setLanguage({ ready: false, name: "", problem: e.message, online: false })), [])
  const spend = useCallback((c: Cost) => setUsed((u) => ({ seconds: u.seconds + c.seconds, tokens: u.tokens + c.tokens })), [])
  useEffect(() => { check() }, [check])

  useEffect(() => {
    getOptions().then((o) => {
      setOptions(o)
      setAsk((a) => a ?? { brief: { ...blank, sample: "headset" }, budget: 1_000_000, limits: o.limits, banned: [], sponsored: false, style: "balanced" })
      setError("")
    }).catch((e) => { setError(e.message); setBusy(false) })
  }, [round])

  useEffect(() => {
    if (!ask) return
    const stop = new AbortController()
    setBusy(true); setApproved(null)
    const wait = setTimeout(() => {
      getPlan(ask, stop.signal).then((p) => {
        const brief = JSON.stringify(ask.brief)
        if (shown.current !== brief) { setGoal(roundGoal(p.quantiles[60])); shown.current = brief }
        setPlan(p); setError(""); setBusy(false)
      }).catch((e) => { if (e.name !== "AbortError") { setError(e.message); setBusy(false) } })
    }, 250)
    return () => { clearTimeout(wait); stop.abort() }
  }, [ask])

  const change = useCallback((x: Partial<Ask>) => setAsk((a) => a && { ...a, ...x }), [])
  const startBrief = (brief: Brief) => { setTurns([]); setRulings({}); setUsed({ seconds: 0, tokens: 0 }); change({ brief, banned: [] }) }
  const newBrief = !!plan && !!ask && shown.current !== JSON.stringify(ask.brief)

  const effect = ad ? (options?.sponsored ?? null) : null
  const view = useMemo(() => (plan && effect ? asAd(plan, effect.times_normal) : plan), [plan, effect])

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[21rem_minmax(0,1fr)]">
      {options && ask ? (
        <BriefPanel options={options} ask={ask} own={own} busy={busy} onOwn={setOwn}
          language={language} onCheck={check} onSample={(id) => startBrief({ ...blank, sample: id })} onSubmitOwn={() => startBrief({ ...own })}
          onRead={(r) => { setOwn({ ...own, brand: r.brand, goal: r.goal, audience: r.audience, categories: r.categories, topics: r.topics, avoid: r.avoid }); change({ ...(r.budget ? { budget: r.budget } : {}), ...(r.style ? { style: r.style } : {}), limits: { ...ask.limits, ...r.limits } }) }}
          onBudget={(budget) => change({ budget })} onLimits={(limits) => change({ limits })} />
      ) : <div className="slip bg-background" />}

      <main className="flex min-w-0 flex-col px-5 pt-8 sm:px-10 lg:pt-12 xl:px-14" aria-busy={busy}>
        <div className="flex w-full max-w-5xl flex-col gap-16 pb-16">
          {error && (
            <Alert variant="destructive">
              <AlertTitle>{plan ? "The plan was not changed" : "No plan yet"}</AlertTitle>
              <AlertDescription>
                <p>{error}</p>
                <Button variant="outline" size="sm" className="mt-2" onClick={() => (options ? change({}) : setRound((n) => n + 1))}>Try again</Button>
              </AlertDescription>
            </Alert>
          )}
          {!plan || !view || (busy && newBrief) ? busy && <Waiting /> : ask && goal !== null && (
            <div className={cn("flex flex-col gap-16 transition-opacity", busy && "opacity-55")}>
              <Outcome plan={view} goal={goal} onGoal={setGoal} ad={ad} effect={options!.sponsored} onAd={(x) => { setAd(x); setApproved(null) }}>
                <RiskChoice items={view.styles} value={ask.style} onChange={(style) => change({ style })} />
              </Outcome>
              <AskPlan plan={plan} ask={{ ...ask, sponsored: ad }} language={language} turns={turns} onTurns={setTurns} onCheck={check} onCost={spend}
                onChange={(c) => { setAd(c.sponsored); change({ budget: c.budget, limits: c.limits, banned: c.banned, style: c.style }) }} />
              <Creators key={plan.brand} plan={plan} onRemove={(u) => change({ banned: [...ask.banned, u] })} />
              <Debate items={plan.disagreements} ask={ask} ready={!!language?.ready} rulings={rulings} onCheck={check}
                onRuling={(k, r) => { setRulings((x) => ({ ...x, [k]: r })); spend(r) }} onRemove={(u) => change({ banned: [...ask.banned, u] })} />
              <LeftOut plan={plan} ask={ask} onAllow={(u) => change({ banned: ask.banned.filter((x) => x !== u) })} />
              <Honest plan={plan} options={options!} used={used} online={!!language?.online} />
            </div>
          )}
        </div>
        {view && ask && goal !== null && !(busy && newBrief) && (
          <div className="sticky bottom-0 mt-auto"><ApproveBar plan={view} ask={{ ...ask, sponsored: ad }} goal={goal} busy={busy || !!error} decisions={Object.values(rulings).map((r) => ({ ...r, in_the_approved_plan: view.picks.some((c) => c.username === r.username) }))} approved={approved} onApproved={setApproved} /></div>
        )}
      </main>
      <Toaster position="top-right" toastOptions={{ className: "font-sans!" }} />
    </div>
  )
}

/** The same plan if every post is a labelled ad. The creators stay the same, because one average applies to all. */
function asAd(p: Plan, times: number): Plan {
  const x = (n: number) => Math.round(n * times)
  return { ...p, expected: x(p.expected), low: x(p.low), high: x(p.high), middle: x(p.middle), quantiles: p.quantiles.map(x),
    styles: p.styles.map((s) => ({ ...s, low: x(s.low), middle: x(s.middle), high: x(s.high) })) }
}

function Waiting() {
  return (
    <div className="flex flex-col gap-10" role="status">
      <div className="flex flex-col gap-3">
        <p className="headline flex max-w-[24ch] items-center gap-4"><Spinner className="size-8 shrink-0 text-primary" />The agents are studying creators</p>
        <p className="max-w-[60ch] text-lg text-muted-foreground">A plan takes a few seconds. Changing the budget or limits is just as quick.</p>
      </div>
      <Skeleton className="h-72 rounded-xl" />
      <div className="flex flex-col gap-3">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-16" />)}</div>
    </div>
  )
}

function Honest({ plan, options, used, online }: { plan: Plan; options: Options; used: Cost; online: boolean }) {
  const t = options.track, day = new Date(plan.date).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" })
  return (
    <section aria-labelledby="honest" className="flex flex-col gap-3 text-muted-foreground">
      <h2 id="honest" className="text-xl text-foreground">How far to trust this</h2>
      <p className="max-w-[72ch]">
        This is a recommendation, and a person must approve it. Past posts suggest what may work; they do not prove what will. The plan uses YouTube Shorts
        published before {day}, and prices from the challenge's rate card, not market rates.
      </p>
      {t && (
        <p className="max-w-[72ch]">
          On {t.dates} past dates with a ₹10,00,000 gaming headset brief, this planner's picks earned {views(t.ours)} real views. Buying the most-followed
          creators earned {views(t.most_followed)}, and the same planner without its agents earned {views(t.plain)}. A few very large creators drive most of that.
        </p>
      )}
      {options.range && (
        <p className="max-w-[72ch]">
          The likely range should be right 8 times in 10. On {options.range.plans} past plans, the real total fell inside it {options.range.inside} times.
          Its width was corrected using those plans; when each date was tested without its own help, it was right {options.range.left_out} times.
        </p>
      )}
      <p>This plan took {plan.seconds < 0.1 ? "under 0.1" : plan.seconds} seconds to calculate. {used.tokens
        ? <>The language model has read and written {used.tokens.toLocaleString("en-IN")} word pieces for it in {Math.round(used.seconds)} seconds. That cost ₹0, because {online ? "it is an open model on a free plan" : "it runs on our own computer"}.</>
        : "The language model has not been used for it yet."}</p>
    </section>
  )
}
