"""Produce Markdown tables from the recorded OpenAI usage and grader results."""
import json
from routebench import DATA, STRONG, cost, evaluate, score
from schedules import optimum, passed


def scheduling():
    tasks = json.loads((DATA / "schedules.json").read_text())
    pairs = {}
    for row in map(json.loads, (DATA / "schedule-live.jsonl").read_text().splitlines()):
        i = row["index"]
        name = f"Schedule {i+1} (optimum {optimum(**tasks[i])})"
        ok = passed(tasks[i], row["answer"])
        pairs.setdefault(name, {})[row["model"]] = dict(row, passed=ok, gate=ok)
    if len(pairs) != len(tasks):
        raise ValueError("incomplete schedule results")
    return pairs


def tables(sql, schedules):
    strong = STRONG.union(schedules)
    for title, records in (("All tasks", sql | schedules), ("SQLite", sql), ("Scheduling", schedules)):
        totals = evaluate(records, strong)
        print(f"## {title}\n")
        print("| Policy | Calls | Passed | Estimated USD | No-cache USD |")
        print("|---|---:|---:|---:|---:|")
        for k, name in [("astra", "Astra only"), ("sol", "Sol only"),
                        ("previous", "Complexity routing"), ("checked", "Sol with checks")]:
            t = totals[k]
            print(f"| {name} | {t['calls']} | {t['passed']}/{len(records)} | {t['cost']:.4f} | {t['cold']:.4f} |")
        print()
    print("## Individual results\n")
    print("| Task | Sol | Astra | Selected after check | Sol USD | Astra USD |")
    print("|---|---:|---:|---|---:|---:|")
    for task, pair in (sql | schedules).items():
        results = []
        for m in ("sol", "astra"):
            row = pair[m]
            results.append(f"{row['correct']}/50" if "correct" in row else ("Pass" if row["passed"] else "Fail"))
        route = "Sol" if pair["sol"]["gate"] else "Sol → Astra"
        a, b = [cost(m, pair[m]["usage"]) for m in ("sol", "astra")]
        print(f"| {task} | {results[0]} | {results[1]} | {route} | {a:.4f} | {b:.4f} |")


if __name__ == "__main__":
    tables(score(DATA / "live.jsonl")[0], scheduling())
