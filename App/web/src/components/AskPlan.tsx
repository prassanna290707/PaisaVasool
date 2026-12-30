import { ChevronDownIcon, SendIcon, Undo2Icon } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { type Answer, type Ask, askPlan, type Change, type Cost, type Language, type Plan } from "@/lib/api"
import { localise } from "@/lib/format"

export type Turn = Answer & { question: string; before: Change }

type Props = {
  plan: Plan; ask: Ask; language: Language | null; turns: Turn[]
  onTurns: (t: Turn[]) => void; onChange: (c: Change) => void; onCheck: () => void; onCost: (c: Cost) => void
}

/** The manager types a question or a change in everyday words. */
export function AskPlan({ plan, ask, language, turns, onTurns, onChange, onCheck, onCost }: Props) {
  const [text, setText] = useState("")
  const [asked, setAsked] = useState("")
  const [error, setError] = useState("")
  const off = !!language && !language.ready
  const left = plan.left_out[0]?.username
  const ideas = [left && `Why not ${left}?`, "Cut the budget to ₹6,00,000", "How risky is this plan?"].filter((x): x is string => !!x)

  const send = async (message: string) => {
    if (message.trim().length < 2 || asked) return
    setAsked(message); setError(""); setText("")
    const last = turns.at(-1)
    try {
      const a = await askPlan(ask, message.trim(), last ? { question: last.question, answer: last.answer.slice(0, 1900) } : null)
      onCost(a)
      const { brief: _, ...before } = ask
      onTurns([...turns, { ...a, question: message.trim(), before }])
      if (a.change) onChange(a.change)
    } catch (e) { setError((e as Error).message); setText(message); onCheck() } finally { setAsked("") }
  }
  const undo = () => { onChange(turns.at(-1)!.before); onTurns(turns.slice(0, -1)) }

  return (
    <section aria-labelledby="ask" className="flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h2 id="ask">Ask about this plan, or change it</h2>
        <p className="max-w-[65ch] text-muted-foreground">Write the way you would to a colleague. The numbers in each answer come from the plan, and are checked before you see them.</p>
      </div>

      {(turns.length > 0 || asked) && (
        <ol className="flex flex-col gap-7" aria-live="polite">
          {turns.map((t, i) => (
            <li key={i} className="flex max-w-[72ch] flex-col gap-2">
              <p className="font-semibold">{t.question}</p>
              <p className="text-lg leading-relaxed">{localise(t.answer)}</p>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
                {t.change && i === turns.length - 1 && <Button variant="secondary" size="sm" onClick={undo} disabled={!!asked}><Undo2Icon data-icon="inline-start" aria-hidden />Undo this change</Button>}
                {t.facts.length > 0 && <Figures facts={t.facts} />}
                <span className="num">{t.seconds} seconds</span>
              </div>
              {!t.by_model && t.facts.length > 0 && <p className="text-sm text-muted-foreground">The language model's wording did not pass the number check, so these are the plain figures.</p>}
            </li>
          ))}
          {asked && <li className="flex flex-col gap-2"><p className="font-semibold">{asked}</p><p className="flex items-center gap-2 text-muted-foreground"><Spinner />Working on it</p></li>}
        </ol>
      )}

      <div className="flex flex-col gap-3">
        <form className="flex max-w-2xl gap-2" onSubmit={(e) => { e.preventDefault(); send(text) }}>
          <Input aria-label="Your question or change" value={text} maxLength={600} disabled={off} placeholder="Make it 8 lakh and use at least 6 creators" className="h-11 text-base md:text-base" onChange={(e) => setText(e.target.value)} />
          <Button type="submit" size="lg" className="h-11" disabled={off || !!asked || text.trim().length < 2}>{asked ? <Spinner data-icon="inline-start" /> : <SendIcon data-icon="inline-start" aria-hidden />}Send</Button>
        </form>
        {off ? (
          <div className="flex flex-wrap items-center gap-3 text-muted-foreground"><p className="max-w-[60ch]">{language!.problem} The rest of the page still works.</p><Button variant="outline" size="sm" onClick={onCheck}>Check again</Button></div>
        ) : (
          <div className="flex flex-wrap gap-2">{ideas.map((x) => <Button key={x} variant="secondary" size="sm" disabled={!!asked} onClick={() => send(x)}>{x}</Button>)}</div>
        )}
        {language?.online && !off && <p className="max-w-[65ch] text-sm text-muted-foreground">Your message and this plan's figures are sent to Groq, a service that runs open language models. Leave out anything private.</p>}
        {error && <p role="alert" className="text-destructive">{error}</p>}
      </div>
    </section>
  )
}

function Figures({ facts }: { facts: string[] }) {
  return (
    <Collapsible className="contents">
      <CollapsibleTrigger className="group flex items-center gap-1 rounded-sm underline underline-offset-4 outline-none focus-visible:ring-2 focus-visible:ring-ring">
        Figures used<ChevronDownIcon className="size-3.5 transition-transform group-data-[state=open]:rotate-180" aria-hidden />
      </CollapsibleTrigger>
      <CollapsibleContent className="order-last w-full">
        <ul className="flex list-disc flex-col gap-1 py-2 pl-5 text-[0.95rem]">{facts.map((f) => <li key={f}>{localise(f)}</li>)}</ul>
      </CollapsibleContent>
    </Collapsible>
  )
}
