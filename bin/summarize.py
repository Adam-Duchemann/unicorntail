"""Recompute the hosted comparison from saved answers and rubric grades."""
import argparse
import csv
from compare import ROUTES, batches, route_score
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "evals/v2"


def summarize(rows):
    pairs = {}
    totals = {arm: dict(passed=0) for arm in ("v1", "v2")}
    for row in rows:
        arm = row["arm"]
        pair = pairs.setdefault((row["model"], row["case"]), {})
        if arm in pair or row["passed"] not in (0, 1):
            raise ValueError(f"duplicate or invalid score: {row}")
        pair[arm] = row["passed"]
        totals[arm]["passed"] += row["passed"]
    if not pairs or any(pair.keys() != totals.keys() for pair in pairs.values()):
        raise ValueError("missing paired responses")
    return dict(pairs=len(pairs), **totals,
                wins=sum(p["v2"] > p["v1"] for p in pairs.values()),
                losses=sum(p["v2"] < p["v1"] for p in pairs.values()))


def key(row):
    return row["model"], row["case"], row["arm"]


def expand(batch):
    answers = json.loads(batch["answer"])
    if (not isinstance(answers, dict) or set(answers) != set(batch["cases"])
            or not all(isinstance(v, str) and v.strip() for v in answers.values())):
        raise ValueError(f"missing or invalid answers in {batch['batch']}")
    return [dict(model=batch["model"], arm=batch["arm"], case=name, answer=answers[name])
            for name in batch["cases"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path, nargs="?", default=DATA / "openai.jsonl")
    parser.add_argument("--grades", type=Path)
    args = parser.parse_args()
    with args.responses.open() as file:
        records = list(map(json.loads, file))
    groups = batches()
    models = sorted({r["model"] for r in records})
    if not models:
        raise ValueError("no responses")
    rows = []
    for model in models:
        for arm in ("v1", "v2"):
            subset = [r for r in records if (r["model"], r["arm"]) == (model, arm)]
            if len(subset) != len(groups) or {r["batch"] for r in subset} != groups.keys():
                raise ValueError(f"incomplete or duplicate batches for {model} {arm}")
            for batch in subset:
                if batch["cases"] != list(groups[batch["batch"]]):
                    raise ValueError("case mismatch")
                if batch["batch"] == "routing":
                    print(model, arm, "routing", route_score(batch["answer"]), "/", len(ROUTES))
                else:
                    rows.extend(expand(batch))
            print("usage", {k: sum(r["usage"].get(k, 0) for r in subset)
                            for k in ("input_tokens", "output_tokens", "cached_input_tokens",
                                      "cache_creation_input_tokens", "cache_read_input_tokens")})
    grades_path = args.grades or args.responses.with_suffix(".tsv")
    if not grades_path.exists():
        with grades_path.open("x") as out:
            print("model", "case", "arm", "pass", "note", sep="\t", file=out)
            for row in rows:
                print(*key(row), "", "", sep="\t", file=out)
        print("Grade the answers in", grades_path, "then rerun.")
        return
    with grades_path.open() as file:
        grades = list(csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE))
    scores = {key(g): int(g["pass"]) for g in grades}
    if len(scores) != len(grades):
        raise ValueError("duplicate grade")
    for row in rows:
        row["passed"] = scores.pop(key(row))
    if scores:
        raise ValueError("unmatched grades")
    for model in models:
        print(model, summarize([r for r in rows if r["model"] == model]))
    print("All", summarize(rows))


if __name__ == "__main__":
    main()
