# LLM Inference Benchmark

Self-hosted open-weight models vs hosted APIs, measured with one workload.

- **Self-hosted**: Qwen4-35B-A3B on L40S/A100-class GPUs via vLLM / llama.cpp
  (quantization sweep Q4 / Q8 / FP8), serving performance measured with
  [GuideLLM](https://github.com/vllm-project/guidellm).
- **Hosted API**: Gemini API model family (free-tier models), measured with the
  quality/latency harness in `quality/`.
- **Report**: speed (TTFT, output tok/s, p50/p95 latency), answer quality on a
  fixed task set, and cost per task (official API prices vs GPU-hour amortization).

## Layout

- `quality/` — thin harness: streaming TTFT/tok-s timing, fixed task set,
  rule-based scoring, unified JSON output. Works against any
  OpenAI-compatible endpoint (vLLM, llama.cpp server, Gemini OpenAI-compat).
- `perf/` — GuideLLM configs for serving load tests against self-hosted endpoints.
- `report/` — merges quality + perf results into comparison tables.
- `results/` — raw JSON results, one file per run.

## Quick start

```bash
# Gemini API (OpenAI-compatible endpoint)
export OPENAI_API_KEY=<gemini-api-key>
python quality/run.py --base-url https://generativelanguage.googleapis.com/v1beta/openai/ \
    --model gemini-3.6-flash --tasks quality/tasks.jsonl --out results/gemini-3.6-flash.json

# Self-hosted vLLM
python quality/run.py --base-url http://localhost:8000/v1 \
    --model Qwen/Qwen4-35B-A3B --tasks quality/tasks.jsonl --out results/qwen4-vllm.json

python report/compare.py results/*.json
```

## Acknowledgements

GPU credits for the self-hosted benchmarks were provided by
[CloudRift](https://www.cloudrift.ai) through its AI Grant program.
