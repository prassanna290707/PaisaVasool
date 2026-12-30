import { CheckIcon, DownloadIcon } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { approve, type Ask, type Plan } from "@/lib/api"
import { chance, rupees, views } from "@/lib/format"

function download(plan: Plan) {
  const q = (x: string | number) => `"${String(x).replaceAll('"', '""')}"`
  const rows = [["Creator", "Posts", "Amount (Rs)", "Expected views a post", "Low", "High", "Trust", "Reasons"],
    ...plan.picks.map((c) => ["'" + c.username, c.posts, c.spend, c.expected, c.low, c.high, c.trust, c.reasons.join(" | ")])]
  save("spending-plan.csv", "\ufeff" + rows.map((r) => r.map(q).join(",")).join("\r\n"), "text/csv")
}

function save(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  Object.assign(document.createElement("a"), { href: url, download: name }).click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function ApproveBar({ plan, ask, goal, busy, approved, onApproved, decisions }: { decisions: object[]; plan: Plan; ask: Ask; goal: number; busy: boolean; approved: string | null; onApproved: (by: string) => void }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState("")
  const [note, setNote] = useState("")
  const [saving, setSaving] = useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const r = await approve(ask, name.trim(), note.trim(), decisions)
      onApproved(name.trim()); setOpen(false)
      if (r.record) save(r.saved, JSON.stringify(r.record, null, 2), "application/json")
      toast.success("Plan approved", { description: r.record ? `The record was downloaded as ${r.saved}. This online copy does not keep it.` : `Saved as ${r.saved} in the approvals folder.` })
    } catch (x) { toast.error("Not approved", { description: (x as Error).message }) } finally { setSaving(false) }
  }
  return (
    <div className="sticky bottom-0 z-10 -mx-5 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-t bg-background px-5 py-3.5 sm:-mx-10 sm:px-10 xl:-mx-14 xl:px-14">
      <p className="num leading-snug">
        <strong className="font-semibold">{rupees(plan.spent)}</strong> for {plan.picks.length} creators
        <span className="block text-sm text-muted-foreground">
          {approved ? `Approved by ${approved}. No money has been sent.` : `${Math.round(100 * chance(plan.quantiles, goal))}% chance of passing ${views(goal)} views`}
        </span>
      </p>
      <div className="flex gap-2">
        <Button variant="outline" size="lg" onClick={() => download(plan)}><DownloadIcon data-icon="inline-start" aria-hidden /><span className="max-sm:sr-only">Download</span></Button>
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild><Button size="lg" disabled={busy || !!approved}><CheckIcon data-icon="inline-start" aria-hidden />{approved ? "Approved" : "Approve plan"}</Button></DialogTrigger>
          <DialogContent>
            <form onSubmit={submit} className="flex flex-col gap-6">
              <DialogHeader>
                <DialogTitle className="text-xl">Approve this plan?</DialogTitle>
                <DialogDescription className="text-base">{rupees(plan.spent)} for {plan.picks.map((c) => c.username).join(", ")}. This records your decision. It does not send money or contact anyone.</DialogDescription>
              </DialogHeader>
              <FieldGroup className="gap-5">
                <Field><FieldLabel htmlFor="by">Your name</FieldLabel><Input id="by" required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></Field>
                <Field><FieldLabel htmlFor="note">Note (optional)</FieldLabel><Textarea id="note" maxLength={500} rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
              </FieldGroup>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setOpen(false)}>Go back</Button>
                <Button type="submit" disabled={saving || !name.trim()}>{saving && <Spinner data-icon="inline-start" />}Approve plan</Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </div>
    </div>
  )
}
