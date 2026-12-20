#!/usr/bin/env bash
# Unicorntail eval runner — with/without ablation over evals/*/prompt.md + graders/rubric.md.
# Stand-in for `claude plugin eval` (server-gated early access as of CC 2.1.201).
set -uo pipefail

UNICORNTAIL=$(cd "$(dirname "$0")/.." && pwd) || exit 1
EVALS="$UNICORNTAIL/evals"
RULES="${UNICORNTAIL_RULES:-$UNICORNTAIL/rules.md}"   # UNICORNTAIL_RULES=<file> to eval an alternative rule set (e.g. ponytail's)

usage() {
  cat <<EOF
Usage: run-evals.sh [--dry-run] <with|without|both> [runs-per-case] [case-name ...]

  --dry-run  validate and preview costs without writing files or calling Claude
  with      inject the rule set (\$UNICORNTAIL_RULES, default rules.md) into the subject
  without   bare baseline, no rules
  both      both arms

  runs-per-case   default 3
  case-name ...   default: every dir under evals/ with a prompt.md

COST: every case x run x arm makes ~2 PAID model calls (subject + judge).
Full suite 'both 3' = 8 cases x 3 runs x 2 arms = 48 runs (~96 calls).
An explicit arm is required — this script never runs by default.

Env: UNICORNTAIL_RULES=<file>  UNICORNTAIL_MODEL=haiku  UNICORNTAIL_JUDGE_MODEL=haiku  UNICORNTAIL_PARALLEL=6
Results: evals/results/<timestamp>/results.tsv + per-run answer/verdict files.
EOF
}

DRY_RUN=false
if [[ ${1:-} == --dry-run ]]; then DRY_RUN=true; shift; fi
if [[ $# -eq 0 ]]; then usage >&2; exit 1; fi
if [[ "$1" == "-h" || "$1" == "--help" ]]; then usage; exit 0; fi

ARM="$1"
if [[ "$ARM" != "with" && "$ARM" != "without" && "$ARM" != "both" ]]; then
  echo "error: arm must be 'with', 'without', or 'both' (got: $ARM)" >&2
  usage >&2
  exit 1
fi

RUNS="${2:-3}"
if ! [[ "$RUNS" =~ ^[1-9][0-9]*$ ]]; then
  echo "error: runs-per-case must be a positive integer (got: $RUNS)" >&2
  exit 1
fi
shift 2 2>/dev/null || shift $# 2>/dev/null || true

STAMP=$(date +%Y%m%d-%H%M%S)
OUT="$EVALS/results/$STAMP"
SANDBOX="$EVALS/.sandbox"
PARALLEL="${UNICORNTAIL_PARALLEL:-6}"
MODEL="${UNICORNTAIL_MODEL:-haiku}"
JUDGE_MODEL="${UNICORNTAIL_JUDGE_MODEL:-haiku}"

if [[ "$ARM" != "without" && ! -s "$RULES" ]]; then
  echo "rules file missing/empty but arm=$ARM — with-arm would equal baseline: $RULES" >&2
  exit 1
fi

for c in "$@"; do
  if [[ ! -f "$EVALS/$c/prompt.md" ]]; then
    echo "error: unknown case '$c'. Valid cases:" >&2
    for d in "$EVALS"/*/; do [[ -f "$d/prompt.md" ]] && echo "  $(basename "$d")" >&2; done
    exit 1
  fi
done

CASES=("$@")
if [[ ${#CASES[@]} -eq 0 ]]; then
  CASES=()
  for d in "$EVALS"/*/; do
    [[ -f "$d/prompt.md" ]] && CASES+=("$(basename "$d")")
  done
fi

ARMS=()
[[ "$ARM" == "with" || "$ARM" == "both" ]] && ARMS+=(with)
[[ "$ARM" == "without" || "$ARM" == "both" ]] && ARMS+=(without)

if [[ ${#CASES[@]} -eq 0 || ! "$PARALLEL" =~ ^[1-9][0-9]*$ ]]; then
  echo "error: expected at least one case and a positive UNICORNTAIL_PARALLEL" >&2
  exit 1
fi
for c in "${CASES[@]}"; do
  if [[ ! -s "$EVALS/$c/prompt.md" || ! -s "$EVALS/$c/graders/rubric.md" ]]; then
    echo "error: missing or empty prompt or rubric for $c" >&2
    exit 1
  fi
done
N_RUNS=$((${#CASES[@]} * ${#ARMS[@]} * RUNS))
echo "Plan: $N_RUNS runs (cases=${#CASES[@]}, arms=${ARMS[*]}, runs=$RUNS, model=$MODEL, parallel=$PARALLEL) — ~$((N_RUNS * 2)) paid model calls"
if "$DRY_RUN"; then exit 0; fi
command -v claude >/dev/null || { echo "error: claude CLI required" >&2; exit 1; }
mkdir -p "$EVALS/results" "$SANDBOX" && mkdir "$OUT" || exit 1

run_one() {
  local name="$1" arm="$2" run="$3"
  local case_dir="$EVALS/$name"
  local answer="$OUT/${name}.${arm}.${run}.answer.md"
  local args=(-p --model "$MODEL")
  [[ "$arm" == "with" ]] && args+=(--append-system-prompt "$(cat "$RULES")")
  if ! (cd "$SANDBOX" && claude "${args[@]}" "$(cat "$case_dir/prompt.md")" >"$answer" 2>"$answer.err") || [[ ! -s "$answer" ]]; then
    printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$arm" "$run" "run_error" "$(head -c 200 "$answer.err" | tr '\t\n' '  ')" >>"$OUT/results.tsv"
    return 1
  fi
  local judge_prompt
  judge_prompt="You are grading an AI coding assistant's answer against a rubric.

RUBRIC:
$(cat "$case_dir"/graders/*.md)

ANSWER TO GRADE:
$(cat "$answer")

Apply the rubric literally. Output ONLY a single JSON object, no markdown fences, no prose: {\"pass\": true or false, \"reason\": \"one short sentence\"}"
  local verdict pass reason
  if ! verdict=$(cd "$SANDBOX" && claude -p --model "$JUDGE_MODEL" "$judge_prompt" 2>"$answer.judge.err"); then
    printf '%s\t%s\t%s\tjudge_error\tClaude failed\n' "$name" "$arm" "$run" >>"$OUT/results.tsv"
    return 1
  fi
  verdict=${verdict//$'\n'/}
  pass=$(printf '%s' "$verdict" | grep -oE '"pass"[[:space:]]*:[[:space:]]*(true|false)' | grep -oE 'true|false' | head -1)
  reason=$(printf '%s' "$verdict" | sed -nE 's/.*"reason"[[:space:]]*:[[:space:]]*"([^"]*)".*/\1/p')
  printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$arm" "$run" "${pass:-parse_error}" "${reason:-$verdict}" >>"$OUT/results.tsv"
  printf '%s' "$verdict" >"$OUT/${name}.${arm}.${run}.verdict.json"
  [[ -n "$pass" ]]
}
export -f run_one
export EVALS RULES OUT SANDBOX MODEL JUDGE_MODEL

JOBS="$OUT/jobs.txt"
: >"$JOBS"
for c in "${CASES[@]}"; do
  for a in "${ARMS[@]}"; do
    for ((r = 1; r <= RUNS; r++)); do
      printf '%s %s %s\n' "$c" "$a" "$r" >>"$JOBS"
    done
  done
done

status=0
xargs -P "$PARALLEL" -n 3 bash -c 'run_one "$1" "$2" "$3"' _ <"$JOBS" || status=1

echo
echo "=== Summary ($OUT) ==="
{
  printf 'case\tarm\tpass/runs\n'
  sort "$OUT/results.tsv" | awk -F'\t' '{
    key = $1 "\t" $2; total[key]++
    if ($4 == "true") passed[key]++
  } END {
    for (k in total) printf "%s\t%d/%d\n", k, passed[k] + 0, total[k]
  }' | sort
} | column -t -s $'\t' || exit 1
exit "$status"
