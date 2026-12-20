# Unicorntail v2

Unicorntail helps coding agents make smaller changes and decide when a task needs a stronger model. It works as a skill for Codex and Claude Code or as plain Markdown instructions.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
  <img alt="Three strands weaving into a single line — two rule systems merged into one." src="assets/banner-light.svg" width="100%">
</picture>

## Routing benchmark · December 2026

**12/12 tasks passed at 78% lower estimated cost** than assigning models by task complexity. Without cache discounts, estimated savings were **41%**.

We made 24 OpenAI calls, one each to GPT-6.2 Sol and GPT-6.2 Astra on eight SQLite queries and four scheduling problems. Sol solved all eight SQL tasks and two schedules. Independent checks caught both scheduling failures, and Astra solved them. The checked policy counts both attempts on those tasks.

| Policy | Passed | Calls | Estimated cost | Without caching |
|---|---:|---:|---:|---:|
| Sol only | 10/12 | 12 | $0.0893 | $0.7546 |
| **Sol first, escalate on failed checks** | **12/12** | **14** | **$0.1466** | **$1.1992** |
| Assign by complexity | 12/12 | 12 | $0.6652 | $2.0486 |
| Astra only | 12/12 | 12 | $1.3212 | $2.6763 |

The complexity baseline assigned four harder queries and all four schedules to Astra. We replayed SQL routing from recorded answers and checked schedules live before escalation. The checker rejected one schedule that took 16 time units when 14 was achievable and another that needed three workers when only two were available.

We applied [OpenAI standard rates](https://developers.openai.com/codex/pricing/) to recorded tokens. Sol had more cache hits. All 24 calls together cost an estimated $1.4104, including controls. The estimates exclude verification and review time. This small benchmark covers tasks with reliable checks, so savings may differ on open-ended work.

[Read the methodology and per-task results](evals/routing/README.md) · [SQL responses](evals/routing/live.jsonl) · [Scheduling responses](evals/routing/schedule-live.jsonl)

Recompute the tables offline from the repository root with Python 3.11+ and SQLite 3.40+.

```sh
python3 -B bin/routing_report.py
```

## Quick start

Install the [skill](SKILL.md) by copying `SKILL.md`, `rules.md`, `routing.md` and `LICENSE` together into a folder named `unicorntail` in your agent's skills directory. For Codex use `~/.codex/skills/unicorntail/`. For Claude Code use `~/.claude/skills/unicorntail/`.

Start a new session and try “Use Unicorntail to review this change and check its callers.” For a routing-only trial, ask “Which tier would you use for this task and how would you verify it? Don’t delegate.”

If you prefer standing instructions, copy [rules.md](rules.md) and [routing.md](routing.md) into your project's `AGENTS.md` or `CLAUDE.md` instead. Use one installation method to avoid loading the rules twice.

## How routing works

Keep the user’s chosen model in charge. A typo stays inline. A repository-wide inventory can go to an economy worker. Send a self-contained explanation or routine implementation to a standard worker, and reserve a stronger worker for complex planned changes that lack cheap verification. For reversible tasks with a reliable check, try a less expensive capable model first and escalate once if needed. The main thread checks the result.

Map the tiers to models your host actually offers. For example, a Claude setup might use Haiku, Sonnet and Opus. An OpenAI setup might use GPT Reserve for inventory and GPT-6.2 Sol for routine changes, keeping harder work with the main model when no stronger worker is authorized. These are configuration examples. The benchmark above tested Sol and Astra only.

The instructions never install a router or change providers. If your host cannot select workers, the agent works inline. Explicit limits on model choice, spending and delegation take precedence.

## What changed in the coding rules

A missing price should appear blank in a CSV export. The receipt should still say “Pending.” V1 always pushed the agent toward the shared formatter. V2 asks which callers need different behavior first.

```js
const csv = item.cents == null ? '' : price(item.cents);
```

That one line keeps zero valid and leaves the receipt alone. A defect common to both callers still belongs in the formatter.

- Honor requested APIs, tests and output formats before simplifying.
- Stop when existing behavior already meets the requirement. Otherwise reuse project conventions, platform features or installed packages first.
- Keep validation and authorization. A one-time database claim and its dependent writes must succeed or roll back together.
- Mark a real shortcut once with `ponytail:`. Report checks actually run.

The [coding rules](rules.md) take 1,980 bytes, down from 3,209 in [v1](evals/arms/unicorntail-v1.md). Adding the 1,060-byte [routing section](routing.md) brings the total to 3,040 bytes before the separator. Inspired by [Ponytail](https://github.com/DietrichGebert/ponytail), including its emphasis on following a change through affected callers and testing the result.

## Earlier v1 and v2 comparison

| OpenAI model | Routing v1 → v2 | Coding v1 → v2 | Output tokens v1 → v2 |
|---|---:|---:|---:|
| GPT Reserve | 9 → 11 of 12 | 11 → 12 of 14 | 2,253 → 2,450 |
| GPT-6.2 Sol | 10 → 11 of 12 | 13 → 13 of 14 | 2,414 → 2,043 |
| **Total** | **19 → 22 of 24** | **24 → 25 of 28** | **4,667 → 4,493** |

V2 matched three more routing decisions and passed one more coding case. Output fell 3.7% overall and rose 8.7% on Reserve. These are single samples on tasks used during development. Routing measures simulated choices. No cost savings or Claude results are implied.

[View the protocol and per-answer evidence](evals/v2/README.md). The [July Claude results](docs/v1.md) and [launch report](docs/report.html) cover the original rules only.

## Run the original eight cases with Claude

```bash
# Free preview from the repo root. No Claude CLI or credentials needed.
bin/run-evals.sh --dry-run both 3
```

The preview checks the cases and reports the expected cost in model calls. Eight cases × three runs × two arms gives 48 answers and up to 48 grades.

**The following commands spend money.** Run one with an authenticated Claude CLI. Each answer and each grade uses a separate call.

```bash
bin/run-evals.sh both 1 modal    # compare one case with and without rules (~4 calls)
bin/run-evals.sh with 3          # test this checkout's rules.md
UNICORNTAIL_RULES=evals/arms/ponytail-v4.8.4-rules.md bin/run-evals.sh with 3
```

Both models default to Haiku. Set `UNICORNTAIL_MODEL` for the subject and `UNICORNTAIL_JUDGE_MODEL` for the judge. Results go to `evals/results/<timestamp>/results.tsv`. A failed CLI call or missing pass flag returns a nonzero exit status. A completed grade of `false` counts as a failed case in the report.

**Baseline caveat.** The `without` arm skips the extra prompt. Claude can still load standing instructions. For a clean comparison, run in an environment where the ladder is absent from global and project instructions. The July 5 baseline predates global installation.

Run the offline runner tests with `python3 -B -m unittest discover -s tests`. See the [launch report](docs/report.html) for methodology.
