import { CheckIcon, ChevronDownIcon, ChevronsUpDownIcon, XIcon } from "lucide-react"
import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command"
import { Field, FieldDescription, FieldGroup, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Separator } from "@/components/ui/separator"
import { Slider } from "@/components/ui/slider"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { type Ask, type Brief, type Language, type Limits, type Options, type ReadBrief, readBrief } from "@/lib/api"
import { rupees } from "@/lib/format"
import { cn } from "@/lib/utils"

type Props = {
  options: Options
  ask: Ask
  own: Brief
  busy: boolean
  language: Language | null
  onCheck: () => void
  onRead: (r: ReadBrief) => void
  onOwn: (b: Brief) => void
  onSample: (id: string | null) => void
  onBudget: (n: number) => void
  onLimits: (l: Limits) => void
  onSubmitOwn: () => void
}

export function BriefPanel({ options, ask, own, busy, language, onCheck, onRead, onOwn, onSample, onBudget, onLimits, onSubmitOwn }: Props) {
  const [writing, setWriting] = useState(false)
  const sample = options.samples.find((s) => s.id === ask.brief.sample)

  return (
    <aside className="slip bg-background text-foreground lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto" aria-label="Campaign brief">
      <div className="flex flex-col gap-7 p-6 lg:p-7">
        <p className="text-xl font-bold [font-stretch:115%]">PaisaVasool</p>

        <FieldSet>
          <FieldLegend>What are you promoting?</FieldLegend>
          <div className="flex flex-col gap-1" role="radiogroup" aria-label="Campaign">
            {options.samples.map((s) => (
              <Choice key={s.id} on={!writing && ask.brief.sample === s.id} onClick={() => { setWriting(false); onSample(s.id) }}>{s.brand}</Choice>
            ))}
            <Choice on={writing} onClick={() => setWriting(true)}>Write your own brief</Choice>
          </div>
        </FieldSet>

        {writing ? (
          <OwnBrief language={language} onCheck={onCheck} onRead={onRead} options={options} own={own} busy={busy} onOwn={onOwn} onSubmit={onSubmitOwn} />
        ) : sample && (
          <dl className="grid grid-cols-[5.5rem_1fr] gap-y-1.5 text-[0.95rem]">
            <dt className="text-muted-foreground">Goal</dt><dd>{sample.goal}</dd>
            <dt className="text-muted-foreground">Audience</dt><dd>{sample.audience}</dd>
            <dt className="text-muted-foreground">Avoid</dt><dd>{sample.avoid_note}</dd>
          </dl>
        )}

        <Separator />
        <Budget value={ask.budget} onChange={onBudget} />
        <LimitsForm value={ask.limits} standard={options.limits} onChange={onLimits} />
      </div>
    </aside>
  )
}

function Choice({ on, ...props }: { on: boolean } & React.ComponentProps<"button">) {
  return (
    <button type="button" role="radio" aria-checked={on} {...props}
      className={cn("flex items-center justify-between rounded-md px-3 py-2 text-left transition-colors outline-none hover:bg-secondary focus-visible:ring-[3px] focus-visible:ring-ring",
        on && "bg-primary font-semibold text-primary-foreground hover:bg-primary")}>
      {props.children}
      {on && <CheckIcon className="size-4" aria-hidden />}
    </button>
  )
}

function Budget({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  const [text, setText] = useState(value.toLocaleString("en-IN"))
  useEffect(() => setText(value.toLocaleString("en-IN")), [value])
  const commit = () => {
    const n = Number(text.replace(/[^\d]/g, ""))
    if (n >= 5000 && n <= 100_000_000) onChange(n)
    else setText(value.toLocaleString("en-IN"))
  }
  return (
    <Field>
      <FieldLabel htmlFor="budget">Budget</FieldLabel>
      <div className="relative">
        <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-2xl font-semibold" aria-hidden>₹</span>
        <Input id="budget" inputMode="numeric" value={text} className="num h-13 pl-8 text-2xl font-semibold md:text-2xl"
          onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
      </div>
      <Slider aria-label="Budget" aria-valuetext={rupees(value)} min={100_000} max={2_500_000} step={50_000}
        value={[Math.min(Math.max(value, 100_000), 2_500_000)]} onValueChange={([n]) => onChange(n)} />
    </Field>
  )
}

function LimitsForm({ value, standard, onChange }: { value: Limits; standard: Limits; onChange: (l: Limits) => void }) {
  const rows: [keyof Limits, string, number, number, number, (n: number) => string][] = [
    ["min_creators", "Creators, at least", 1, 12, 1, String],
    ["max_big", "With 10 lakh+ followers, at most", 0, 6, 1, String],
    ["max_posts", "Posts from one creator, at most", 1, 3, 1, String],
    ["max_share", "Budget for one creator, at most", 0.1, 1, 0.05, (n) => `${Math.round(n * 100)}%`],
  ]
  const changed = rows.some(([k]) => value[k] !== standard[k])
  return (
    <Collapsible>
      <CollapsibleTrigger className="group flex w-full items-center justify-between rounded-md py-1 font-medium outline-none focus-visible:ring-[3px] focus-visible:ring-ring">
        <span>Spending limits{changed && <span className="font-normal text-primary"> (changed)</span>}</span>
        <ChevronDownIcon className="size-4 transition-transform group-data-[state=open]:rotate-180" aria-hidden />
      </CollapsibleTrigger>
      <CollapsibleContent>
        <FieldGroup className="gap-5 pt-4">
          {rows.map(([k, label, min, max, step, show]) => (
            <Field key={k} className="gap-2">
              <div className="flex justify-between gap-3 text-[0.95rem]"><span>{label}</span><span className="num font-semibold">{show(value[k])}</span></div>
              <Slider aria-label={label} aria-valuetext={show(value[k])} min={min} max={max} step={step} value={[value[k]]}
                onValueChange={([n]) => onChange({ ...value, [k]: Math.round(n * 100) / 100 })} />
            </Field>
          ))}
          {changed && <Button variant="outline" size="sm" className="bg-transparent" onClick={() => onChange(standard)}>Use the standard limits</Button>}
        </FieldGroup>
      </CollapsibleContent>
    </Collapsible>
  )
}

function OwnBrief({ language, onCheck, onRead, options, own, busy, onOwn, onSubmit }: Pick<Props, "language" | "onCheck" | "onRead"> & { options: Options; own: Brief; busy: boolean; onOwn: (b: Brief) => void; onSubmit: () => void }) {
  const set = (x: Partial<Brief>) => onOwn({ ...own, ...x })
  const ready = own.brand.trim() && own.categories.length > 0 && own.topics.length > 0
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (ready) onSubmit() }}>
      <FieldGroup className="gap-5">
        <Describe language={language} onCheck={onCheck} onRead={onRead} />
        <Field><FieldLabel htmlFor="brand">Product</FieldLabel>
          <Input id="brand" value={own.brand} placeholder="Trail running shoes" onChange={(e) => set({ brand: e.target.value })} /></Field>
        <Field><FieldLabel htmlFor="goal">Goal</FieldLabel>
          <Input id="goal" value={own.goal} placeholder="Launch awareness" onChange={(e) => set({ goal: e.target.value })} /></Field>
        <Field><FieldLabel htmlFor="audience">Audience</FieldLabel>
          <Input id="audience" value={own.audience} placeholder="Weekend runners" onChange={(e) => set({ audience: e.target.value })} />
          <FieldDescription>For your notes. The data has no audience details, so this does not change the plan.</FieldDescription></Field>
        <PickMany label="Channel categories" noun="category" plural="categories" all={options.categories} chosen={own.categories} onChange={(categories) => set({ categories })} />
        <PickMany label="Topics" noun="topic" plural="topics" all={options.topics} chosen={own.topics} onChange={(topics) => set({ topics })} />
        <Field><FieldLabel htmlFor="avoid">Words to avoid</FieldLabel>
          <Textarea id="avoid" rows={2} value={own.avoid} placeholder="injury, steroid" onChange={(e) => set({ avoid: e.target.value })} />
          <FieldDescription>Creators who often use these words in titles are left out.</FieldDescription></Field>
        <Button type="submit" size="lg" disabled={!ready || busy}>{busy && <Spinner data-icon="inline-start" />}Make the plan</Button>
      </FieldGroup>
    </form>
  )
}

/** The brief in everyday words. The language model fills in the form below, and the manager checks it. */
function Describe({ language, onCheck, onRead }: Pick<Props, "language" | "onCheck" | "onRead">) {
  const [text, setText] = useState("")
  const [reading, setReading] = useState(false)
  const [note, setNote] = useState("")
  const read = async () => {
    setReading(true); setNote("")
    try {
      const r = await readBrief(text.trim())
      onRead(r)
      const gaps = [!r.categories.length && "channel categories", !r.topics.length && "topics"].filter(Boolean)
      setNote(gaps.length ? `The form is filled in, but choose the ${gaps.join(" and ")} yourself.` : "The form is filled in. Check it, then make the plan.")
    } catch (e) { setNote((e as Error).message); onCheck() } finally { setReading(false) }
  }
  return (
    <Field>
      <FieldLabel htmlFor="describe">Describe the campaign</FieldLabel>
      <Textarea id="describe" rows={5} maxLength={2000} value={text} placeholder="We sell trail running shoes and want weekend runners to know about them. Budget 8 lakh, at least 5 creators. Avoid anything about injuries."
        onChange={(e) => setText(e.target.value)} />
      <Button type="button" variant="outline" className="bg-transparent" disabled={reading || text.trim().length < 10 || !language?.ready} onClick={read}>
        {reading && <Spinner data-icon="inline-start" />}{reading ? "Reading your brief" : "Fill in the form"}
      </Button>
      <FieldDescription aria-live="polite">{note || (language && !language.ready ? "The language model is off, so fill in the form yourself." : `${language?.online ? "Your words are sent to Groq, which runs the language model. " : ""}Or fill in the form yourself.`)}</FieldDescription>
    </Field>
  )
}

function PickMany({ label, noun, plural, all, chosen, onChange }: { label: string; noun: string; plural: string; all: string[]; chosen: string[]; onChange: (x: string[]) => void }) {
  const flip = (x: string) => onChange(chosen.includes(x) ? chosen.filter((y) => y !== x) : [...chosen, x])
  return (
    <Field>
      <FieldLabel>{label}</FieldLabel>
      <Popover>
        <PopoverTrigger asChild>
          <Button type="button" variant="outline" aria-label={`Choose ${plural}`} className="justify-between bg-transparent font-normal">
            {chosen.length ? `${chosen.length} ${chosen.length === 1 ? noun : plural} chosen` : `Choose ${plural}`}
            <ChevronsUpDownIcon data-icon="inline-end" aria-hidden />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-72 p-0" align="start">
          <Command>
            <CommandInput placeholder={`Search ${plural}`} />
            <CommandList>
              <CommandEmpty>Nothing matches. Try another word.</CommandEmpty>
              <CommandGroup>
                {all.map((x) => (
                  <CommandItem key={x} value={x} onSelect={() => flip(x)}>
                    <CheckIcon className={cn(!chosen.includes(x) && "invisible")} aria-hidden />{x}
                    {chosen.includes(x) && <span className="sr-only">(chosen)</span>}
                  </CommandItem>
                ))}
              </CommandGroup>
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
      {chosen.length > 0 && (
        <ul className="flex flex-wrap gap-1.5">
          {chosen.map((x) => (
            <li key={x}><button type="button" onClick={() => flip(x)} aria-label={`Remove ${x}`}
              className="flex items-center gap-1 rounded-sm bg-secondary px-2 py-1 text-sm outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring">{x}<XIcon className="size-3" aria-hidden /></button></li>
          ))}
        </ul>
      )}
    </Field>
  )
}
