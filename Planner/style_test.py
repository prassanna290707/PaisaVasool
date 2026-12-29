"""Do the safe and bold plans behave as their names say?

Run:  python style_test.py        Makes: style_results.json (about two minutes)

The same 24 past plans as range_test.py. Models for 2025 dates are trained on earlier posts only.
"""
import json
import numpy as np
import pandas as pd
from agents import BRIEFS, HERE, ROOT, Agents
from influencer_intel import INFO, POST_ONLY
from planner import Planner
from range_test import DATES, model_before


def main():
    ag = Agents()
    pl, final = Planner(ag), ag.intel
    f = pd.read_pickle(ROOT / "Influencer_Intel" / "features.pkl")
    f = f[(f.split != "final_test") & ~f.unseen_creator & ~f.old_view_count].copy()
    f["topics"] = f.topics.astype("category")
    clues = [c for c in f.columns if c not in INFO and c not in POST_ONLY]
    rows = []
    for date in DATES:
        ag.intel = final if date >= "2026-01-09" else model_before(f, date, clues)
        for name, brief in BRIEFS.items():
            r = ag.report(date, ag.who_fits(brief, date))
            s = pl.styles(r) if len(r) >= 4 else None
            for style, p in (s or {}).items():
                real = sum(sum(ag.next_views(c, date)[:k]) for c, k in p["picks"].posts.items())
                rows.append(dict(date=date, brief=name, style=style, real=int(real), bad=int(p["low"]), typical=int(np.median(p["total"])),
                                 great=int(p["high"]), same=bool(p["table"].posts.equals(s["balanced"]["table"].posts))))
    d = pd.DataFrame(rows)
    w = d.pivot_table(index=["date", "brief"], columns="style", values="real")
    res = {"plans": len(w)}
    for style in ("safe", "bold"):
        x = d[d["style"] == style].set_index(["date", "brief"])
        b = d[d["style"] == "balanced"].set_index(["date", "brief"])
        other = ~x.same
        res[style] = {"different from balanced": int(other.sum()),
                      "promised bad case against balanced": round(float((x.bad / b.bad)[other].median()), 2),
                      "promised great case against balanced": round(float((x.great / b.great)[other].median()), 2),
                      "real views against balanced, total": round(float(w[style].sum() / w.balanced.sum()), 3),
                      "real views higher than balanced": int((w[style] > w.balanced)[other].sum()),
                      "real below its own bad case": int((x.real < x.bad).sum()), "real above its own great case": int((x.real > x.great).sum())}
    res["by plan"] = rows
    (HERE / "style_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "by plan"}, indent=2))


if __name__ == "__main__":
    main()
