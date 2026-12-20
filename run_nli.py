"""Neural entailment scores for LLM-proposed UML relationships (runs locally).

For every candidate relationship in candidates.jsonl, each of the four
relationship types is verbalised as a hypothesis (e.g. "Every passenger plane is
a kind of airplane.") and scored by a pre-trained NLI cross-encoder against two
premises: the quote returned by the LLM, and the passage of the requirements
around that quote (the quoted sentence and its neighbours) when it can be found.

Usage:
    pip install torch transformers sentencepiece protobuf
    python run_nli.py
    (optional) --model MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli --batch 16

Output: nli_scores.jsonl (one line per candidate; resumable).
"""
import argparse
import json
import os
import re
import time

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli")
ap.add_argument("--input", default="candidates.jsonl")
ap.add_argument("--output", default="nli_scores.jsonl")
ap.add_argument("--batch", type=int, default=16)
args = ap.parse_args()

TEMPLATES = {
    "generalization": "Every {s} is a kind of {t}.",
    "composition": "{T} is a part of {s_} and cannot exist without it.",
    "aggregation": "{S} groups several {t} objects.",
    "association": "{S} is related to {t_}.",
}


def art(w):
    return ("an " if w[:1] in "aeiou" else "a ") + w


def words(name):
    w = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    w = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", w)
    return w.replace("_", " ").lower()


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.lower())).strip()


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def context(text, quote):
    """Quoted sentence(s) plus one neighbour on each side, or None if the quote is not in the text."""
    if not quote:
        return None
    S = sentences(text)
    nq = norm(quote)
    if not nq:
        return None
    for i, s in enumerate(S):
        ns = norm(s)
        if nq in ns or (len(nq) > 20 and ns and ns in nq):
            j = i
            # extend to the end of a multi-sentence quote
            while j + 1 < len(S) and norm(" ".join(S[i:j + 1])) and nq not in norm(" ".join(S[i:j + 1])) and \
                    norm(S[j + 1])[:20] in nq:
                j += 1
            return " ".join(S[max(0, i - 1):min(len(S), j + 2)])
    return None


tok = AutoTokenizer.from_pretrained(args.model)
model = AutoModelForSequenceClassification.from_pretrained(args.model)
dev = "cuda" if torch.cuda.is_available() else "cpu"
model.to(dev).eval()
id2label = {int(k): v.lower() for k, v in model.config.id2label.items()}
idx = {lab: next(i for i, l in id2label.items() if l.startswith(lab)) for lab in ("entail", "neutral", "contra")}
print(f"model={args.model} device={dev} labels={id2label}")

done = set()
if os.path.exists(args.output):
    for l in open(args.output, encoding="utf-8"):
        r = json.loads(l)
        done.add((r["instance"], r["source_model"], r["id"]))

cases = [json.loads(l) for l in open(args.input, encoding="utf-8")]
todo = [(c, r) for c in cases for r in c["relations"] if (c["instance"], c["source_model"], r["id"]) not in done]
print(f"{sum(len(c['relations']) for c in cases)} candidates, {len(todo)} remaining")


@torch.no_grad()
def score(pairs):
    out = []
    for i in range(0, len(pairs), args.batch):
        p, h = zip(*pairs[i:i + args.batch])
        enc = tok(list(p), list(h), truncation=True, max_length=384, padding=True, return_tensors="pt").to(dev)
        pr = torch.softmax(model(**enc).logits, dim=-1).cpu().tolist()
        out += [{k: round(row[v], 5) for k, v in idx.items()} for row in pr]
    return out


t0 = time.time()
with open(args.output, "a", encoding="utf-8") as f:
    for n, (c, r) in enumerate(todo, 1):
        s, t = words(r["source"]), words(r["target"])
        hyps = {ty: tpl.format(s=s, t=t, s_=art(s), t_=art(t), S=art(s).capitalize(), T=art(t).capitalize())
                for ty, tpl in TEMPLATES.items()}
        premises = {"quote": r["evidence"] or ""}
        ctx = context(c["text"], r["evidence"])
        if ctx:
            premises["context"] = ctx
        pairs, keys = [], []
        for pk, pv in premises.items():
            for ty, h in hyps.items():
                pairs.append((pv, h)); keys.append((pk, ty))
        sc = score(pairs)
        res = {}
        for (pk, ty), v in zip(keys, sc):
            res.setdefault(pk, {})[ty] = v
        f.write(json.dumps({"instance": c["instance"], "source_model": c["source_model"], "id": r["id"],
                            "quote_found": ctx is not None, "hypotheses": hyps, "scores": res, "nli_model": args.model}) + "\n")
        if n % 25 == 0 or n == len(todo):
            el = time.time() - t0
            print(f"{n}/{len(todo)}  ({el / n:.2f}s/candidate, ~{el / n * (len(todo) - n) / 60:.0f} min left)", flush=True)
print("termine :", args.output)
