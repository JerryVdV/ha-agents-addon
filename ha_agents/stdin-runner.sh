#!/bin/bash
# Headless Claude Code runs triggered from Home Assistant automations.
#
# An automation calls the built-in hassio.addon_stdin service with a JSON
# payload, one object per line:
#
#   {"prompt": "...", "model": "sonnet", "run_id": "my-task"}
#   {"prompt_file": "/share/task.md", "allowed_tools": ["mcp__homeassistant__*"]}
#   {"abort": true}
#
# Task fields (one of prompt/prompt_file required): prompt, prompt_file,
# model, allowed_tools, run_id.
#   prompt_file  must resolve (symlinks followed) to a regular file under /share/
#                or /homeassistant/; a missing file is reported as
#                "prompt_file not found", one elsewhere as "prompt_file not allowed".
#   run_id       is sanitized before use: characters outside [A-Za-z0-9._-]
#                become "_", leading dots are dropped, it is cut to 64 characters
#                and falls back to "task". Events report the sanitized run_id.
# The prompt reaches `claude -p` on stdin, so its size is not bound by argv limits.
# Control messages: {"abort": true} hard-kills the currently running task.
#
# One task runs at a time; a task arriving while one is active is rejected
# with a claudecode_run_rejected event. Outcomes are reported as HA events
# claudecode_run_started / claudecode_run_finished (the latter carries
# aborted: true when the run was killed by an abort message, timed_out: true
# when it hit task_max_runtime_minutes).

# Paths and the Supervisor address can be overridden for tests; the defaults are the add-on's.
OPTS=${STDIN_RUNNER_OPTIONS:-/data/options.json}
SUPERVISOR_URL=${STDIN_RUNNER_SUPERVISOR_URL:-http://supervisor}
DEFAULT_MODEL=$(jq -r '.default_task_model // ""' "$OPTS")
DEFAULT_TOOLS=$(jq -c '.default_task_allowed_tools // []' "$OPTS")
MAX_MINUTES=$(jq -r '.task_max_runtime_minutes // 30' "$OPTS")

LOG_DIR=${STDIN_RUNNER_LOG_DIR:-/config/task-logs}
mkdir -p "$LOG_DIR" 2>/dev/null || LOG_DIR=/data/claude/task-logs
mkdir -p "$LOG_DIR"
chmod 700 "$LOG_DIR" 2>/dev/null || true
# Transcripts can contain anything the agent printed: keep them private and bounded.
umask 077
LOG_KEEP_DAYS=${STDIN_RUNNER_LOG_KEEP_DAYS:-30}
LOG_KEEP_COUNT=${STDIN_RUNNER_LOG_KEEP_COUNT:-200}
prune_logs() {
    find "$LOG_DIR" -maxdepth 1 -name '*.log' -type f -mtime +"$LOG_KEEP_DAYS" -delete 2>/dev/null
    # shellcheck disable=SC2012  # names are sanitized ([A-Za-z0-9._-])
    ls -1t "$LOG_DIR"/*.log 2>/dev/null | tail -n +"$((LOG_KEEP_COUNT + 1))" | while read -r f; do rm -f -- "$f"; done
}
prune_logs

RUN_DIR=${STDIN_RUNNER_RUN_DIR:-/tmp/claudecode-task}
mkdir -p "$RUN_DIR"

# The claude binary; tests point this at a fake so they can never reach the real CLI.
CLAUDE_BIN=${STDIN_RUNNER_CLAUDE:-claude}
# Roots a prompt_file must live under (colon-separated; overridable for tests).
PROMPT_ROOTS=${STDIN_RUNNER_PROMPT_ROOTS:-/share:/homeassistant}
# Runtime limit in seconds (test override) and the grace period before SIGKILL.
TIMEOUT_SECONDS=${STDIN_RUNNER_TIMEOUT_SECONDS:-$((MAX_MINUTES * 60))}
KILL_AFTER=${STDIN_RUNNER_KILL_AFTER:-30}

fire_event() {
    local event="$1" payload="$2"
    # The Authorization header comes from stdin (-H @-), so the token never shows in ps.
    curl -s -m 10 -X POST \
        -H @- \
        -H "Content-Type: application/json" \
        -d "$payload" \
        "${SUPERVISOR_URL}/core/api/events/${event}" > /dev/null \
        <<< "Authorization: Bearer ${SUPERVISOR_TOKEN}"
}

# run_id as used in log paths and events: [A-Za-z0-9._-], no leading dot, max 64 chars.
sanitize_run_id() {
    local LC_ALL=C id="$1"
    id=${id//[^A-Za-z0-9._-]/_}
    while [ "${id#.}" != "$id" ]; do id=${id#.}; done
    id=${id:0:64}
    printf '%s' "${id:-task}"
}

# Prints the resolved path of an allowed prompt_file; returns 1 if missing, 2 if outside the roots.
resolve_prompt_file() {
    local resolved root rroot
    resolved=$(realpath -e -- "$1" 2>/dev/null) || return 1
    [ -f "$resolved" ] || return 1
    local IFS=:
    for root in $PROMPT_ROOTS; do
        [ -n "$root" ] || continue
        rroot=$(realpath -e -- "$root" 2>/dev/null) || continue
        case "$resolved" in
            "$rroot"/*) printf '%s' "$resolved"; return 0 ;;
        esac
    done
    return 2
}

finish_with_error() {
    echo "[WARN] task runner: run '$1' - $2 - skipped"
    fire_event claudecode_run_finished \
        "$(jq -n --arg id "$1" --arg err "$2" '{run_id: $id, success: false, error: $err}')"
}

run_active() {
    [ -n "$WATCHER_PID" ] && kill -0 "$WATCHER_PID" 2>/dev/null
}

WATCHER_PID=""

echo "[INFO] stdin task runner ready (default model: ${DEFAULT_MODEL:-claude default}, max ${MAX_MINUTES} min)"
fire_event claudecode_runner_ready "$(jq -n --arg m "${DEFAULT_MODEL:-default}" '{model: $m}')"

while IFS= read -r line; do
    [ -z "$line" ] && continue
    if ! jq -e . > /dev/null 2>&1 <<< "$line"; then
        echo "[WARN] task runner: ignoring non-JSON stdin line"
        continue
    fi

    # ---- control: abort --------------------------------------------------
    if [ "$(jq -r '.abort // false' <<< "$line")" = "true" ]; then
        if run_active; then
            echo "[INFO] task runner: aborting current run"
            touch "$RUN_DIR/aborted"
            # The run may not have written its pgid yet: give it up to 5 s.
            for _ in $(seq 50); do
                [ -s "$RUN_DIR/pgid" ] || ! run_active && break
                sleep 0.1
            done
            PGID=$(cat "$RUN_DIR/pgid" 2>/dev/null)
            [ -n "$PGID" ] && kill -TERM -- "-$PGID" 2>/dev/null
            sleep 2
            [ -n "$PGID" ] && kill -KILL -- "-$PGID" 2>/dev/null
        else
            echo "[INFO] task runner: abort received but no run is active"
        fi
        continue
    fi

    # ---- task ------------------------------------------------------------
    RUN_ID=$(sanitize_run_id "$(jq -r '.run_id // "task"' <<< "$line")")
    if run_active; then
        echo "[WARN] task runner: busy - rejecting '$RUN_ID'"
        fire_event claudecode_run_rejected \
            "$(jq -n --arg id "$RUN_ID" '{run_id: $id, reason: "another run is active"}')"
        continue
    fi

    MODEL=$(jq -r '.model // empty' <<< "$line")
    [ -z "$MODEL" ] && MODEL="$DEFAULT_MODEL"
    TOOLS=$(jq -c 'if (.allowed_tools // []) | length > 0 then .allowed_tools else empty end' <<< "$line")
    [ -z "$TOOLS" ] && TOOLS="$DEFAULT_TOOLS"
    PROMPT=$(jq -r '.prompt // empty' <<< "$line")
    PROMPT_FILE=$(jq -r '.prompt_file // empty' <<< "$line")
    if [ -z "$PROMPT" ] && [ -n "$PROMPT_FILE" ]; then
        RESOLVED=$(resolve_prompt_file "$PROMPT_FILE")
        case $? in
            0) PROMPT=$(cat -- "$RESOLVED") ;;
            1) finish_with_error "$RUN_ID" "prompt_file not found"; continue ;;
            *) finish_with_error "$RUN_ID" "prompt_file not allowed (must be under /share or /homeassistant)"; continue ;;
        esac
    fi
    if [ -z "$PROMPT" ]; then
        finish_with_error "$RUN_ID" "no prompt provided"
        continue
    fi

    prune_logs
    TS=$(date +%Y%m%d-%H%M%S)
    LOG_FILE="${LOG_DIR}/${RUN_ID}-${TS}.log"
    rm -f "$RUN_DIR/aborted" "$RUN_DIR/pgid"
    printf '%s' "$PROMPT" > "$RUN_DIR/prompt"
    echo "$MODEL" > "$RUN_DIR/model"
    echo "$TOOLS" > "$RUN_DIR/tools"

    echo "[INFO] task runner: starting '$RUN_ID' (model: ${MODEL:-default}, log: $LOG_FILE)"
    fire_event claudecode_run_started \
        "$(jq -n --arg id "$RUN_ID" --arg log "$LOG_FILE" '{run_id: $id, log_path: $log}')"

    (
        START=$(date +%s)
        # The prompt goes to claude on stdin (no argv size limit). timeout sends TERM after
        # TIMEOUT_SECONDS and KILL KILL_AFTER seconds later if claude is still alive.
        setsid bash -c '
            run_dir=$1 timeout_s=$2 kill_after=$3 claude_bin=$4
            echo $$ > "$run_dir/pgid"
            ARGS=(-p)
            MODEL=$(cat "$run_dir/model")
            [ -n "$MODEL" ] && ARGS+=(--model "$MODEL")
            while IFS= read -r tool; do
                ARGS+=(--allowedTools "$tool")
            done < <(jq -r ".[]" "$run_dir/tools")
            exec timeout -k "$kill_after" "$timeout_s" "$claude_bin" "${ARGS[@]}" < "$run_dir/prompt"
        ' stdin-runner-task "$RUN_DIR" "$TIMEOUT_SECONDS" "$KILL_AFTER" "$CLAUDE_BIN" > "$LOG_FILE" 2>&1
        CODE=$?
        DURATION=$(( $(date +%s) - START ))
        ABORTED=false
        [ -f "$RUN_DIR/aborted" ] && ABORTED=true && rm -f "$RUN_DIR/aborted"
        TIMED_OUT=false
        [ "$ABORTED" = "false" ] && { [ "$CODE" -eq 124 ] || [ "$CODE" -eq 137 ]; } && TIMED_OUT=true
        SUCCESS=false
        [ "$CODE" -eq 0 ] && [ "$ABORTED" = "false" ] && SUCCESS=true
        TAIL=$(tail -c 400 "$LOG_FILE" 2>/dev/null)
        echo "[INFO] task runner: '$RUN_ID' finished (exit $CODE, aborted=$ABORTED, timed_out=$TIMED_OUT, ${DURATION}s)"
        fire_event claudecode_run_finished \
            "$(jq -n --arg id "$RUN_ID" --arg log "$LOG_FILE" \
                  --argjson ok "$SUCCESS" --argjson code "$CODE" \
                  --argjson dur "$DURATION" --argjson ab "$ABORTED" --argjson to "$TIMED_OUT" \
                  --arg tail "$TAIL" \
                  '{run_id: $id, success: $ok, exit_code: $code, duration_seconds: $dur, aborted: $ab, timed_out: $to, log_path: $log, output_tail: $tail}')"
    ) &
    WATCHER_PID=$!
done
echo "[INFO] task runner: stdin closed, exiting"
