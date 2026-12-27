#!/usr/bin/env python3
"""Merge quality/run.py result JSONs into a markdown comparison table."""
import json, sys

def fmt(v, nd=3):
    return "-" if v is None else f"{v:.{nd}f}"

rows = []
for path in sys.argv[1:]:
    with open(path) as f:
        s = json.load(f)["summary"]
    rows.append(s)

print("| Model | Score | TTFT p50 (s) | tok/s p50 | E2E p50 (s) | Cost/task (USD) | Errors |")
print("|---|---|---|---|---|---|---|")
for s in rows:
    print("| {model} | {score} | {ttft} | {tps} | {e2e} | {cost} | {err} |".format(
        model=s["model"],
        score=fmt(s.get("score_mean"), 2),
        ttft=fmt((s.get("ttft_s") or {}).get("p50")),
        tps=fmt((s.get("tok_per_s") or {}).get("p50"), 1),
        e2e=fmt((s.get("e2e_s") or {}).get("p50")),
        cost=fmt(s.get("cost_usd_per_task"), 6),
        err=s.get("errors", 0),
    ))
