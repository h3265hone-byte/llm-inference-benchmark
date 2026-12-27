#!/usr/bin/env python3
"""Quality + latency harness for any OpenAI-compatible chat endpoint.

Measures per task: TTFT, output tok/s, end-to-end latency, token usage,
and rule-based score. Writes unified JSON for report/compare.py.
No third-party deps (stdlib only).
"""
import argparse, json, os, re, statistics, sys, time, urllib.request

def stream_chat(base_url, api_key, model, prompt, max_tokens, temperature):
    url = base_url.rstrip("/") + "/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
    }).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    })
    t0 = time.perf_counter()
    ttft = None
    chunks = []
    usage = None
    with urllib.request.urlopen(req, timeout=600) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except json.JSONDecodeError:
                continue
            if obj.get("usage"):
                usage = obj["usage"]
            for choice in obj.get("choices", []):
                delta = choice.get("delta", {}).get("content") or ""
                if delta:
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                    chunks.append(delta)
    e2e = time.perf_counter() - t0
    text = "".join(chunks)
    out_tokens = (usage or {}).get("completion_tokens")
    if out_tokens is None:
        out_tokens = max(1, len(text) // 4)  # rough fallback, flagged in output
        usage_estimated = True
    else:
        usage_estimated = False
    decode_time = max(e2e - (ttft or e2e), 1e-9)
    return {
        "text": text,
        "ttft_s": ttft,
        "e2e_s": e2e,
        "output_tokens": out_tokens,
        "input_tokens": (usage or {}).get("prompt_tokens"),
        "usage_estimated": usage_estimated,
        "tok_per_s": out_tokens / decode_time if ttft is not None else None,
    }

def score(task, text):
    kind = task.get("check", {}).get("type", "contains")
    expect = task.get("check", {}).get("expect", "")
    if kind == "exact_number":
        nums = re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
        return 1.0 if nums and abs(float(nums[-1]) - float(expect)) < 1e-6 else 0.0
    if kind == "regex":
        return 1.0 if re.search(expect, text, re.S) else 0.0
    if kind == "contains_all":
        return 1.0 if all(s.lower() in text.lower() for s in expect) else 0.0
    return 1.0 if str(expect).lower() in text.lower() else 0.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--tasks", default="quality/tasks.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY")
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--price-in", type=float, default=None, help="USD per 1M input tokens")
    ap.add_argument("--price-out", type=float, default=None, help="USD per 1M output tokens")
    args = ap.parse_args()

    api_key = os.environ.get(args.api_key_env, "")
    tasks = [json.loads(l) for l in open(args.tasks) if l.strip()]
    rows = []
    for task in tasks:
        for i in range(args.repeat):
            try:
                r = stream_chat(args.base_url, api_key, args.model,
                                task["prompt"], args.max_tokens, args.temperature)
                r["score"] = score(task, r["text"])
                r["error"] = None
            except Exception as e:
                r = {"text": "", "ttft_s": None, "e2e_s": None, "output_tokens": 0,
                     "input_tokens": None, "usage_estimated": False,
                     "tok_per_s": None, "score": 0.0, "error": str(e)}
            r.update({"task_id": task["id"], "category": task.get("category", ""),
                      "repeat": i})
            rows.append(r)
            print(f"{task['id']}#{i} score={r['score']} ttft={r['ttft_s']} "
                  f"tok/s={r['tok_per_s']} err={r['error']}", flush=True)

    def agg(key):
        vals = [r[key] for r in rows if r.get(key) is not None]
        if not vals:
            return None
        vals.sort()
        return {"mean": statistics.mean(vals),
                "p50": vals[len(vals)//2],
                "p95": vals[min(len(vals)-1, int(len(vals)*0.95))]}
    cost = None
    if args.price_in is not None and args.price_out is not None:
        cost = sum(((r["input_tokens"] or 0) * args.price_in +
                    (r["output_tokens"] or 0) * args.price_out) / 1e6 for r in rows)
    summary = {
        "model": args.model, "base_url": args.base_url,
        "n_tasks": len(tasks), "repeat": args.repeat,
        "score_mean": statistics.mean([r["score"] for r in rows]) if rows else None,
        "ttft_s": agg("ttft_s"), "e2e_s": agg("e2e_s"), "tok_per_s": agg("tok_per_s"),
        "cost_usd_total": cost,
        "cost_usd_per_task": cost / len(rows) if cost is not None and rows else None,
        "errors": sum(1 for r in rows if r["error"]),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    with open(args.out, "w") as f:
        json.dump({"summary": summary, "rows": rows}, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
