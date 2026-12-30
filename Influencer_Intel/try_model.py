"""Try Influencer Intel by typing the answers.   Run:  python try_model.py"""
import pickle
import re
import numpy as np
import pandas as pd
from features import creator_clues, title_clues
from similar import SIMILAR
from predict import HERE, TODAY, new_short, predict


def ask_number(text, low, high):
    while True:
        s = input(text).strip().replace(",", "")
        try:
            if low <= float(s) <= high:
                return float(s)
        except ValueError:
            pass
        print(f"   Please type a number from {low} to {high}.")


def ask_views():
    while True:
        s = input("Views of the last 10 or more Shorts, OLDEST first, with spaces between\n(example: 1200 900 1500 ...): ")
        s = re.sub(r"(?<=\d),(?=\d)", "", s)                 # 1,20,000 -> 120000
        parts = s.replace(",", " ").split()
        if all(p.isdigit() for p in parts) and len(parts) >= 10:
            return [int(p) for p in parts]
        print(f"   Please type at least 10 whole numbers with spaces between them. I read {len(parts)}.")


def own_creator(model):
    views = ask_views()
    per_week = ask_number("How many Shorts per week? ", 0.25, 100)
    print("Topics:", *(f"\n   {i}. {t}" for i, t in enumerate(model["topics"], 1)))
    topic = model["topics"][int(ask_number("Topic number: ", 1, len(model["topics"]))) - 1]
    title = input("Title of the new Short: ").strip()
    seconds = int(ask_number("Length in seconds: ", 1, 180))
    # dates are not typed in, so spread the old Shorts evenly, ending 7 days before the new one
    last = TODAY - pd.Timedelta(days=7)
    dates = [last - pd.Timedelta(days=7 / per_week * i) for i in range(len(views))][::-1]
    q = pd.DataFrame(dict(title="", publishedAt=dates + [TODAY], views=views + [0], likes=np.nan, comments=np.nan,
                          duration=seconds, old_view_count=False))
    r = {**creator_clues(q)[-1], **title_clues(title), "hour": TODAY.hour, "weekday": TODAY.dayofweek,
         "month_day": TODAY.day, "topics": topic}
    # clues we cannot know from what was typed are left blank
    r.update(dict.fromkeys(["duration_vs_usual", "same_length", "gap_days", "posts_7d", *SIMILAR], np.nan))
    r["posts_28d"] = per_week * 4
    p = predict(pd.DataFrame([r]), model).iloc[0]
    print(f"\n   Usual views:    {p.usual:,.0f}\n   Expected views: {p.expected:,.0f}  ({p.expected / p.usual:.2f} times usual)")
    print(f"   Likely range:   {p.low:,.0f} to {p.high:,.0f}")
    print("   (A rough guess: the model has only the views, not old titles, lengths or likes.)")


def main():
    model = pickle.loads((HERE / "model.pkl").read_bytes())
    while True:
        print("\n1. A creator from the dataset\n2. My own numbers\n3. Exit")
        choice = input("Choose 1, 2 or 3: ").strip()
        if choice == "1":
            handle = input("Creator (example: @techsatire): ").strip()
            title = input("Title of the new Short: ").strip()
            seconds = int(ask_number("Length in seconds: ", 1, 180))
            try:
                new_short(model, handle, title, seconds)
            except SystemExit as e:
                print("  ", e)
        elif choice == "2":
            own_creator(model)
        elif choice == "3":
            return


if __name__ == "__main__":
    main()
