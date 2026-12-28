import { SearchIcon } from "lucide-react"
import { useState } from "react"
import { Reasons } from "@/components/Creators"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Field, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { type Ask, getWhy, type Plan, type Why } from "@/lib/api"
import { rupees, sentence, views } from "@/lib/format"

export function LeftOut({ plan, ask, onAllow }: { plan: Plan; ask: Ask; onAllow: (u: string) => void }) {
  return (
    <section aria-labelledby="left-out" className="flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h2 id="left-out">Strong creators left out</h2>
        <p className="max-w-[65ch] text-muted-foreground">The best ones that did not make it, and what new information would bring them in.</p>
      </div>
      {ask.banned.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span>You removed:</span>
          {ask.banned.map((u) => <Button key={u} variant="secondary" size="sm" onClick={() => onAllow(u)}>{u}<span className="font-normal">Allow again</span></Button>)}
        </div>
      )}
      <Table className="text-base">
        <TableHeader><TableRow><TableHead className="pl-0">Creator</TableHead><TableHead>Price a post</TableHead><TableHead>Why not</TableHead><TableHead className="pr-0">Would join if</TableHead></TableRow></TableHeader>
        <TableBody>
          {plan.left_out.map((x) => (
            <TableRow key={x.username} className="hover:bg-transparent [&_td]:align-top">
              <TableCell className="py-3 pl-0 font-semibold">{x.username}<span className="num block text-sm font-normal text-muted-foreground">{views(x.expected)} views expected</span></TableCell>
              <TableCell className="num py-3">{rupees(x.price)}</TableCell>
              <TableCell className="min-w-60 py-3 whitespace-normal">{sentence(x.why)}</TableCell>
              <TableCell className="min-w-48 py-3 pr-0 whitespace-normal">{sentence(x.would_change_if)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <AskCreator plan={plan} ask={ask} />
    </section>
  )
}

function AskCreator({ plan, ask }: { plan: Plan; ask: Ask }) {
  const [name, setName] = useState("")
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState<Why | null>(null)
  const [error, setError] = useState("")
  const go = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) return
    setBusy(true); setError("")
    try { setAnswer(await getWhy(ask, name)) } catch (x) { setAnswer(null); setError((x as Error).message) } finally { setBusy(false) }
  }
  return (
    <div className="flex flex-col gap-4 rounded-xl bg-card p-5 sm:p-6">
      <form onSubmit={go}>
        <Field className="max-w-lg">
          <FieldLabel htmlFor="who-else" className="text-lg font-semibold">Why not another creator?</FieldLabel>
          <div className="flex gap-2">
            <Input id="who-else" list="known" value={name} placeholder="@LinusTechTips" autoComplete="off" className="bg-background" onChange={(e) => setName(e.target.value)} />
            <datalist id="known">{plan.creators.map((u) => <option key={u} value={u} />)}</datalist>
            <Button type="submit" disabled={busy || !name.trim()}>{busy ? <Spinner data-icon="inline-start" /> : <SearchIcon data-icon="inline-start" aria-hidden />}Ask</Button>
          </div>
        </Field>
      </form>
      <div aria-live="polite" className="flex flex-col gap-3 empty:hidden">
        {error && <Alert variant="destructive"><AlertTitle>No answer</AlertTitle><AlertDescription>{error}</AlertDescription></Alert>}
        {answer && (
          <>
            <p className="max-w-[70ch] text-lg">
              <strong>{answer.username}</strong>{" "}
              {answer.status === "in" ? `is in the plan with ${answer.posts} ${answer.posts === 1 ? "post" : "posts"}.` : `is not in the plan: ${sentence(answer.why ?? "").replace(/^./, (c) => c.toLowerCase())}`}
              {answer.would_change_if && ` They would join if ${answer.would_change_if}.`}
            </p>
            {answer.reasons && <div className="[&_dl]:bg-background"><Reasons list={answer.reasons} /></div>}
          </>
        )}
      </div>
    </div>
  )
}
