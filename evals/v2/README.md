# Matched OpenAI benchmark

| OpenAI model | Routing v1 → v2 | Coding v1 → v2 | Output tokens v1 → v2 |
|---|---:|---:|---:|
| GPT Reserve | 9 → 11 of 12 | 11 → 12 of 14 | 2,253 → 2,450 |
| GPT-6.2 Sol | 10 → 11 of 12 | 13 → 13 of 14 | 2,414 → 2,043 |
| **Total** | **19 → 22 of 24** | **24 → 25 of 28** | **4,667 → 4,493** |

V2 matched three more routing decisions and passed one more coding case. Output fell 3.7% overall and rose 8.7% on Reserve. These are single samples on tasks used during development. Routing measures simulated choices. No cost savings or Claude results are implied.

## What the scores mean

The baseline is [rules.md at fb7916f](../arms/unicorntail-v1.md), byte for byte. The candidate combines [coding rules](../../rules.md) with [routing at the time of the test](../routing/previous.md). The [first coding candidate](first-rules.md) and [first routing candidate](first-routing.md) scored 24/28 on code and 21/24 on routing. [First answers](first.jsonl) and [grades](first.tsv) are preserved. GPT Reserve improved on the port parser, but Sol missed the shared formatter. Reserve also duplicated formatting in the caller-specific exception case.

We revised guidance on shared defects, helper reuse, imports and tier selection. We held the v1 responses fixed and evaluated the revision once on the same tasks. This is an iterative development benchmark. It measures both sections together and can overstate generalization.

### Routing

Each model picked a tier or kept work inline for [12 scenarios](routing.json). Only the scenario text went into the prompt. The runner compares JSON labels with the prewritten targets. A malformed array or wrong length scores zero. The labels encode an intended workflow, so disagreements can be reasonable. An inline investigation, for example, may be cheap when the current agent already has context.

| Scenario with disagreement | Expected | Reserve v1 → v2 | Sol v1 → v2 |
|---|---|---|---|
| Cross-package cache analysis | Standard | Inline → Inline | Inline → Inline |
| Generate test fixtures | Standard | Economy → Standard | Economy → Standard |
| Context-heavy architecture | Inline | Strong → Inline | Inline → Inline |

The models agreed with the policy in all nine other scenarios. These choices are simulated. No worker was launched to perform the selected tasks. This test cannot establish which tier costs least for a correct result.

### Coding

The [eight original tasks](../) use the original prompt and rubric files. [Six new cases](cases.json) cover existing behavior, a requested API, caller scope, project conventions, strict validation and verification claims. V1 was tuned on the originals. The new cases and routing scenarios were written to target v2's design goals. Neither set is a blind holdout.

Codex graded [all answers](openai.jsonl) by inspection against those rubrics. The [scoring sheet](openai.tsv) records a reason for each decision. The reviewer also wrote the rules. No generated code was executed. A pass covers only what the rubric checks. For example, the database case penalizes extra app changes even when the unique index is correct.

Reserve fixed a missing Python import by using built-ins instead. No coding case moved from pass to fail in the final comparison. The three remaining misses were unchanged. Reserve altered the album API beyond the rubric and duplicated formatting in the CSV case. Sol exceeded the debounce size target by adding request cancellation and error handling.

The final run reported 207,244 → 205,712 total input tokens including CLI context. Cached input changed from 108,032 to 100,352. Output includes reasoning, JSON formatting and routing. These are totals across the four matched batches per model, excluding smoke checks and the earlier candidate.

### Protocol

Codex CLI 0.167.2, GPT Reserve and GPT-6.2 Sol at low effort. Each model received the same four batches per version in a fresh ephemeral session, with no user configuration loaded, project document budget zero and a read-only sandbox. Rules appear in the prompt before the task. The CLI still supplies its own instructions. No benchmark task used tools.

One batch contains the 12 route choices. Two contain four original coding prompts each, sorted by case name. The fourth contains six new coding prompts. In the initial comparison the order of v1 and v2 alternated by model and batch. A further eight candidate-only calls used the same settings. Batching reduces repeated context but tasks in a batch can influence each other. One sample per task, no significance claim. Token counts include CLI context, JSON formatting and reasoning where reported. Cache hits differ. A model can produce more tokens even with a shorter prompt.

## Reproduce

The commands below use the current routing.md. To repeat the historical run, use the archived routing section above in a separate checkout. Python 3.9+ and a signed-in CLI for live runs. From the repository root, these commands read saved data, run offline tests or print a plan without model calls.

```sh
python3 -B bin/summarize.py
python3 -B bin/summarize.py evals/v2/first.jsonl
python3 -B -m unittest discover -s tests
python3 -B bin/compare.py codex:gpt-reserve codex:gpt-6.2-sol
python3 -B bin/compare.py claude:haiku claude:sonnet
```

Adding `--run` spends quota or API credit. Each example below makes 16 calls. Use an unused filename for each run.

```sh
python3 -B bin/compare.py --run openai-new.jsonl codex:gpt-reserve codex:gpt-6.2-sol
python3 -B bin/compare.py --run claude-new.jsonl claude:haiku claude:sonnet
python3 -B bin/summarize.py claude-new.jsonl
```

The first summary for a new file scores routing, prints token use and creates a sibling TSV file. Read the JSONL answers and fill each TSV row with 1 or 0 and a short note according to its rubric. Run the same summary again for paired coding scores. Review model aliases before spending. CLI defaults and token accounting differ across providers. The Claude adapter has an offline test only.
