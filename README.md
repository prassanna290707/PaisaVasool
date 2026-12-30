# PaisaVasool

An AI system that helps a brand spend its creator budget well. Give it a campaign brief and a budget, and it will return
which creators to back, how much each should get, and what result to expect.

**Try it:** https://paisavasool-seven.vercel.app

Built for the EnCode challenge "Spend It Right" (Live2.ai). It uses YouTube Shorts data.

## Status

| Part | Question it answers | Status |
|---|---|---|
| Influencer Intel | How will this creator's next Shorts do, compared with their usual? | First version |
| Trend Scout | Which topics will grow in the next 4 weeks? | First version |
| Campaign Auditor | Can we trust the numbers, and does the creator fit the brief? | First version |
| Planner | Who gets how much? | First version |
| App | Can the manager question, change and approve the plan? | First version, with an optional language model |

## Results

The final test was run once, on 30 December 2026, after the code was frozen in commit `f1685fa`. It covers 6 March to 30 April 2026 and
40 creators kept out of training (36 of them had posts to score). Everything it saved is in `Final_Test`.

| Part | Measure | Ours | Simple baseline | Ours, tuning weeks |
|---|---|---|---|---|
| Influencer Intel | Error on later posts (lower is better) | 0.879 | 0.948 | 0.851 |
| Influencer Intel | Error on creators not seen in training | 0.985 | 1.076 | 0.860 |
| Influencer Intel | Error on new creators with only 3 earlier posts | 1.068 (no clear win) | 1.076 | 0.930 |
| Influencer Intel | Error on 200 posts that a language model also predicted | 0.945 | 1.031, language model 1.210 | 0.813 |
| Influencer Intel | Results inside the 80% range | 78.7% | 76.7%, with a wider range | 79.4% |
| Trend Scout | Hits in its top 10, 5 dates | 4.6 | 1.4 (last month's fastest), 2.0 (random) | 3.4 |
| Campaign Auditor | Planted problems caught, out of 10 | 8.7 | 2.45 | 8.6 |
| Planner | Views earned over 5 dates, headset brief | 268.4 million | 250.7 million (planner without agents), 208.4 million (most followed) | 167.3 million |
| Planner | Budget wasted when 20% of creators are altered | 3.3% | 22.4% without the Auditor | 1.5% |

**Weak spots.** The range for a whole plan was right on only 3 of the 5 final dates; on past plans it was right on 20 of 24 (19 when tested on
dates it was not adjusted on), and the target is 80%. For unseen creators the range for one post held 75.6%.
Labelled ads got about 35% fewer views than normal Shorts, which the app can show as a warning.

The language model (Qwen3.5 4B) was tried with three prompts and got its best one in the final test. That prompt tells it that the middle of the
10 earlier results is a reasonable start; without this it did much worse (1.325). `RESULTS.md` shows where Influencer Intel fails.

Removing Trend Scout did not change the total, in tuning or in the final test, so it does not help the plan yet.

## Folders

- `Data_Collection` - scripts that collect and clean the data
- `Data` - the date splits and unseen creators; the dataset itself is not shared
- `Influencer_Intel`, `Trend_Scout`, `Campaign_Auditor` - one folder per agent, with its saved scores
- `Planner` - joins the agents, splits the budget and tests the plans
- `App` - the web app for the brand manager

Read `DATA_NOTE.md` for sources, licences and known gaps.

## Setup

Python 3.12 (3.10 also works).

```
python -m pip install -r requirements.txt
```

**1. Get the data.** YouTube's terms do not let us share the data we collected, so it has to be downloaded again.

- Download [YTShorts-92K](https://www.kaggle.com/datasets/cliancharrin/ytshorts-92k) from Kaggle and unzip it.
- Get a free YouTube Data API v3 key.

```
cd Data_Collection
python collect_shorts.py
python build_dataset.py path/to/YTShorts-92K_raw_data.json
```

View counts change over time, so rebuilt data will not match ours exactly. If a channel has disappeared,
`build_dataset.py` will also draw different unseen creators; our original draw is in the first version of `Data/splits.json`.

**2. Run everything.** One command trains and tests every part and writes `RESULTS.md`:

```
python run_all.py
```

It takes about 10 to 25 minutes. To run one part alone, start from the main folder each time.

```
cd Influencer_Intel
python features.py
python influencer_intel.py
python predict.py
```
```
cd Trend_Scout
python trend_scout.py
```
```
cd Campaign_Auditor
python campaign_auditor.py prepare
python campaign_auditor.py test
python brand_fit.py headset
```
```
cd Planner
python planner.py --budget 1000000 --goal 20000000
python planner.py --budget 400000 --style safe
python backtest.py headset
```

**3. Open the app.** The page is already built, so Node is not needed.

```
cd App
python app.py
```

The agents study every creator once and the app keeps their findings (`Planner/findings.py`), so a plan takes about a second.

**4. Turn on the language model (optional, free).** It reads typed briefs, weighs disagreements and answers questions. Install
[Ollama](https://ollama.com), run `ollama pull qwen3.5:4b`, then open the app as above. If Ollama runs on another computer on the same
Wi-Fi, give its address once: `python app.py --model-at 192.168.1.25`. To test the model: `cd Planner`, then `python language_test.py`.

The language model never makes a number. It copies the manager's words and our code turns them into rupees. Every number and creator
name in its answers must be in the facts it was given, or the plain figures are shown instead.

**5. Put the app online (optional, free).** The online copy uses bigger open models on [Groq](https://console.groq.com)'s free plan, because a
web host cannot reach Ollama on your computer. Put `GROQ_API_KEY=...` in a file named `.env` in the main folder (it is never uploaded), and test it
with `python app.py --model-at online`. Then, with [Node](https://nodejs.org) installed:

```
cd App
python make_online.py
cd ../../PaisaVasool_Online
npx vercel --prod
npx vercel env add GROQ_API_KEY --environment production
npx vercel --prod
```

The online copy holds the findings, not the dataset, titles or models. Typed messages and the plan's figures go to Groq.

**6. The final test.** Practise with `python final_test.py --practice --model-at 192.168.1.25`. The real one, `--final`, runs only once, after
everything is committed, and writes down the commit ID. Ours has been run, and its results are in `Final_Test`.

## Tools used

- **Libraries:** pandas, NumPy, LightGBM, scikit-learn, SciPy, joblib, FastAPI, Uvicorn
- **Page:** React, Vite, Tailwind CSS, shadcn/ui, Recharts (full list in `App/web/package.json`, design guides in `App/web/README.md`)
- **Data:** YTShorts-92K (CC0 1.0), YouTube Data API v3
- **Language model in the app:** Qwen3.5 4B, run locally with Ollama (prompts are in `Planner/language.py`)
- **Language models in the online copy:** Qwen3.8 27B, with GPT-OSS 120B and 20B as backups when a free limit is reached, run by Groq. Hosted on Vercel
- **AI tools:** Claude (planning, code and data checks), Gemini (some channel suggestions)

## Limits

- Past posts suggest what may work; they do not prove what will.
- A low trust score means "check this", not "this creator cheated".
- Results are for YouTube Shorts and may not apply to other formats.
