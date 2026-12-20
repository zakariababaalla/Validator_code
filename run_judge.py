"""Cross-model LLM judging of UML relationships proposed by another (or the same) LLM.

For each case, the judge receives the requirements, the class list, and the
numbered candidate relationships (with the quote given by the proposing model,
whose identity is hidden), and returns a verdict per relationship.

Claude as judge:
    set ANTHROPIC_API_KEY=votre_cle           (PowerShell: $env:ANTHROPIC_API_KEY="votre_cle")
    python run_judge.py --backend anthropic --model claude-sonnet-4-6
GPT as judge:
    set OPENAI_API_KEY=votre_cle
    python run_judge.py --backend openai --model gpt-5.2

Each run judges the candidates of BOTH source models (90 calls). Output:
judge_<model>.jsonl, resumable. Only the Python standard library is needed.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

SYSTEM = ("You are a meticulous reviewer of UML class diagrams. You check whether relationships proposed for a "
          "class diagram are supported by a natural-language requirements text. Be strict: a relationship is "
          "supported only if the text states it or directly implies it. Answer with JSON only.")

PROMPT = """Requirements text:
<<<
{text}
>>>

Classes of the reference diagram: {classes}

Relationship types:
- association: a structural link between instances of two classes.
- aggregation: whole-part where parts can exist independently (source = whole).
- composition: whole-part where parts cannot exist without the whole (source = whole).
- generalization: source is a subclass (a kind of) target.
Multiplicity: number of target instances per source instance, one of "1", "0..1", "1..*", "0..*".

Candidate relationships proposed by an automated extractor (the quote is the evidence it gave; it may be wrong or invented):
{candidates}

For EVERY candidate, return one entry:
{{"judgments": [{{"id": <id>, "supported": true|false, "confidence": <0..1, your probability that the relationship
(with its type and direction) is correct>, "correct_type": "association|aggregation|composition|generalization|none",
"correct_multiplicity": "1|0..1|1..*|0..*|null", "quote_supports": true|false, "reason": "<at most 15 words>"}}]}}
Use correct_type "none" if the two classes should not be related. Return JSON only."""

ap = argparse.ArgumentParser()
ap.add_argument("--backend", choices=["anthropic", "openai"], required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--input", default="candidates.jsonl")
args = ap.parse_args()
KEY = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}[args.backend]
if not os.environ.get(KEY):
    sys.exit(f"{KEY} n'est pas defini (voir l'en-tete de ce script).")
OPENAI_URL = os.environ.get("OPENAI_URL", "https://api.openai.com/v1/chat/completions")
NO_TEMPERATURE = False


class BadRequest(Exception):
    pass


def post(url, payload, headers):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **headers})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503, 529) and attempt < 7:
                wait = min(120, 5 * 2 ** attempt)
                print(f"  HTTP {e.code}, nouvel essai dans {wait}s")
                time.sleep(wait)
                continue
            if e.code == 400:
                raise BadRequest(body)
            sys.exit(f"Erreur HTTP {e.code}: {body}")
        except BadRequest:
            raise
        except Exception:
            if attempt < 7:
                time.sleep(5 * 2 ** attempt)
                continue
            raise


def call(user):
    global NO_TEMPERATURE
    if args.backend == "anthropic":
        r = post("https://api.anthropic.com/v1/messages",
                 {"model": args.model, "max_tokens": 8000, "temperature": 0.0, "system": SYSTEM,
                  "messages": [{"role": "user", "content": user}]},
                 {"x-api-key": os.environ[KEY], "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in r.get("content", [])), r.get("model", args.model)
    payload = {"model": args.model, "max_completion_tokens": 16000,
               "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
    if not NO_TEMPERATURE:
        payload["temperature"] = 0.0
    hdr = {"Authorization": "Bearer " + os.environ[KEY]}
    try:
        r = post(OPENAI_URL, payload, hdr)
    except BadRequest as e:
        if "temperature" not in str(e) or NO_TEMPERATURE:
            sys.exit(f"Erreur HTTP 400: {e}")
        NO_TEMPERATURE = True
        payload.pop("temperature")
        r = post(OPENAI_URL, payload, hdr)
    return r["choices"][0]["message"]["content"] or "", r.get("model", args.model)


def parse(content):
    m = re.search(r"\{.*\}", content, re.S)
    try:
        return json.loads(m.group(0))["judgments"] if m else None
    except Exception:
        return None


safe = args.model.replace(":", "_").replace("/", "_")
out_path = f"judge_{safe}.jsonl"
done = set()
if os.path.exists(out_path):
    for l in open(out_path, encoding="utf-8"):
        r = json.loads(l)
        if r.get("judgments") is not None:
            done.add((r["instance"], r["source_model"]))
cases = [json.loads(l) for l in open(args.input, encoding="utf-8")]
todo = [c for c in cases if (c["instance"], c["source_model"]) not in done]
print(f"{len(cases)} appels au total, {len(todo)} restants -> {out_path}")
t0 = time.time()
with open(out_path, "a", encoding="utf-8") as f:
    for i, c in enumerate(todo, 1):
        cl = "\n".join(f'{r["id"]}. {r["source"]} --{r["type"]}--> {r["target"]} [multiplicity: {r["multiplicity"]}] '
                       f'quote: "{r["evidence"]}"' for r in c["relations"])
        user = PROMPT.format(text=c["text"], classes=", ".join(c["classes"]), candidates=cl)
        content, served = call(user)
        J = parse(content)
        if J is None:  # one retry if the JSON is malformed
            content, served = call(user)
            J = parse(content)
        f.write(json.dumps({"instance": c["instance"], "source_model": c["source_model"], "judge_backend": args.backend,
                            "judge_model": args.model, "served_model": served,
                            "temperature": None if NO_TEMPERATURE else 0.0, "judgments": J, "raw": content},
                           ensure_ascii=False) + "\n")
        f.flush()
        el = time.time() - t0
        print(f"{i}/{len(todo)}  {c['instance']} [{c['source_model']}]  {len(c['relations'])} relations"
              f"{'' if J is not None else '  (JSON invalide)'}  ~{el / i * (len(todo) - i) / 60:.0f} min restantes")
print("termine :", out_path)
