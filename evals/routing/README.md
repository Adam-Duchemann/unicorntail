# Routing with independent checks

Sol with independent checks passed **12/12** at an estimated **$0.1466**, including both fallback calls. That was **78% less** than the complexity-based comparison and **89% less** than always using Astra. Sol benefited from more cached input. With all input priced as uncached, those savings drop to **41%** and **55%**, respectively.

Sol alone passed 10/12. Both failures came from scheduling. It missed the 14-unit optimum on the first task and required three workers at time 6 on the fourth. Astra solved both. On scheduling alone, the checked policy saved 22% compared with Astra, or 21% without cache discounts. Across all 24 experimental calls, including controls, estimated usage was $1.4104.

## All tasks

| Policy | Calls | Passed | Estimated USD | No-cache USD |
|---|---:|---:|---:|---:|
| Astra only | 12 | 12/12 | 1.3212 | 2.6763 |
| Sol only | 12 | 10/12 | 0.0893 | 0.7546 |
| Complexity routing | 12 | 12/12 | 0.6652 | 2.0486 |
| Sol with checks | 14 | 12/12 | 0.1466 | 1.1992 |

## SQLite

| Policy | Calls | Passed | Estimated USD | No-cache USD |
|---|---:|---:|---:|---:|
| Astra only | 8 | 8/8 | 1.2101 | 1.7909 |
| Sol only | 8 | 8/8 | 0.0604 | 0.5040 |
| Complexity routing | 8 | 8/8 | 0.5542 | 1.1632 |
| Sol with checks | 8 | 8/8 | 0.0604 | 0.5040 |

## Scheduling

| Policy | Calls | Passed | Estimated USD | No-cache USD |
|---|---:|---:|---:|---:|
| Astra only | 4 | 4/4 | 0.1110 | 0.8854 |
| Sol only | 4 | 2/4 | 0.0288 | 0.2506 |
| Complexity routing | 4 | 4/4 | 0.1110 | 0.8854 |
| Sol with checks | 6 | 4/4 | 0.0862 | 0.6952 |

## Individual results

| Task | Sol | Astra | Selected after check | Sol USD | Astra USD |
|---|---:|---:|---|---:|---:|
| latest | 50/50 | 50/50 | Sol | 0.0069 | 0.2189 |
| islands | 50/50 | 50/50 | Sol | 0.0078 | 0.2231 |
| rank | 50/50 | 50/50 | Sol | 0.0069 | 0.2188 |
| streak | 50/50 | 50/50 | Sol | 0.0081 | 0.2234 |
| asof | 50/50 | 50/50 | Sol | 0.0071 | 0.2195 |
| capacity | 50/50 | 50/50 | Sol | 0.0082 | 0.0311 |
| window | 50/50 | 50/50 | Sol | 0.0069 | 0.0265 |
| fifo | 50/50 | 50/50 | Sol | 0.0085 | 0.0488 |
| Schedule 1 (optimum 14) | Fail | Pass | Sol → Astra | 0.0059 | 0.0298 |
| Schedule 2 (optimum 18) | Pass | Pass | Sol | 0.0081 | 0.0250 |
| Schedule 3 (optimum 22) | Pass | Pass | Sol | 0.0089 | 0.0287 |
| Schedule 4 (optimum 24) | Fail | Pass | Sol → Astra | 0.0060 | 0.0275 |

## How it works

The [updated guidance](../../routing.md) makes the availability of an independent check part of model selection. The [previous guidance](previous.md) prioritized complexity. We mapped that guidance to Sol for latest, rank, asof and window, and Astra for the four more complex SQL tasks and all four scheduling tasks. This is a declared interpretation of the previous guidance. Neither model chose its own tier.

The [SQL plan](plan.md) was written before the run. Each of the [eight tasks](tasks.json) received a separate GPT-6.2 Sol call and a separate GPT-6.2 Astra call with the same [coding rules](../../rules.md) and prompt. We alternated order, inspected the [queries and usage](live.jsonl) and graded offline. Sol passes the initial check only if all five development fixtures pass. The chosen query then has to pass 50 separately seeded fixtures, including duplicates, ties, missing values and overlapping intervals. SQL policy costs replay the recorded calls. Tests use read-only SQLite in memory and compare row multisets against [Python reference implementations](../../bin/sql_checks.py). Test data can miss failures on other inputs.

The [scheduling extension](schedules.json) was added separately to exercise fallback. For each two-worker scheduling problem, we asked Sol for start times, then checked the returned data before calling Astra. The [solver](../../bin/schedules.py) enumerates feasible assignments at completion events with memoization. It checks duration, precedence, worker capacity and exact optimality. A failed Sol result triggered escalation. When Sol passed, Astra ran only for comparison. See the [responses and usage](schedule-live.jsonl). Scheduling uses an exact oracle, so there is no separate test split. The solver already computes the optimum. This is a checkable proxy for routing under constraints, and a deterministic scheduler would be preferable in production.

## Cost interpretation

All 24 calls used Codex CLI at low effort. The [OpenAI standard-speed rate card](https://developers.openai.com/codex/pricing/) lists USD per million uncached input, cached input and output tokens of $2, $0.10 and $10 for GPT-6.2 Sol, and $8, $0.40 and $40 for GPT-6.2 Astra. Output includes reasoning. We subtract cached tokens from input before applying the uncached price. No-cache estimates bill all input at the uncached rate.

The experiment paid the usage cost of both arms. Policy totals include only the calls a policy would need. These are rate-card estimates from observed token usage, not subscription charges. Removing control calls could change caching. Local verification, latency and human review are excluded. These small samples cover bounded tasks with unusually good checks. They do not establish a general savings rate for repository work.

## Reproduce offline

From the repository root with Python 3.11+ and SQLite 3.40+, run the following on the reviewed artifacts. Inspect new SQL before running it. The SQLite restrictions are not a general sandbox.

```sh
python3 -B -m unittest discover -s tests
python3 -B bin/routing_report.py
```

Live commands spend OpenAI quota. Use fresh paths for new prompts and resume only matching runs. For a policy-only scheduling run, append `--policy-only` to omit successful cases' Astra controls.

```sh
python3 -B bin/routebench.py --collect sql-new.jsonl
python3 -B bin/routebench.py --score sql-new.jsonl
python3 -B bin/schedules.py --collect schedules-new.jsonl
```
