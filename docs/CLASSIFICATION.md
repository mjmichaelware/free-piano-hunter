# Classification

The built-in classifier is meant to run unattended. An optional LLM can refine a result, but it stays off unless you enable it.

## Target

Keep listings that are:

- Free (Craigslist `zip` category, price `0`, or “free” wording that is not “free delivery”)
- Electric, digital, or electronic, **or** a catalog model that qualifies
- 88-key or full-size
- Weighted, hammer action, graded hammer, GHA, or progressive hammer

## Reject

- Acoustic uprights, spinets, consoles, and grands unless the text also says electric/digital
- 25–76 key boards and mini keys
- Unweighted, synth-action, or semi-weighted boards
- Accessories: bench, stand, cover, pedals, books, headphones, power supplies
- Toy or children's keyboards
- Catalog models that are known not to qualify (for example Yamaha PSR-E373, Casio CT-S1, Alesis Recital semi-weighted)

## Status values

| Status | Meaning |
| --- | --- |
| `match` | Free, 88 keys, and weighted/hammer action confirmed by text or the model table |
| `possible` | Free piano/keyboard, but key count or action is still unclear |
| `near_miss` | Paid listing that otherwise looks like the target (`--near-misses`) |
| `rejected` | Out of scope |

By default only `match` listings trigger alerts. Add `"possible"` to `classify.alert_on` if you want a human to review borderline ads.

## Model table

`src/free_piano_hunter/data/models.json` maps common model names and aliases to key count and action type. Longer aliases win, so “Recital Pro” is not treated as the semi-weighted “Recital”.

Try a title locally:

```sh
.venv/bin/free-piano-hunter classify "Casio Privia PX-160" --description "88 weighted keys, free"
.venv/bin/free-piano-hunter classify "Free upright piano" --description "Needs tuning"
.venv/bin/free-piano-hunter classify "Yamaha PSR-E373 61-key"
```

## Optional LLM

When `classify.llm_enabled` is true, the scanner sends the title, description, and built-in result to:

- OpenAI or any OpenAI-compatible `/chat/completions` endpoint
- Google Gemini `generateContent`
- xAI (`https://api.x.ai/v1`)
- Local Ollama (`http://127.0.0.1:11434/v1`)

If the LLM call fails, the built-in result is kept and the error is recorded in the reasons list.
