# Design

## Context

Builds on `toml-config`: `clara_config.py` is the one definition of the config, and `clara` evaluates its `--shell` output once per command. See proposal.md for why a contract is needed.

Today the status logic is bash only (`cmd_status` and the helpers `current_session`, `is_running`, `track_silent` in `clara`). `transcribe.py` has its own copy of "is a recording running" (`recording_in_progress`). The summarize checks and exit codes live in `transcribe.py` (`summarize_call`, `cloud_consent`, `resolve_call`), which prints human sentences as it goes.

Nothing records whether a transcription run is active. The run holds an exclusive `flock` on `<CALLS_DIR>/.raw/.lock`, and that file is empty.

## Goals / Non-Goals

**Goals:**
- One implementation computes the status, and both the text and the JSON are rendered from it, so they cannot drift.
- JSON quoting is never done by hand in bash.
- `clara status` stays cheap enough to run every 5 s.

**Non-Goals:**
- The SwiftBar plugin keeps parsing the text output (agreed). The native app is the JSON's first consumer.
- `--json` for `start`, `stop`, `import`, `name`, `voices`, `doctor`.
- Making the bash recording helpers (`is_running`, `track_silent`) go away. `start`, `stop` and the silence watcher still use them.

## Decisions

### 1. A stdlib-only status module renders both outputs

New `clara_status.py`, standard library only, imports `clara_config`. It builds the status object (spec: recording) and renders either the JSON or the existing text from that object. `clara status [--json]` runs it directly.

- *Alternative: JSON built in bash with `printf`.* Rejected. Titles and warning messages carry quotes and non-ASCII, and the notification quoting bug shows how that goes.
- *Alternative: JSON in Python, text left in bash.* Rejected: two implementations of the same rules, which is the drift this change exists to stop.
- *Alternative: put it in `transcribe.py`.* Rejected: it imports numpy at the top, which costs far more than a bare start every 5 s.

The text must stay byte-identical, because the SwiftBar plugin parses it. Golden tests pin each state's text output before the bash version is removed.

Cost: `clara status` was one Python start (the config) plus bash. Now it is one Python start that does both, about 30 ms measured for `clara_config.py --shell`.

### 2. `status` skips the bash config step

`clara` normally runs `clara_config.py --shell` before any command. For `status`, it runs `clara_status.py` instead, which reads the config itself. That keeps it to one Python start, and lets a config error come out as the JSON error object (spec: JSON errors) rather than bash's `die` text.

### 3. "Transcribing" comes from a pid in the lock file

The run already opens `.raw/.lock` for writing and holds `flock` on it. It will also write its pid into that file once it holds the lock. Status reads the pid and checks that the process is alive (`kill 0`). A missing file, an empty file or a dead pid means `false`.

- *Alternative: status tries `flock(LOCK_SH | LOCK_NB)` and releases it.* Rejected. If a run started at that instant, its non-blocking exclusive lock would fail and it would exit thinking another run is active. Polled every 5 s, that race would eventually strand a session until the next `clara stop`.
- *Alternative: `F_GETLK`.* Rejected: it reports POSIX locks, and whether it sees `flock` locks on macOS is not guaranteed.
- A reused pid can make `transcribing` briefly true after a crash. It is a display flag, so this is acceptable.

### 4. Summarize reports an outcome; the caller chooses text or JSON

`summarize_call` returns an outcome (the fields in spec: summary) instead of printing as it decides. A thin layer prints today's sentences, or one JSON object with `--json`. With `--json`:
- progress lines ("Summarizing …") go to standard error;
- `cloud_consent` never calls `input()`;
- a foreground model failure becomes an `error` outcome rather than a traceback.

`--json` is passed from `clara` to `transcribe.py` like the other summarize flags.

The detached `--background` child is unchanged. It reports through notifications and the log, never to the caller.

### 5. JSON errors before the command runs

- **Invalid config:** `clara` scans the arguments for `--json` before loading the config. With it, `clara_config.py --shell --json` prints `{"schema": 1, "error": …}` on standard output and exits 1, so bash adds nothing.
- **Unknown option:** with `--json`, `clara` prints the error object through a one-line `"$PY" -c` that uses `json.dumps`, so bash never quotes JSON.
- **Not installed:** "Clara is not installed" (no venv) stays plain text on standard error. Without Python there is nothing to build JSON with. The app treats exit 1 with empty standard output as that case.

### 6. Field formats

- `started`: local time with its UTC offset, `datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")`.
- `elapsed_seconds`: an integer.
- Absent values are `null`, never missing keys, so a consumer can index any field.
- Keys are snake_case.
- The schema rule (spec: The JSON contract is versioned) is also written up in ARCHITECTURE.md, with a table of every field, outcome and warning code.

## Risks / Trade-offs

- [Text output changes by accident and the SwiftBar plugin misreads it] → golden tests per state (idle, recording, recording with each warning, interrupted, pending, failed) written against the current bash output before it is replaced.
- [The status module and `clara`'s bash helpers disagree about whether a recording is running] → both read the same files (`.current`, `record.pid`) with the same rule. A unit test builds the session folders and checks the module. The bash helpers keep their own tests through the e2e check.
- [A consumer depends on the text of `message` or `reason`] → the contract documents `code`, `outcome` and `recorded_mode` as the stable values, and marks the sentences as display text.
- [Python start every 5 s] → about 30 ms, stdlib only. Watch it in the e2e check.

## Migration Plan

Install after `toml-config` is installed and checked. This change needs `clara_config.py` and `config.toml`. Copy `clara`, `clara_status.py` and `transcribe.py` into `~/.local/share/clara/` outside a call, and add `clara_status.py` to the files `install.sh` copies.

- **Transcripts in `~/Calls`:** untouched. Status only reads, and summarize writes summaries exactly as before.
- **Pending sessions in `~/Calls/.raw`:** untouched and picked up as before.
- **During the switch:** a run started by the old code leaves `.lock` empty. The new status reads it as not transcribing until the next run, which is cosmetic.
- **Rollback:** copy the previous `clara` and `transcribe.py` back and remove `clara_status.py`. The old code ignores the pid in `.lock`. Transcripts and sessions need nothing.

## Open Questions

- Whether the native app will want `import --json`. It can be added later as a new outcome set without changing this contract.

## Findings & wrong turns

- **The lock file was emptied by every run that tried it.** `transcribe.py` opened `.raw/.lock` with `"w"` before taking the lock, which truncates the file. Harmless while it was empty; with the holder's pid in it, a second run that backed off would have wiped that pid and `transcribing` would read `false` during a run. It now opens with `"a"` and truncates only once it holds the lock (`take_processing_lock`), with a test for a run that backs off.
- **"Running" follows `clara`'s `kill -0`, not the transcriber's rule.** For a pid it may not signal, `kill -0` fails (not running), while `recording_in_progress()` in `transcribe.py` treats that as running. The status text has to match what `clara` printed, so `clara_status.py` follows `kill -0`. Both only ever see the user's own processes, so the cases never differ in practice; noted because there are now three copies of the rule (bash, transcriber, status).
- **`clara status` used to ignore extra arguments.** `clara status foo` printed the status; now any argument other than `--json` is "unknown option" and exit 1. The menu calls it without arguments.
- **`call` is `null`, not missing,** when CALL names no transcript, following decision 6 (absent values are `null`). The spec said "plus `call` once CALL names a transcript"; a `null` keeps every key present.
- **The error object's message drops the `clara: ` prefix** the text output puts on stderr: the prefix says which program spoke, which the JSON doesn't need.
- **`clara summarize --json` with no CALL** prints an error object instead of the usage text, so a `--json` caller always gets JSON. Not in the spec; the text form still prints the usage.
- **`clara status` no longer creates `.raw`.** The old path went through `load_config`, which runs `mkdir -p "$RAW_DIR"`. Skipping it is what makes "Reading status changes nothing" hold.
- **Not in this change's specs:** the installation spec's "Installed copy is what runs" lists the files `install.sh` copies, and `clara_status.py` is now one of them. The requirement isn't contradicted (it names files that are still copied), but it no longer lists them all. Follow-up for the next change that touches installation (`summary-providers` already modifies that spec).
- The JSON tests for summarize subclass the existing `SummarizeCallTest`, so its 15 tests run a second time with the same results. Cheap, and left as is.
- Cost: `clara status` is one stdlib Python start; the whole status suite (48 tests, most spawning `clara`) runs in about 2 s.
