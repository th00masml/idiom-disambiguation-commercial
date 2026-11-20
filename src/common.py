"""Shared helpers: model calls (local + commercial), text ops, AUC, bootstrap."""
import json
import math
import os
import re
import subprocess
import urllib.request

import numpy as np

OLLAMA_URL = "http://localhost:11434/api/generate"
LOCAL_MODEL = "qwen2.5:14b"
COMM_MODEL = "claude-sonnet-5"

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data/raw")
DERIVED = os.path.join(ROOT, "data/derived")
OUT = os.path.join(ROOT, "outputs")
MAGPIE = os.path.join(RAW, "MAGPIE_filtered_split_typebased.jsonl")

_TOK = re.compile(r"[a-z0-9']+")


def tokens(s):
    return _TOK.findall((s or "").lower())


def token_f1(a, b):
    """Bag-of-tokens F1 between two strings (memorization probe scorer)."""
    A, B = tokens(a), tokens(b)
    if not A or not B:
        return 0.0
    from collections import Counter
    ca, cb = Counter(A), Counter(B)
    overlap = sum((ca & cb).values())
    if overlap == 0:
        return 0.0
    p, r = overlap / len(A), overlap / len(B)
    return 2 * p * r / (p + r)


# ---- MAGPIE access -------------------------------------------------------

def load_magpie(path=MAGPIE):
    """Filtered MAGPIE rows. context[2] is the sentence carrying the PIE."""
    if not os.path.exists(path):
        raise SystemExit(
            f"missing {path}\nDownload (CC-BY 4.0):\n  curl -L -o {path} \\\n"
            "    https://raw.githubusercontent.com/hslh/magpie-corpus/master/"
            "MAGPIE_filtered_split_typebased.jsonl")
    rows = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        if r.get("confidence", 0) >= 0.75 and r.get("label") in ("i", "l"):
            rows.append(r)
    return rows


def target_sentence(row):
    return row["context"][2]


def marked_sentence(row):
    """Target sentence with the PIE tokens wrapped in [[ ]]."""
    s = target_sentence(row)
    spans = sorted(row["offsets"])
    out, prev = [], 0
    for a, b in spans:
        if a < prev or b > len(s):
            continue
        out.append(s[prev:a])
        out.append("[[" + s[a:b] + "]]")
        prev = b
    out.append(s[prev:])
    return "".join(out)


def window(row):
    """The three-sentence window every scorer sees: before / target / after."""
    return {
        "before": row["context"][1],
        "target": marked_sentence(row),
        "after": row["context"][3],
    }


def window_text(row):
    w = window(row)
    return " ".join((w["before"], w["target"], w["after"]))


# ---- models --------------------------------------------------------------

def generate_local(prompt, seed=7, num_predict=8, temperature=0.0, timeout=180):
    body = {
        "model": LOCAL_MODEL, "prompt": prompt, "stream": False,
        "options": {"temperature": temperature, "seed": seed,
                    "num_predict": num_predict, "top_p": 1.0},
    }
    req = urllib.request.Request(
        OLLAMA_URL, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["response"], {}


def generate_comm(prompt, system=None, model=COMM_MODEL, timeout=180):
    """Authenticated Claude CLI in print mode. Returns (text, meta) where meta
    carries the CLI-reported cost and latency -- the commercial case in
    COMMERCIAL.md is computed from these, not assumed."""
    cmd = ["claude", "-p", "--model", model, "--allowedTools", "",
           "--output-format", "json"]
    if system:
        cmd += ["--append-system-prompt", system]
    cmd += [prompt]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    try:
        d = json.loads(r.stdout)
    except (json.JSONDecodeError, ValueError):
        return (r.stdout or "").strip(), {}
    u = d.get("usage") or {}
    return str(d.get("result", "")).strip(), {
        "cost_usd": d.get("total_cost_usd"),
        "duration_ms": d.get("duration_ms"),
        "in_tok": u.get("input_tokens"),
        "out_tok": u.get("output_tokens"),
        "cache_read_tok": u.get("cache_read_input_tokens"),
        "cache_create_tok": u.get("cache_creation_input_tokens"),
    }


def generate_comm_api(prompt, system=None, model=None, timeout=60):
    """Direct Messages API call: temperature 0, no agent harness, so the input
    is the task only (~350 tokens) instead of ~28k tokens of CLI system prompt.
    Needs ANTHROPIC_API_KEY. Model id comes from CLAUDE_API_MODEL (default
    COMM_MODEL). Cost is not reported by the API; tokens are, so price it from
    the published rate card at analysis time."""
    import time
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY is not set")
    body = {"model": model or os.environ.get("CLAUDE_API_MODEL", COMM_MODEL),
            "max_tokens": 8, "temperature": 0.0,
            "messages": [{"role": "user", "content": prompt}]}
    if system:
        body["system"] = system
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    u = d.get("usage") or {}
    text = "".join(b.get("text", "") for b in d.get("content", []))
    return text.strip(), {"duration_ms": round((time.time() - t0) * 1000),
                          "in_tok": u.get("input_tokens"),
                          "out_tok": u.get("output_tokens"),
                          "model": d.get("model")}


def parse_score(s):
    m = re.search(r"(0?\.\d+|1(?:\.0+)?|0|1)", (s or "").strip())
    if not m:
        return None
    try:
        return max(0.0, min(1.0, float(m.group(1))))
    except ValueError:
        return None


# ---- metrics -------------------------------------------------------------

def roc_auc(labels, scores):
    labels = np.asarray(labels)
    scores = np.asarray(scores, dtype=np.float64)
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty(len(scores), dtype=np.float64)
    s = scores[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    n_pos = int(labels.sum())
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    u = ranks[labels == 1].sum() - n_pos * (n_pos + 1) / 2.0
    return float(u / (n_pos * n_neg))


def bootstrap_auc_ci(labels, scores, n_boot=1000, seed=0):
    rng = np.random.default_rng(seed)
    labels, scores = np.asarray(labels), np.asarray(scores)
    n, out = len(labels), []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        lb = labels[idx]
        if lb.sum() in (0, len(lb)):
            continue
        out.append(roc_auc(lb, scores[idx]))
    out = np.array(out)
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def paired_delta_ci(labels, scores_a, scores_b, n_boot=2000, seed=0):
    """CI for AUC(b) - AUC(a) on the same items."""
    rng = np.random.default_rng(seed)
    labels = np.asarray(labels)
    sa, sb = np.asarray(scores_a), np.asarray(scores_b)
    obs = roc_auc(labels, sb) - roc_auc(labels, sa)
    n, d = len(labels), []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        lb = labels[idx]
        if lb.sum() in (0, len(lb)):
            continue
        d.append(roc_auc(lb, sb[idx]) - roc_auc(lb, sa[idx]))
    d = np.array(d)
    return (obs, float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5)),
            float((d <= 0).mean()))


def save_scores(name, items, scores, extra=None):
    labels = [it["label"] for it in items]
    auc = roc_auc(labels, scores)
    lo, hi = bootstrap_auc_ci(labels, scores)
    rec = {"method": name, "auc": auc, "ci95": [lo, hi],
           "iid": [it["iid"] for it in items], "labels": labels,
           "scores": [float(s) for s in scores]}
    if extra:
        rec.update(extra)
    os.makedirs(OUT, exist_ok=True)
    json.dump(rec, open(os.path.join(OUT, f"scores_{name}.json"), "w"))
    print(f"{name}: AUC={auc:.4f} [{lo:.4f},{hi:.4f}]")
    return rec
