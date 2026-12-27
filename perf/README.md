# Serving performance (GuideLLM)

Self-hosted endpoints only (vLLM / llama.cpp server). Hosted APIs with low
free-tier rate limits are measured with `quality/run.py` instead.

```bash
pip install guidellm

# Synchronous baseline + throughput sweep against a vLLM endpoint
guidellm benchmark \
  --target http://localhost:8000 \
  --model Qwen/Qwen4-35B-A3B \
  --profile sweep \
  --data "prompt_tokens=512,output_tokens=256" \
  --output-path results/qwen4-guidellm.json
```

Record with every run: GPU model/VRAM, quantization, vLLM version,
max-model-len, GPU memory utilization, and the exact serve command.
