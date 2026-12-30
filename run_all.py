"""Run everything and write RESULTS.md. This is the one command that reproduces the results.

Run:  python run_all.py              about 10 to 25 minutes
      python run_all.py --steps 4 5  only some steps
      python run_all.py --summary    only rewrite RESULTS.md from the saved scores

Needs the dataset in the Data folder (see README.md). Uses the tuning weeks; the final test is not touched.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [("Make the clues", "Influencer_Intel", ["features.py"]),
         ("Train and test Influencer Intel", "Influencer_Intel", ["influencer_intel.py"]),
         ("Find where Influencer Intel fails", "Influencer_Intel", ["error_analysis.py"]),
         ("Test with only three earlier posts", "Influencer_Intel", ["three_posts.py"]),
         ("Test Trend Scout", "Trend_Scout", ["trend_scout.py"]),
         ("Check every creator, real and altered", "Campaign_Auditor", ["campaign_auditor.py", "prepare"]),
         ("Train and test Campaign Auditor", "Campaign_Auditor", ["campaign_auditor.py", "test"]),
         ("Test the spending plans", "Planner", ["backtest.py", "headset"]),
         ("Test the range of the whole plan", "Planner", ["range_test.py"]),
         ("Test the safe and bold plans", "Planner", ["style_test.py"]),
         ("Measure the drop for labelled ads", "Planner", ["sponsored.py"]),
         ("Save the agents' findings for the app", "Planner", ["findings.py"]),
         ("Make one plan and time it", "Planner", ["planner.py"])]


def read(*path):
    p = ROOT.joinpath(*path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def summary():
    i, t3 = read("Influencer_Intel", "tuning_results.json"), read("Influencer_Intel", "three_post_results.json")
    t, a = read("Trend_Scout", "trend_results.json"), read("Campaign_Auditor", "audit_results.json")
    p, s = read("Planner", "plan_results_headset.json"), read("Planner", "speed.json")
    w, ad = read("Planner", "range_results.json"), read("Planner", "sponsored_effect.json")
    y = read("Planner", "style_results.json")
    e = read("Influencer_Intel", "error_results.json")
    missing = [n for n, x in zip(("Influencer Intel", "three posts", "Trend Scout", "Campaign Auditor", "plans", "speed", "plan range", "labelled ads", "safe and bold plans", "error analysis"),
                                 (i, t3, t, a, p, s, w, ad, y, e)) if x is None]
    if missing:
        sys.exit("Scores missing for: " + ", ".join(missing) + ". Run python run_all.py first.")
    row = lambda *c: "| " + " | ".join(str(x) for x in c) + " |"
    yes = lambda x: "yes" if x else "no"
    cr = lambda n: f"{n / 1e7:.2f} crore"
    out = ["# Results on the tuning weeks", "",
           "Made by `run_all.py`. The final test has not been run, so these are not the final scores.", "",
           "## Influencer Intel", "", "Error against the usual-result baseline. Lower is better.", "",
           row("Test", "Posts", "Baseline", "Ours", "Clear win"), row(*["---"] * 5)]
    for name, x in (("Later posts", i["later posts, all clues"]), ("New creators (simulated)", i["new creators, all clues"]),
                    ("Later posts, title not known (used by the planner)", i["later posts, planner version"]),
                    ("New creators, only 3 earlier posts", t3["new creators, only 3 earlier posts"])):
        out.append(row(name, f"{x['posts']:,}", x["baseline"], x["model"], yes(x["clear_win"])))
    g = i["80% range"]
    out += ["", f"80% range: {g['inside_percent']}% of results inside, average width {g['width']}. "
                f"Baseline range: {g['baseline_inside_percent']}% inside, width {g['baseline_width']}.", "",
            "## Where Influencer Intel fails", "", "Later posts on the tuning weeks. Lower error is better.", ""]
    for name in ("How the post really did", "Posts in the last 28 days", "How jumpy the last 30 results were", "Creator size (price of a post)"):
        out += [row(name, "Posts", "Usual result", "Ours", "Share of all error", "Inside the 80% range"), row(*["---"] * 6)]
        out += [row(k, f"{v['posts']:,}", v["usual result"], v["ours"], f"{v['share of all error']}%", f"{v['inside the 80% range']}%") for k, v in e[name].items()] + [""]
    h, v = e["short answers"], e["How the post really did"]["viral (over 2.7 times usual)"]
    out += [f"- Viral posts are {v['share of posts']}% of posts and {v['share of all error']}% of the error. For {h['viral posts whose real result was above the range']}% of them the real result was above our range.",
            f"- When it says a post will do over 1.5 times the usual, it is right {h['of these, really were']}% of the time, against {h['hits among all posts']}% for posts in general. It finds {h['hits it called']}% of such posts.",
            f"- It beats the usual result for {h['of these, better than the usual result']} of {h['creators with 10 or more posts']} creators with 10 or more posts.",
            "- For posts that did about as usual it is worse than the baseline, which is close to right for them by definition.", "",
            "## Trend Scout", "", f"Topics: {t['topics']}. Hits among the top 10 picks, average of five dates.", "",
            row("Ours", "Last month's fastest", "Random"), row(*["---"] * 3),
            row(*(t["tuning average"][k] for k in ("trend_scout", "last_month_fastest", "random"))), "",
            "## Campaign Auditor", "", "Altered creators caught out of 10, average of 20 draws.", "",
            row("", "Total", "Spikes (of 3)", "Gaps (of 3)", "Swaps (of 4)"), row(*["---"] * 5)]
    for name, k in (("Ours", "campaign_auditor"), ("Biggest-jump rule", "biggest_jump_rule")):
        x = a["20 draws"][k]
        out.append(row(name, x["caught_of_10"], x["spikes_of_3"], x["gaps_of_3"], x["swaps_of_4"]))
    names = list(p["total views"])
    out += ["", "## Spending plan", "", "Gaming headset brief, Rs 10,00,000. Real views of the bought posts.", "",
            row("Date", *names), row(*["---"] * (len(names) + 1))]
    out += [row(d, *(cr(x[n]) for n in names)) for d, x in p["views by date"].items()]
    out += [row("**Total**", *(f"**{cr(p['total views'][n])}**" for n in names)), "",
            f"Dates where the real total fell inside the plan's 80% range: {p['dates inside the 80% range']}.", "",
            "**When 20% of eligible creators are altered** (money given to them earns zero):", "",
            row("Plan", "Total views", "Budget wasted"), row(*["---"] * 3)]
    x = p["20% of creators altered"]
    out += [row(n, cr(v), x["budget wasted on altered creators"][n]) for n, v in x["total views"].items()]
    c = ad["check on later ads"]
    out += ["", "## Range of the whole plan", "",
            f"{w['plans']} past plans: 8 dates at least 28 days apart, 3 briefs. An 80% range should be right about {.8 * w['plans']:.0f} times.", "",
            row("Range", "Real total inside", "Typical high divided by low"), row(*["---"] * 3),
            row("Ours", w["planner's 80% range, inside"], w["typical high divided by low"]["planner"]),
            row("Ours, width chosen without the tested date", w["width chosen without the tested date, inside"], ""),
            row("Before the width was corrected", w["raw simulation, inside"], w["typical high divided by low"]["raw simulation"]),
            row("Adding up each creator's low and high", w["adding up creator ranges, inside"], w["typical high divided by low"]["added up"]), "",
            "The width was chosen after seeing these plans, so the second row is the fairer number.", "",
            f"Added over the {w['plans']} plans, the expected views were {w['expected views of all plans divided by the real views']} times the real ones.", "",
            "## Safe, Balanced and Bold", "",
            f"Safe is the plan with the best bad case, Bold the one with the best great case. Checked on the same {y['plans']} past plans. "
            "If no clearly better plan is found, the choice stays the same as Balanced.", "",
            row("Choice", "Different from Balanced", "Promised bad case", "Promised great case", "Different plans that earned more real views"), row(*["---"] * 5)]
    for k in ("safe", "bold"):
        v = y[k]
        out.append(row(k.capitalize(), f"{v['different from balanced']} of {y['plans']}", f"{v['promised bad case against balanced']} times Balanced",
                       f"{v['promised great case against balanced']} times Balanced", f"{v['real views higher than balanced']} of {v['different from balanced']}"))
    out += ["", "So few plans differ that this shows how the choice behaves, not that one choice earns more.", "",
            "## Labelled ads", "",
            f"Labelled ads got {ad['times_normal']} times the views the planner expects for a normal Short (95% interval {ad['low']} to {ad['high']}; "
            f"{ad['ads']} ads, {ad['creators']} creators). On {c['ads']} later ads, using a drop learned earlier cut the error from "
            f"{c['error_without_the_drop']} to {c['error_with_the_drop']}. The app shows this as a warning; it does not change the plan or its score."]
    out += ["", "## Speed and cost of one plan", "", row("Measure", "Value"), row("---", "---")]
    out += [row(k.capitalize(), v) for k, v in s.items()]
    (ROOT / "RESULTS.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("Wrote RESULTS.md")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--steps", nargs="*", type=int)
    a.add_argument("--summary", action="store_true")
    a = a.parse_args()
    if not a.summary:
        if not (ROOT / "Data" / "shorts_combined.csv").exists():
            sys.exit("Data/shorts_combined.csv is missing. README.md explains how to build it.")
        start = time.time()
        for n, (name, folder, cmd) in enumerate(STEPS, 1):
            if a.steps and n not in a.steps:
                continue
            print(f"\n===== {n} of {len(STEPS)}: {name} =====", flush=True)
            t = time.time()
            if subprocess.run([sys.executable, *cmd], cwd=ROOT / folder,
                              env={**os.environ, "PYTHONUTF8": "1"}).returncode:
                sys.exit(f"Step {n} failed. Fix the error above, then run: python run_all.py --steps {' '.join(map(str, range(n, len(STEPS) + 1)))}")
            print(f"----- {time.time() - t:.0f} seconds", flush=True)
        print(f"\nTotal: {(time.time() - start) / 60:.1f} minutes")
    summary()
