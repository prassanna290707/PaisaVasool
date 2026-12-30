"""The language model: reads the brief, settles disagreements and answers the manager.

It runs in Ollama on this computer or another one on the same Wi-Fi, so it costs nothing and needs no key.
The online copy of the app uses bigger open models on Groq's free plan instead (GROQ_API_KEY, from the environment or the .env file).
It never makes a number:
  - reading: it copies the words ("7.5 lakh") and this file turns them into rupees, or drops them if they were never said
  - writing: every number and creator name in its answer must be in the facts it was given. If not, it tries once more,
    and then the facts are shown in plain words without it.
The check cannot tell if a true number is put in the wrong sentence, so the facts are always shown with the answer.
"""
import difflib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from reasons import short

MODEL = "qwen3.5:4b"
ONLINE = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]      # the next one is asked when the free limit of the one before is used up
WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty".split(),
                 [*range(1, 13), 15, 20, 30, 40, 50]))
UNITS = dict(crore=1e7, crores=1e7, cr=1e7, lakh=1e5, lakhs=1e5, lac=1e5, lacs=1e5, l=1e5, thousand=1e3, k=1e3)
AMOUNT = re.compile(r"(?<![\w.@])(?:rs\.?|₹|inr)?\s*(\d[\d,]*(?:\.\d+)?|" + "|".join(WORDS) + r")\s*(crores?|cr|lakhs?|lacs?|l|k|thousand|%|percent|per cent)?(?!\w)", re.I)


class ModelAway(Exception):
    """The language model did not answer."""


class LanguageModel:
    def __init__(self, at="127.0.0.1", name=MODEL):
        at = at.strip().rstrip("/")
        at = at if at.startswith("http") else "http://" + at
        self.at = at if re.search(r":\d+$", at) else at + ":11434"
        self.name = name
        self.web = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # straight to the other laptop, never through a proxy

    def _call(self, path, body=None, wait=120):
        data = None if body is None else json.dumps(body).encode()
        try:
            with self.web.open(urllib.request.Request(self.at + path, data, {"Content-Type": "application/json"}), timeout=wait) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise ModelAway(f"The language model at {self.at} gave an error: {e.read().decode(errors='replace')[:200]}")
        except (OSError, ValueError):
            raise ModelAway(f"No answer from the language model at {self.at}. Check that Ollama is running there and both computers are on the same Wi-Fi.")

    def ready(self):
        names = [m.get("name", "") for m in self._call("/api/tags", wait=4).get("models", [])]
        if self.name not in names:
            raise ModelAway(f"{self.name} is not installed at {self.at}. Run there: ollama pull {self.name}")

    def ask(self, system, user, shape=None, longest=300):
        """Returns the answer (text, or a dict when shape is given) and what it cost."""
        body = dict(model=self.name, stream=False, think=False, keep_alive="30m", options=dict(temperature=0, seed=2027, num_ctx=8192, num_predict=longest),
                    messages=[dict(role="system", content=system), dict(role="user", content=user)])
        if shape:
            body["format"] = shape
        t = time.time()
        r = self._call("/api/chat", body)
        cost = dict(seconds=round(time.time() - t, 1), tokens=r.get("prompt_eval_count", 0) + r.get("eval_count", 0), model=self.name)
        return self._read(r.get("message", {}).get("content", ""), shape, cost)

    def _read(self, text, shape, cost):
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
        if not shape:
            return text, cost
        try:
            found = json.loads(text[text.index("{"):text.rindex("}") + 1])
        except ValueError:
            found = {}
        return found if isinstance(found, dict) else {}, cost


class OnlineModel(LanguageModel):
    """The same questions, answered by an open model on Groq's free plan."""
    def __init__(self, key=None, models=ONLINE, patient=False):
        """patient: for tests. Waits when the limit for this minute is used up, instead of asking the next model."""
        self.at, self.name, self.key, self.models, self.patient = "https://api.groq.com/openai/v1", models[0], key or online_key(), models, patient
        self.web = urllib.request.build_opener()

    def ready(self):
        if not self.key:
            raise ModelAway("The online language model has no key yet. Put GROQ_API_KEY=... in the .env file in the main folder.")

    def ask(self, system, user, shape=None, longest=300):
        self.ready()
        t, why, turns = time.time(), "", [n for n in self.models for _ in range(4 if self.patient else 1)]
        if shape:                                    # Ollama forces the shape. Here the model has to be told, or it sometimes leaves out the quotes.
            system += f"\n\nAnswer with one JSON object and nothing else. Put double quotes around every key and every text. Fill in all of these keys:\n{describe(shape)}"
        while turns:
            name = turns.pop(0)
            qwen = name.startswith("qwen")          # Qwen can answer without thinking first. The other two always think a little, so they need more room.
            body = dict(model=name, temperature=0, seed=2027, max_completion_tokens=longest if qwen else longest + 600, reasoning_effort="none" if qwen else "low",
                        messages=[dict(role="system", content=system), dict(role="user", content=user)])
            body.update(dict(reasoning_format="hidden") if qwen else dict(include_reasoning=False))
            if shape:
                body["response_format"] = dict(type="json_schema", json_schema=dict(name="answer", strict=True, schema=strict(shape)))
            ask = urllib.request.Request(self.at + "/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}", "User-Agent": "PaisaVasool/1.0"})
            try:
                with self.web.open(ask, timeout=40) as r:
                    r = json.load(r)
                cost = dict(seconds=round(time.time() - t, 1), tokens=r.get("usage", {}).get("total_tokens", 0), model=name)
                return self._read(r["choices"][0]["message"].get("content"), shape, cost)
            except urllib.error.HTTPError as e:
                said = e.read().decode(errors="replace")
                why = f"{e.code}: {said[:400]}"
                if e.code == 401:
                    raise ModelAway("The online language model did not accept the key.")
                wait = float(e.headers.get("retry-after") or 20)
                if self.patient and e.code == 429 and wait <= 120:          # only the limit for this minute: wait and ask again
                    print(f"  (waiting {wait:.0f} seconds for the free limit)", flush=True)
                    time.sleep(wait + 1)
                    turns.insert(0, name)
                    t = time.time()
                    continue
            except (OSError, ValueError, KeyError, IndexError) as e:
                why = type(e).__name__
            print(f"{name} did not answer ({why})", flush=True)
        raise ModelAway("The free language model has reached its limit or is not answering. Try again in a minute.")


def describe(x):
    """The shape in words, for example {"kind": "change" or "question", "budget_text": text or null}."""
    if "anyOf" in x:
        return " or ".join(describe(v) for v in x["anyOf"])
    if "enum" in x:
        return " or ".join(json.dumps(v) for v in x["enum"]) if len(x["enum"]) <= 6 else "text from the list above"
    if x["type"] == "object":
        return "{" + ", ".join(f'"{k}": {describe(v)}' for k, v in x["properties"].items()) + "}"
    if x["type"] == "array":
        return f"[list of {describe(x['items'])}]"
    return {"string": "text", "integer": "whole number", "boolean": "true or false"}.get(x["type"], x["type"])


def strict(x):
    """The shape in the form Groq asks for: nothing extra allowed, and no list lengths (the code checks those)."""
    if isinstance(x, list):
        return [strict(v) for v in x]
    if not isinstance(x, dict):
        return x
    x = {k: strict(v) for k, v in x.items() if k != "maxItems"}
    return dict(x, additionalProperties=False) if x.get("type") == "object" else x


def online_key():
    """GROQ_API_KEY from the environment, or from the .env file in the main folder. It is never printed or saved anywhere else."""
    file = Path(__file__).resolve().parent.parent / ".env"
    lines = file.read_text(encoding="utf-8-sig").splitlines() if file.exists() else []
    saved = [x.split("=", 1)[1].strip().strip("\"'") for x in lines if x.replace(" ", "").startswith("GROQ_API_KEY=")]
    return os.environ.get("GROQ_API_KEY", "").strip() or (saved[-1] if saved else "")


def model_at(at, name=MODEL):
    """at: an address on the Wi-Fi, or "online"."""
    return OnlineModel() if at == "online" else LanguageModel(at, name)


def connect(at=None):
    """The language model at this address, or at the one the app remembers."""
    memory = Path(__file__).resolve().parent.parent / "App" / "settings.json"
    known = json.loads(memory.read_text(encoding="utf-8")) if memory.exists() else {}
    lm = model_at(at or known.get("model_at", "127.0.0.1"), known.get("model", MODEL))
    lm.ready()
    return lm


def add(*costs):
    return dict(seconds=round(sum(c["seconds"] for c in costs), 1), tokens=sum(c["tokens"] for c in costs), model=costs[-1].get("model", ""))


# ---- numbers -----------------------------------------------------------------------------------------------------
def value(m):
    n, unit = m[1].lower(), (m[2] or "").lower()
    n = float(WORDS[n]) if n in WORDS else float(n.replace(",", ""))
    return n * UNITS.get(unit, 1), "%" if unit in ("%", "percent", "per cent") else "x" if unit in UNITS else ""


def budget_from(message, words, now):
    """The new budget in rupees. The words must come from the message. All arithmetic happens here."""
    m, words = message.lower(), (words or "").lower().strip()
    m = re.sub(r"\b(\d[\d,.]*|" + "|".join(WORDS) + r")\s+(more|extra|additional|less)\s+(crores?|cr|lakhs?|lacs?|thousand)\b", r"\1 \3 \2", m)     # "one more lakh"
    down = re.search(r"\b(cut|reduce|reducing|less|lower|decrease|drop|take|trim|minus|off|save|halve|half)\b", m)
    if re.search(r"\b(halve|in half|by half|half the budget)\b", m):
        return round(now / 2)
    if re.search(r"\bdouble\b", m):
        return now * 2
    for a in AMOUNT.finditer(m):
        n, kind = value(a)
        if not (kind or n >= 5000) or (words and words in m and not (m.find(words) - 4 <= a.start() <= m.find(words) + len(words))):
            continue
        before, after = m[:a.start()], m[a.end():]
        if re.match(r"\s*(real )?(views|followers|subscribers)", after):
            continue
        if kind == "%":
            part = re.split(r"\band\b|\bbut\b|[,;.!?](?!\d)", before)[-1] + "%" + re.split(r"\band\b|\bbut\b|[,;.!?](?!\d)", after)[0]
            up = re.search(r"\b(increase|raise|add|more|extra|boost|grow|up|bump|expand)\b", m)
            if not (down or up) or re.search(r"\b(one|each|any|per|single|every) creator|\b(nobody|no one|anyone|anybody|everyone)\b", part):
                continue                       # "20% of the budget for one creator" is a limit, not a new budget
            to = re.search(r"\bto\s*$", before)
            return round(now * n / 100) if to else round(now * (1 - n / 100 if down else 1 + n / 100))
        by = re.search(r"\b(by|another|extra|additional|add|more|cut|reduce|drop|take|save|increase|raise)\s*$", before) or re.match(r"\s*(more|less|extra|lower|higher|off)\b(?! than)", after)
        return round(now - n if down else now + n) if by else round(n)
    return None


def said(message, n, low, high):
    """Keep a limit only if the manager really said that number."""
    if isinstance(n, bool) or not isinstance(n, (int, float)) or not low <= n <= high:
        return None
    nums = [value(a)[0] for a in AMOUNT.finditer(message)] + ([0] if re.search(r"\b(no|zero|none|without)\b", message.lower()) else []) + (
        [1] if re.search(r"\b(only one|a single)\b", message.lower()) else [])
    return n if n in nums else None


def invented(text, facts):
    """Numbers and creator names in the text that are not in the facts."""
    names = lambda s: {x.rstrip(".-").lower() for x in re.findall(r"@[\w.\-]+", s)}
    wrong = [x for x in names(text) if x not in names(facts)]
    clean = lambda s: re.sub(r"@[\w.\-]+", " ", s)
    known = [(value(a), float(a[1].replace(",", "")) if a[1][0].isdigit() else WORDS[a[1].lower()]) for a in AMOUNT.finditer(clean(facts))]
    size, share, plain = {round(v, 2) for (v, k), _ in known if k != "%"}, {v for (v, k), _ in known if k == "%"}, {n for _, n in known}
    for a in AMOUNT.finditer(clean(text)):
        v, kind = value(a)
        if a[1].lower() == "one":
            continue
        ok = v in share if kind == "%" else round(v, 2) in size if kind == "x" else round(v, 2) in size or v in plain
        if not ok:
            wrong.append(a[0].strip())
    return wrong


# ---- names -------------------------------------------------------------------------------------------------------
squash = lambda s: re.sub(r"[^a-z0-9\u0900-\u0d7f]", "", str(s).lower())


def find_creator(name, names):
    """The @name in the data that the manager most likely means, or None."""
    want = squash(name)
    if len(want) < 3:
        return None
    by = {squash(n): n for n in names}
    if want in by:
        return by[want]
    part = [n for k, n in by.items() if len(want) >= 4 and (want in k or (len(k) >= 5 and k in want))]
    if len(part) == 1:
        return part[0]
    close = difflib.get_close_matches(want, by, n=1, cutoff=.84)
    return by[close[0]] if close else None


def pick_names(found, message, names):
    """Creators the model picked out, kept only if the message (or the talk just before) mentions them."""
    good, lost, text = [], [], squash(message)
    for x in found if isinstance(found, list) else []:
        if not isinstance(x, str) or not squash(x) or squash(x) not in text:
            continue
        hit = find_creator(x, names)
        if hit and hit not in good:
            good.append(hit)
        elif not hit:
            lost.append(x)
    return good, lost


# ---- 1. reading --------------------------------------------------------------------------------------------------
some = lambda kind, **x: {"anyOf": [{"type": kind, **x}, {"type": "null"}]}
LIST = {"type": "array", "items": {"type": "string"}, "maxItems": 8}
LIMITS_SHAPE = dict(budget_text=some("string"), min_creators=some("integer"), max_big=some("integer"), max_posts=some("integer"), max_share_percent=some("integer"),
                    risk=some("string", enum=["safe", "balanced", "bold"]))
LIMITS_TEXT = """budget_text: the exact words about the campaign budget, copied, such as "7.5 lakh" or "20%". Never convert them.
min_creators: smallest number of creators, if stated.
max_big: largest number of creators with over 10 lakh (1 million) followers, if stated.
max_posts: largest number of posts from one creator, if stated.
max_share_percent: largest percent of the budget for one creator, if stated.
risk: "safe" if they want less risk, "bold" if they want more risk, "balanced" if they ask for that. Otherwise null."""


def shape(**x):
    return {"type": "object", "properties": x, "required": list(x)}


def limits_from(x, message):
    low = message.lower()
    share = said(message, x.get("max_share_percent"), 5, 100)
    risky = re.search(r"saf|risk|bold|balanc|aggress|conserv|careful|gambl|cautious", low)
    out = dict(min_creators=said(message, x.get("min_creators"), 1, 12), max_big=said(message, x.get("max_big"), 0, 6),
               max_posts=said(message, x.get("max_posts"), 1, 3), max_share=share / 100 if share else None)
    return {k: v for k, v in out.items() if v is not None}, x.get("risk") if risky and x.get("risk") in ("safe", "balanced", "bold") else None


def read_message(lm, message, names, now, last=None):
    """What the manager wants. names: creators in the data. now: the current budget."""
    system = f"""You sort messages from a brand manager about a plan to pay YouTube creators. Fill in the JSON. Use null or [] for anything not said.
kind: "change" if they want the plan to be different (or ask "what if"), "question" if they want to know something about the plan or a creator, "other" if it is not about this campaign.
{LIMITS_TEXT}
remove: creators to take out of the plan, names copied exactly.
bring_back: creators to allow again after they were removed, names copied exactly.
labelled_ads: true if they say the posts will be marked as ads or sponsored, false if they say they will not be, otherwise null.
ask_about: creators a question is about, names copied exactly.

Example: "Go down to 9 lakh and drop TechGuru" -> kind "change", budget_text "9 lakh", remove ["TechGuru"].
Example: "Why not TechGuru?" -> kind "question", ask_about ["TechGuru"].
Example: "The boss gave us 3 lakh extra" -> kind "change", budget_text "3 lakh".
Example: "What would we get for 15 lakh?" -> kind "change", budget_text "15 lakh".
Example: "Two huge channels at most" -> kind "change", max_big 2.
Example: "We will tag every video as an ad" -> kind "change", labelled_ads true.
Example: "Is 9 lakh enough?" -> kind "question".
Example: "I don't want anyone taking over 30% of the money" -> kind "change", max_share_percent 30, budget_text null."""
    user = (f"Before this, the manager said: {last['question']}\nand was told: {last['answer']}\n\n" if last else "") + f"Message: {message}"
    x, cost = lm.ask(system, user, shape(kind={"type": "string", "enum": ["change", "question", "other"]}, **LIMITS_SHAPE, remove=LIST, bring_back=LIST,
                                         labelled_ads=some("boolean"), ask_about=LIST))
    talk = message + (" " + last["question"] + " " + last["answer"] if last else "")
    limits, style = limits_from(x, message)
    remove, lost1 = pick_names(x.get("remove"), talk, names)
    back, lost2 = pick_names(x.get("bring_back"), talk, names)
    about, lost3 = pick_names(x.get("ask_about"), talk, names)
    ads = x.get("labelled_ads") if isinstance(x.get("labelled_ads"), bool) and re.search(r"\bads?\b|sponsor|label|paid|promot", message.lower()) else None
    low = message.lower().strip()
    big = re.search(r"(?:only|just|max(?:imum)?|at most|more than|limit\w*(?: it)? to)\s+(\d|" + "|".join(WORDS) + r")\s+(?:big|large|huge|mega|famous)\b", low)
    if big and "max_big" not in limits:
        limits["max_big"] = int(WORDS.get(big[1], 0) or big[1]) if big[1] in WORDS or big[1].isdigit() else 0
    each = re.search(r"\b([123]|one|two|three)\s+(?:posts?|videos?|shorts?)\s+(?:per|each|a|from (?:each|one|any|every)|for (?:each|one|any|every))\s*creator", low)
    if each and "max_posts" not in limits:
        limits["max_posts"] = int(WORDS.get(each[1]) or each[1])
    asks = low.endswith("?") or re.match(r"(what|how|why|which|who|is|are|can|does|do|should|will)\b", low)
    if ads is None and not asks and re.search(r"\b(mark|label|tag|disclos)\w*\b.*\b(ads?|sponsored|advert\w*|promotions?)\b", low) and not re.search(r"\b(not|never|no|won't|without)\b", low):
        ads = True
    if x.get("kind") != "change":            # a small model often takes "what if we had 5 lakh" for a question
        money = [a for a in AMOUNT.finditer(message) if value(a)[1] == "x" and not re.match(r"\s*(real |total )?(views|followers|subscribers)", low[a.end():])]
        if (money and re.match(r"(what if|suppose|imagine|we (only |now )?(got|get|have|had)|i (only |now )?(got|get|have|had))\b", low)) or ((ads or each or big) and not asks):
            x["kind"] = "change"
    kind = x.get("kind") if x.get("kind") in ("change", "question", "other") else "question"
    out = dict(kind=kind, budget=None, limits={}, style=None, remove=[], bring_back=[], sponsored=None, about=about, lost=list(dict.fromkeys(lost1 + lost2 + lost3)))
    if kind == "change":
        wants = x.get("budget_text") or re.search(r"\bbudget\b", low) or re.match(r"(what if|suppose|we|i)\b", low)
        out.update(budget=budget_from(message, x.get("budget_text"), now) if wants else None, limits=limits, style=style, remove=remove, bring_back=back, sponsored=ads)
    return out, cost


def read_brief(lm, text, categories, topics):
    """Turns a plain-language brief into the form. The manager sees and can correct every field."""
    system = f"""You read a marketing brief for YouTube Shorts and fill in the JSON. Use only what the brief says. Use "" or null or [] if something is not said.
product: what is being sold, a few words. goal: what the campaign should achieve. audience: who should see it.
categories: 1 to 3 kinds of channel whose viewers would want this product.
topics: 1 to 6 video topics from the list, best match first. Each must be about the product, its use, or the hobby it belongs to. Leave out general entertainment such as pranks, memes, couples or siblings unless the brief asks for it.
avoid: the key words of what the brief says to avoid, copied from the brief. Add no words of your own.
{LIMITS_TEXT}

Categories: {"; ".join(categories)}
Topics: {"; ".join(topics)}"""
    money = [a for a in AMOUNT.finditer(text) if (value(a)[1] == "x" or re.match(r"\s*(rs|₹|inr)", a[0].lower())) and value(a)[0] >= 5000
             and not re.match(r"\s*\+?\s*(real |total )?(views|followers|subscribers|people|customers|buyers|users)", text[a.end():].lower())]
    pick = lambda xs, most: {"type": "array", "items": {"type": "string", "enum": list(xs)}, "maxItems": most}
    x, cost = lm.ask(system, f"Brief: {text}", shape(product={"type": "string"}, goal={"type": "string"}, audience={"type": "string"}, categories=pick(categories, 3),
                                                     topics=pick(topics, 6), avoid=LIST, **LIMITS_SHAPE), longest=500)
    keep = lambda v, xs: [t for t in dict.fromkeys(v if isinstance(v, list) else []) if t in xs]
    words = lambda k, n: "" if re.fullmatch(r"(not (stated|said|specified|given|mentioned)|none|null|unknown|n/?a)\.?", str(x.get(k) or "").strip().lower()) else str(x.get(k) or "").strip()[:n]
    avoid = [w for a in (x.get("avoid") if isinstance(x.get("avoid"), list) else []) for w in re.findall(r"[^\W\d_]{3,}", str(a).lower())]
    dull = {"content", "video", "videos", "claims", "claim", "anything", "about", "the", "and", "any", "creators", "creator", "words", "topics", "want", "more", "than", "posts", "post", "from", "anyone",
            "lakh", "crore", "budget", "please", "with", "near", "show", "that", "this", "our"}
    limits, style = limits_from(x, text)
    have = " ".join([*keep(x.get("topics"), topics), *keep(x.get("categories"), categories), words("product", 80)]).lower()
    near = [c for c in re.findall(r"\b(?:avoid\w*|away from|clear of|nothing (?:about|with|on|to do with)|(?:do not|don't|dont|never) (?:want|show|be)|not? (?:near|next to)|without|no)\b([^.!?;\n]*)", text.lower())
            if not re.match(r"\s*(more|single|less|fewer)\b", c)]
    avoid = [w for w in avoid if any(w[:5] in c for c in near) and w not in have]         # only what the brief said, and never the product itself
    out = dict(brand=words("product", 80), goal=words("goal", 120), audience=words("audience", 120), categories=keep(x.get("categories"), categories)[:3],
               topics=keep(x.get("topics"), topics)[:6], avoid=", ".join(w for w in dict.fromkeys(avoid) if w not in dull)[:300],
               budget=budget_from(text, x.get("budget_text"), 1_000_000) if x.get("budget_text") else round(value(money[0])[0]) if len(money) == 1 else None, limits=limits, style=style)
    return out, cost


# ---- 2. writing --------------------------------------------------------------------------------------------------
def write(lm, system, facts, question, plain, longest=220):
    """An answer made only from the facts. Falls back to the facts in plain words."""
    known, costs, note = "\n".join(facts), [], ""
    for _ in range(2):
        text, cost = lm.ask(system + note, f"Facts:\n{known}\n\n{question}", longest=longest)
        costs.append(cost)
        text = re.sub(r"[*_#`]+", "", text).strip()
        wrong = invented(text, known + "\n" + question)
        if text and not wrong:
            return text, True, add(*costs)
        note = f"\nYour last answer used {', '.join(wrong[:5]) or 'no words'}, which is not in the facts. Copy numbers and names exactly as they are written."
    return plain, False, add(*costs)


ANSWER = """You explain a campaign plan to a brand manager who is not technical. Answer the message in 1 to 3 short sentences of plain English, and stop once it is answered.
Use only the facts. Copy every number and @name exactly as written, and do no arithmetic. If the facts do not hold the answer, say what is missing.
Answer only what was asked. Add no reasons, advice or conclusions that are not in the facts. Never talk about calculations or about the facts themselves.
If asked about risk, give the likely range. Expected views are estimates, never promises. Do not use lists, headings or bold."""


def plan_facts(p, styles=None):
    """The plan in a few lines."""
    out = [f"The plan spends Rs {p['spent']:,} of a budget of Rs {p['budget']:,} on {len(p['picks'])} creators. Rs {p['budget'] - p['spent']:,} is left over.",
           f"Expected total: {short(p['expected'])} views. Likely range: {short(p['low'])} to {short(p['high'])} views (8 of 10 simulated campaigns).",
           f"Risk choice: {p['style']}.",
           f"The creator expected to bring the most views: {(p['picks'].expected * p['picks'].posts).rename(p['picks'].username).idxmax()}.",
           f"The creator whose views are hardest to predict: {(p['picks'].high_views / p['picks'].low_views).rename(p['picks'].username).idxmax()}."]
    out += [f"Bought: {x.username}, {x.posts} post{'s' if x.posts > 1 else ''} for Rs {x.spend:,}, {short(x.expected)} views expected a post, trust {100 * x.trust:.0f} of 100." for x in p["picks"].itertuples()]
    return out


def compare_facts(old, new, changes):
    """What a change did to the plan."""
    a, b = (dict(zip(p["picks"].username, p["picks"].posts)) for p in (old, new))
    out = ["Change made: " + "; ".join(changes) + ".",
           f"New plan: spends Rs {new['spent']:,}, expects {short(new['expected'])} views, likely range {short(new['low'])} to {short(new['high'])}.",
           f"Old plan: spent Rs {old['spent']:,}, expected {short(old['expected'])} views, likely range {short(old['low'])} to {short(old['high'])}."]
    gone, came, moved = [u for u in a if u not in b], [u for u in b if u not in a], [u for u in a if u in b and a[u] != b[u]]
    out += [f"Left the plan: {', '.join(gone)}."] * bool(gone) + [f"Joined the plan: {', '.join(came)}."] * bool(came)
    out += [f"Number of posts changed: {', '.join(f'{u} from {a[u]} to {b[u]}' for u in moved)}."] * bool(moved)
    return out + ["The creators and their posts stay the same."] * (a == b)


def chance_facts(p, message):
    """Chance of passing any number of views the manager mentions."""
    out = []
    for a in AMOUNT.finditer(message):
        n, kind = value(a)
        if kind != "%" and n >= 10_000 and re.match(r"\s*(real |total )?(views|people)", message[a.end():].lower()):
            out.append(f"Chance of passing {a[0].strip()} views: {100 * (p['total'] >= n).mean():.0f}%.")
    return out


# ---- 3. settling -------------------------------------------------------------------------------------------------
CHOICES = {"buy": "Buy", "leave out": "Leave out", "ask a person": "Ask a person first"}


def settle(lm, d, x, rank, total):
    """Weighs the agents' findings about one creator, decides, and records why. The manager can follow the decision or not."""
    facts = [f"Creator: {d.username}. Price Rs {x.price:,} a post. Expected {short(x.expected)} views a post, number {rank} of {total} for views per rupee.",
             f"8 in 10 of their Shorts should land between {short(x.low_views)} and {short(x.high_views)} views."]
    facts += [f"{o['agent']} says {o['view']}: {o['evidence']}." for o in d.opinions] + [f"The planner's calculation: {d.settled}"]
    may = ["leave out", "ask a person"] if x.blocked or not x.posts else ["buy", "leave out", "ask a person"]
    system = f"""Three agents disagree about paying a YouTube creator. Weigh their findings and decide.
Influencer Intel predicts views. Trend Scout predicts topic growth. Campaign Auditor checks if the numbers look real.
Rules: low trust matters most, because fake numbers make every other finding wrong. Trust under 50 of 100 needs a person to look. A slow topic or a small predicted fall is only a mild warning, because the expected views already count it.
decision: one of {", ".join(may)}.
decided_by: the agent whose finding decided it.
reason: 1 or 2 short plain sentences that name the finding that won and the one it beat. Copy numbers exactly from the facts and do no arithmetic."""
    agents, note, costs = [o["agent"] for o in d.opinions], "", []
    form = shape(decided_by={"type": "string", "enum": agents}, reason={"type": "string"}, decision={"type": "string", "enum": may})
    for _ in range(2):
        r, cost = lm.ask(system + note, "Facts:\n" + "\n".join(facts), form, 260)
        costs.append(cost)
        reason, wrong = str(r.get("reason") or "").strip(), invented(str(r.get("reason") or ""), "\n".join(facts) + "\n50 of 100")          # 50 is the line in the rules above
        if reason and not wrong and r.get("decision") in may and r.get("decided_by") in agents:
            return dict(username=d.username, decision=r["decision"], decided_by=r["decided_by"], reason=reason, by_model=True, facts=facts, **add(*costs))
        note = f"\nYour last answer used {', '.join(wrong[:5]) or 'a wrong field'}, which is not in the facts. Copy exactly."
    best = "buy" if x.posts and x.trust >= .5 else "ask a person" if x.trust < .5 else "leave out"
    return dict(username=d.username, decision=best, decided_by="Campaign Auditor" if x.trust < .5 else "Influencer Intel", reason=d.settled, by_model=False, facts=facts, **add(*costs))
