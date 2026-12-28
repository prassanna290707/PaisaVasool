const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 })

export const rupees = (n: number) => `₹${inr.format(n)}`

/** 5.49 crore, 35.9 lakh or 43,200 */
export function views(n: number) {
  if (n >= 9_950_000) return `${(n / 1e7).toFixed(2)} crore`
  if (n >= 99_500) return `${(n / 1e5).toFixed(1)} lakh`
  return inr.format(n >= 1000 ? Math.round(n / 100) * 100 : n)
}

/** Reasons come from Python as "Rs 300,000". Show them the Indian way. */
export const localise = (s: string) => s.replace(/Rs (\d[\d,]*\d)/g, (_, d: string) => rupees(Number(d.replaceAll(",", ""))))

export const sentence = (s: string) => s.charAt(0).toUpperCase() + s.slice(1) + (/[.!?]$/.test(s) ? "" : ".")

/** Chance that the plan passes a goal, read off 201 evenly spaced quantiles of the simulated totals. */
export function chance(quantiles: number[], goal: number) {
  const n = quantiles.length - 1
  if (goal <= quantiles[0]) return 1
  if (goal >= quantiles[n]) return 0
  const i = quantiles.findIndex((q) => q >= goal)
  const a = quantiles[i - 1], b = quantiles[i]
  return 1 - (i - 1 + (b > a ? (goal - a) / (b - a) : 0)) / n
}

/** A round number people would actually pick as a target. */
export function roundGoal(n: number) {
  const step = 10 ** Math.floor(Math.log10(Math.max(n, 10))) / 2
  return Math.max(step, Math.round(n / step) * step)
}
