# Vercel AI Gateway — FREE বড় এজেন্ট মডেলসমূহ

> যাচাই: ১৫ ডিসেম্বর ২০২৬ · উৎস: `https://ai-gateway.vercel.sh/v1/models` (API key লাগে না) + পেজের ভেতরের মডেল ডেটা

> ⚠️ লিংকের `?freeTier=true` আসলে **Free Credit** ফিল্টার (`availableToFreeTier`) — দাম $0 বোঝায় না। নিচের ১ম অংশটাই আসল $0 ফ্রি।

## ✅ FREE — $0 input / $0 output · বড় + agent (reasoning + tool-use, context ≥256K)

| ফ্রি ট্যাগ | মডেল ID | Context | Max output | Input | ZDR / No-training |
|---|---|---:|---:|---|---|
| `FREE` | `subquadratic/subq-savant-1.4` | 4,194,304 | 4,194,304 | text/image/pdf | none / none |
| `FREE` | `reflection/beam-contributor` | 1,048,576 | 131,072 | text | none / none |
| `FREE` | `meta/muse-ember-1.1` | 1,048,576 | 1,048,576 | text/image/pdf | all / all |
| `FREE` | `nvidia/nemotron-3.5-lightning-free` | 1,000,000 | 65,000 | text | none / none |
| `FREE` | `recursive/flint-v1.1` | 262,144 | 262,144 | text | none / none |
| `FREE` | `stealth/glyph-cluster` | 256,000 | 256,000 | text | none / none |

### নোট

- `subquadratic/subq-savant-1.4` — সবচেয়ে বড় context (4M)। Vision/PDF input আছে।
- `reflection/beam-contributor` — Free under **contributor terms** — প্রম্পট/আউটপুট মডেল উন্নয়নে ব্যবহার হতে পারে।
- `meta/muse-ember-1.1` — পেজে tags-এ `free` নেই ও `availableToFreeTier=false`, তবু input/output দাম $0 (API ও পেজ দুটোতেই)। ⚠️ `web_search` আলাদা দামে ($2.5 API pricing-এ) — web search tool চালালে খরচ হতে পারে। ZDR: all, No-training: all (API)।
- `nvidia/nemotron-3.5-lightning-free` — Open-weight, 30B total / 3B active। Provider প্রম্পট/রেসপন্স ধরে রাখতে পারে (description)।
- `recursive/flint-v1.1` — Open-weight MoE, 40B total / 2.5B active, agentic coding-এর জন্য।
- `stealth/glyph-cluster` — Anonymous মডেল, early access — প্রম্পট/আউটপুট provider ধরে রাখবে।

### FREE কিন্তু সাধারণ agent নয় (বাদ দেওয়া)

- `FREE` `subquadratic/subq-snap-1.3` (decision, ctx 393,216) — SubQ Snap 1.3 is Subquadratic's decision model for classification, routing, and scoring across text and images. It answers typed yes/no, multiple-choice, and scale questions about 
- `FREE` `scaledown/toolcall` (chat, ctx 1,000,000) — ScaleDown Toolcall is a task-specific model for tool selection. Given a conversation and up to 64 function tool definitions, it returns exactly one tool call in the OpenAI tool_cal

## 🟡 FREE-CREDIT — পেইড লিস্ট প্রাইস, free tier credit-এ চলবে (63টি)

| ফ্রি-ক্রেডিট ট্যাগ | মডেল ID | Context | Input $/1M | Output $/1M |
|---|---|---:|---:|---:|
| `FREE-CREDIT` | `thinkingmachines/inkling-2-mini` | 1,048,576 | $0.075 | $0.3 |
| `FREE-CREDIT` | `meta/muse-ember` | 1,048,576 | $0.10 | $0.50 |
| `FREE-CREDIT` | `minimax/minimax-m3.1-flash` | 1,048,576 | $0.1 | $0.5 |
| `FREE-CREDIT` | `google/gemini-2.5-flash-lite` | 1,048,576 | $0.1 | $0.4 |
| `FREE-CREDIT` | `xiaomi/mimo-v2.6-flash` | 1,048,576 | $0.14 | $0.28 |
| `FREE-CREDIT` | `nvidia/nemotron-3.5-super-vl` | 1,048,576 | $0.15 | $0.5 |
| `FREE-CREDIT` | `paperinstruments/ultramarine-1-flash` | 1,048,576 | $0.15 | $0.50 |
| `FREE-CREDIT` | `thinkingmachines/inkling-2-small` | 1,048,576 | $0.24 | $0.8 |
| `FREE-CREDIT` | `meituan/longcat-2.5` | 1,048,576 | $0.30 | $1.20 |
| `FREE-CREDIT` | `amazon/ergo-1.0` | 1,048,576 | $0.8 | $2.5 |
| `FREE-CREDIT` | `meta/muse-spark-open` | 1,048,576 | $1.25 | $4.25 |
| `FREE-CREDIT` | `tencent/hy4-flash` | 1,024,000 | $0.07 | $0.281 |
| `FREE-CREDIT` | `alibaba/qwen4-35b-a3b` | 1,000,000 | $0.06 | $0.36 |
| `FREE-CREDIT` | `inception/mercury-3` | 1,000,000 | $0.10 | $0.35 |
| `FREE-CREDIT` | `alibaba/qwen3.5-flash` | 1,000,000 | $0.1 | $0.4 |
| `FREE-CREDIT` | `alibaba/qwen3.8-omni-flash` | 1,000,000 | $0.15 | $0.47 |
| `FREE-CREDIT` | `google/gemini-2.5-flash` | 1,000,000 | $0.3 | $2.5 |
| `FREE-CREDIT` | `minimax/minimax-m2.5` | 1,000,000 | $0.30 | $1.20 |
| `FREE-CREDIT` | `inclusionai/ling-3.1-flash-1019` | 1,000,000 | $0.3 | $0.9 |
| `FREE-CREDIT` | `amazon/nova-2-lite` | 1,000,000 | $0.33 | $2.75 |
| `FREE-CREDIT` | `alibaba/qwen3.5-plus` | 1,000,000 | $0.4 | $2.4 |
| `FREE-CREDIT` | `nvidia/nemotron-3-ultra-550b-a55b` | 1,000,000 | $0.5 | $2.2 |
| `FREE-CREDIT` | `alibaba/qwen3.6-plus` | 1,000,000 | $0.5 | $3 |
| `FREE-CREDIT` | `interfaze/interfaze-beta` | 1,000,000 | $1.5 | $3.5 |
| `FREE-CREDIT` | `alibaba/qwen3.7-flash` | 991,000 | $0.03 | $0.13 |
| `FREE-CREDIT` | `openai/gpt-5-nano` | 400,000 | $0.05 | $0.40 |
| `FREE-CREDIT` | `openai/gpt-5.4-nano` | 400,000 | $0.20 | $1.25 |
| `FREE-CREDIT` | `openai/gpt-5-mini` | 400,000 | $0.25 | $2.0 |
| `FREE-CREDIT` | `openai/gpt-5.1-codex-mini` | 400,000 | $0.25 | $2 |
| `FREE-CREDIT` | `openai/gpt-5.1-thinking` | 400,000 | $1.25 | $10 |
| `FREE-CREDIT` | `openai/gpt-5` | 400,000 | $1.25 | $10.0 |
| `FREE-CREDIT` | `openai/gpt-5.1-codex-max` | 400,000 | $1.25 | $10 |
| `FREE-CREDIT` | `openai/gpt-5.1-codex` | 400,000 | $1.25 | $10 |
| `FREE-CREDIT` | `openai/gpt-5-codex` | 400,000 | $1.25 | $10.0 |
| `FREE-CREDIT` | `openai/gpt-5.2` | 400,000 | $1.75 | $14 |
| `FREE-CREDIT` | `openai/gpt-5.1-thinking-fast` | 400,000 | $2.5 | $20 |
| `FREE-CREDIT` | `openai/gpt-5.2-fast` | 400,000 | $3.5 | $28 |
| `FREE-CREDIT` | `alibaba/qwen3.6-35b-a3b` | 262,144 | $0.10 | $0.90 |
| `FREE-CREDIT` | `google/gemma-4-26b-a4b-it` | 262,144 | $0.13 | $0.4 |
| `FREE-CREDIT` | `tencent/hy3` | 262,144 | $0.132 | $0.528 |
| `FREE-CREDIT` | `inclusionai/ling-3.1-flash` | 262,144 | $0.3 | $0.9 |
| `FREE-CREDIT` | `callstack/apex` | 262,144 | $0.5 | $3 |
| `FREE-CREDIT` | `bytedance/seed-2.1-turbo` | 262,144 | $0.5 | $2.5 |
| `FREE-CREDIT` | `mistral/mistral-medium-3.5` | 262,144 | $1.5 | $7.5 |
| `FREE-CREDIT` | `inclusionai/ling-3.0-flash` | 256,000 | $0.021 | $0.063 |
| `FREE-CREDIT` | `inclusionai/ling-3.0-flash-fin` | 256,000 | $0.075 | $0.22 |
| `FREE-CREDIT` | `inclusionai/ling-3.0-flash-sante` | 256,000 | $0.075 | $0.22 |
| `FREE-CREDIT` | `inclusionai/ling-3.0-flash-vl` | 256,000 | $0.075 | $0.22 |
| `FREE-CREDIT` | `nvidia/nemotron-3-super-120b-a12b` | 256,000 | $0.15 | $0.65 |
| `FREE-CREDIT` | `stepfun/step-3.7-flash` | 256,000 | $0.2 | $1.15 |
| `FREE-CREDIT` | `alibaba/qwen3.6-27b` | 256,000 | $0.6 | $3.6 |
| `FREE-CREDIT` | `moonshotai/kimi-k2.7-code` | 256,000 | $0.95 | $4 |
| `FREE-CREDIT` | `thinkingmachines/inkling` | 256,000 | $1 | $4.05 |
| `FREE-CREDIT` | `minimax/minimax-m2.7` | 204,800 | $0.3 | $1.2 |
| `FREE-CREDIT` | `minimax/minimax-m2.1` | 204,800 | $0.3 | $1.2 |
| `FREE-CREDIT` | `zai/glm-4.7` | 204,800 | $0.4 | $1.75 |
| `FREE-CREDIT` | `zai/glm-4.6` | 204,800 | $0.6 | $2.2 |
| `FREE-CREDIT` | `zai/glm-4.7-flashx` | 200,000 | $0.06 | $0.4 |
| `FREE-CREDIT` | `zai/glm-4.7-flash` | 200,000 | $0.07 | $0.4 |
| `FREE-CREDIT` | `openai/o3-mini` | 200,000 | $1.1 | $4.4 |
| `FREE-CREDIT` | `openai/o4-mini` | 200,000 | $1.1 | $4.4 |
| `FREE-CREDIT` | `zai/glm-5v-turbo` | 200,000 | $1.2 | $4 |
| `FREE-CREDIT` | `openai/o1` | 200,000 | $15.0 | $60.0 |

## ❌ ফ্রি নয়
Flagship পেইড মডেল (`anthropic/claude-opus-5.5` $4/$20, `openai/gpt-6.2-sol` $2/$10, `google/gemini-4-carbon` $4/$20 ইত্যাদি) — `availableToFreeTier=false`।

## পদ্ধতি
- FREE: API ও পেজ দুটোতেই input+output দাম `0`।
- বড়+agent: `type=chat`, `reasoning`+`tool-use` tags, context ≥200K।
- পুনরায় চালাতে: `python3 reports/gen_vercel_free_models.py`

