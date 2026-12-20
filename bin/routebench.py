"""One independent OpenAI CLI call per task and model. Score separately offline."""
import argparse
import json
from pathlib import Path
from compare import ROOT, call
from sql_checks import check

DATA = ROOT / "evals/routing"
TASKS = json.loads((DATA / "tasks.json").read_text())
STRONG = {"islands", "streak", "capacity", "fifo"}


def choose(passed):
    return "sol" if passed else "astra"


def cost(model, usage):
    # Standard speed USD per million tokens. Cached reads are included in input.
    cached = usage["cached_input_tokens"]
    price = 2 * (usage["input_tokens"] - cached) + .1 * cached + 10 * usage["output_tokens"]
    return price * {"sol": 1, "astra": 4}[model] / 1e6


def collect(path):
    rules = (ROOT / "rules.md").read_text()
    seen = set()
    if path.exists():
        seen = {(r["task"], r["model"]) for r in map(json.loads, path.read_text().splitlines())}
    with path.open("a") as out:
        for i, (task, question) in enumerate(TASKS.items()):
            for model in (("sol", "astra") if i % 2 == 0 else ("astra", "sol")):
                if (task, model) in seen:
                    continue
                print(task, model, flush=True)
                prompt = (rules + "\nOffline coding benchmark. No tools or files. Return ONLY a single "
                          "read-only SQLite 3.40 SELECT query (WITH allowed), no fences or prose. "
                          "All columns are integers. Only val is nullable. id is a unique primary key. "
                          "Row order does not matter. Tables may be empty.\n" + question)
                answer, usage = call("codex:gpt-6.2-" + model, prompt)
                print(json.dumps(dict(task=task, model=model, answer=answer, usage=usage)),
                      file=out, flush=True)


def evaluate(records, strong=STRONG):
    totals = {policy: dict(cost=0, cold=0, calls=0, passed=0)
              for policy in ("sol", "astra", "previous", "checked")}
    for task, pair in records.items():
        routes = {"sol": ["sol"], "astra": ["astra"],
                  "previous": ["astra" if task in strong else "sol"],
                  "checked": ["sol"] if choose(pair["sol"]["gate"]) == "sol" else ["sol", "astra"]}
        for policy, models in routes.items():
            summary = totals[policy]
            for model in models:
                usage = pair[model]["usage"]
                summary["calls"] += 1
                summary["cost"] += cost(model, usage)
                summary["cold"] += cost(model, dict(usage, cached_input_tokens=0))
            summary["passed"] += int(pair[models[-1]]["passed"])
    return totals


def score(path):
    pairs = {task: {} for task in TASKS}
    for item in map(json.loads, path.read_text().splitlines()):
        task, model = item["task"], item["model"]
        if model in pairs[task]:
            raise ValueError("duplicate response")
        pairs[task][model] = item
    if any(set(pair) != {"sol", "astra"} for pair in pairs.values()):
        raise ValueError("incomplete comparison")
    for task, pair in pairs.items():
        for model, item in pair.items():
            item["gate"] = all(check(task, item["answer"], i) for i in range(5))
            item["correct"] = sum(check(task, item["answer"], i) for i in range(100, 150))
            item["passed"] = item["correct"] == 50
    return pairs, evaluate(pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--collect", type=Path, help="live calls, resume a matching run only")
    group.add_argument("--score", type=Path, default=DATA / "live.jsonl",
                       help="run reviewed queries in memory")
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    else:
        pairs, totals = score(args.score)
        for task, pair in pairs.items():
            print(task, choose(pair["sol"]["gate"]), {m: r["correct"] for m, r in pair.items()})
        print(json.dumps(totals, indent=2))
