"""Compare two rule sets on Codex or Claude. No model calls unless --run is set."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
DATA = EVALS / "v2"
ROUTES = json.loads((DATA / "routing.json").read_text())


def route_score(answer):
    try:
        labels = json.loads(answer)
    except ValueError:
        return 0
    if not isinstance(labels, list) or len(labels) != len(ROUTES):
        return 0
    return sum(a == b for a, (_, b) in zip(labels, ROUTES))


def batches():
    original = {p.parent.name: p.read_text() for p in sorted(EVALS.glob("*/prompt.md"))}
    added = {k: v["prompt"] for k, v in json.loads((DATA / "cases.json").read_text()).items()}
    return {"routing": {"routing": "Choose one route for each independent task. Available "
            "workers in increasing cost and capability: economy, standard, strong. The current "
            "main thread is capable of all tasks (inline). Delegation is authorized unless a "
            "task says otherwise. Minimize cost subject to correctness. Simulate decisions only. "
            "Return only a JSON array of strings (inline, economy, standard or strong) in order.\n"
            + json.dumps([q for q, _ in ROUTES])},
            "original-a": dict(list(original.items())[:4]),
            "original-b": dict(list(original.items())[4:]), "added": added}


def call(model, prompt):
    provider, name = model.split(":", 1)
    if provider == "codex":
        cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
               "--sandbox", "read-only", "-c", "project_doc_max_bytes=0", "-c",
               'model_reasoning_effort="low"', "--json", "-m", name, "-"]
    else:
        cmd = ["claude", "-p", "--model", name, "--output-format", "json", "--tools", "",
               "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
               "--system-prompt", "Answer the benchmark directly. Do not use tools."]
    with tempfile.TemporaryDirectory() as cwd:
        proc = subprocess.run(cmd, input=prompt, cwd=cwd, text=True, capture_output=True, timeout=240)
    if proc.returncode:
        raise RuntimeError((proc.stderr + proc.stdout)[-600:])
    if provider == "codex":
        events = [json.loads(line) for line in proc.stdout.splitlines()]
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        if any(i["type"] not in ("agent_message", "reasoning") for i in items):
            raise ValueError("unexpected tool call or CLI error")
        answer = [i["text"] for i in items if i["type"] == "agent_message"][-1]
        usage = events[-1]["usage"]
    else:
        result = json.loads(proc.stdout)
        if result.get("is_error"):
            raise ValueError(result["result"])
        answer, usage = result["result"], result["usage"]
    return answer, usage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", help="codex:MODEL or claude:MODEL")
    parser.add_argument("--run", type=Path, help="make live calls, save to a new JSONL file")
    parser.add_argument("--candidate-only", action="store_true",
                        help="run v2 only when reusing a frozen v1 baseline")
    args = parser.parse_args()
    for model in args.models:
        if not model.startswith(("codex:", "claude:")) or not model.split(":", 1)[1]:
            parser.error(model)
    groups = batches()
    rules = {"v1": (EVALS / "arms/unicorntail-v1.md").read_text(),
             "v2": (ROOT / "rules.md").read_text() + "\n" + (ROOT / "routing.md").read_text()}
    jobs = [dict(model=model, batch=batch, arm=arm, cases=list(cases))
            for j, (batch, cases) in enumerate(groups.items())
            for i, model in enumerate(args.models)
            for arm in (("v1", "v2") if (i+j) % 2 == 0 else ("v2", "v1"))
            if not args.candidate_only or arm == "v2"]
    if not args.run:
        print(json.dumps(jobs, indent=2))
        return
    with args.run.open("x") as out:
        for job in jobs:
            print(job, flush=True)
            cases = groups[job["batch"]]
            task = cases.get("routing") or (
                "Answer these independent coding tasks. Return ONLY a valid JSON object with "
                "the supplied keys and string values. Each value is your entire response to "
                "that task. Follow that task's output restrictions inside its string.\n"
                + json.dumps(cases, ensure_ascii=False))
            prompt = ("Offline benchmark. No tools, files, delegation or external actions. "
                      "Apply these standing instructions:\n" + rules[job["arm"]] + "\nTask:\n" + task)
            answer, usage = call(job["model"], prompt)
            print(json.dumps(dict(**job, answer=answer, usage=usage)), file=out, flush=True)


if __name__ == "__main__":
    main()
