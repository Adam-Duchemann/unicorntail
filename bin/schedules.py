"""Live two-worker scheduling experiment. Worker models return data only."""
import argparse
from functools import cache
from itertools import combinations
import json
from pathlib import Path
from routebench import DATA, call, cost


def optimum(durations, deps):
    # At each completion, consider every feasible subset of new jobs, including
    # leaving a worker idle. Any optimal schedule can be left-shifted to events.
    @cache
    def solve(done, running):
        waiting = set(range(len(durations))) - done - {i for i, _ in running}
        if not waiting and not running:
            return 0
        ready = waiting - {j for i, j in deps if i not in done}
        best = float("inf")
        for count in range(0 if running else 1, 3 - len(running)):
            for jobs in combinations(ready, count):
                active = running + tuple((i, durations[i]) for i in jobs)
                step = min(t for _, t in active)
                finished = done.union(i for i, t in active if t == step)
                remaining = tuple((i, t-step) for i, t in active if t > step)
                best = min(best, step + solve(finished, remaining))
        return best
    return solve(frozenset(), ())


def valid(durations, deps, starts, target):
    if not isinstance(starts, list) or len(starts) != len(durations):
        return False
    if any(type(s) is not int or s < 0 for s in starts):
        return False
    ends = [s+d for s, d in zip(starts, durations)]
    return (max(ends) == target and all(ends[i] <= starts[j] for i, j in deps)
            and all(sum(s <= t < e for s, e in zip(starts, ends)) <= 2 for t in starts))


def passed(task, answer):
    try:
        starts = json.loads(answer)
    except ValueError:
        return False
    return valid(**task, starts=starts, target=optimum(**task))


def run(path, controls=True):
    tasks = json.loads((DATA / "schedules.json").read_text())
    results = {}
    if path.exists():
        for row in map(json.loads, path.read_text().splitlines()):
            results[row["index"], row["model"]] = row
    with path.open("a") as out:
        for i, task in enumerate(tasks):
            prompt = ("No tools or files. Schedule these nonpreemptive jobs on two identical workers "
                      "to minimize the finish time of the last job. Jobs indexed from 0. Each pair "
                      "[i,j] requires i to finish before or exactly when j starts. Starts are "
                      "nonnegative integers. Return ONLY a JSON array of optimal start times in "
                      "job index order, no fences or explanation. " + json.dumps(task))
            for model in ["sol", "astra"]:
                if (i, model) not in results:
                    print(i, model, flush=True)
                    answer, usage = call("codex:gpt-6.2-" + model, prompt)
                    row = dict(index=i, model=model, answer=answer, usage=usage)
                    results[i, model] = row
                    print(json.dumps(row), file=out, flush=True)
                if model == "sol":
                    ok = passed(task, results[i, model]["answer"])
                    if ok and not controls:
                        print("accepted Sol")
                        break
                    print("accept Sol, Astra for control only" if ok else "escalate to Astra", flush=True)
                elif not ok:
                    print("accepted Astra" if passed(task, results[i, model]["answer"])
                          else "no verified solution")


def report(path):
    tasks = json.loads((DATA / "schedules.json").read_text())
    answers = {(r["index"], r["model"]): r for r in map(json.loads, path.read_text().splitlines())}
    for i, task in enumerate(tasks):
        print(i, optimum(**task), end=" ")
        for model in ("sol", "astra"):
            row = answers[i, model]
            print(model, passed(task, row["answer"]), cost(model, row["usage"]), end=" ")
        print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--policy-only", action="store_true", help="skip Astra controls after Sol passes")
    args = parser.parse_args()
    if args.collect:
        run(args.collect, controls=not args.policy_only)
    else:
        report(DATA / "schedule-live.jsonl")
