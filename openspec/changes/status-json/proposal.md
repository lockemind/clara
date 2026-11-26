# Proposal

## Why

The menu decides what to show by matching the wording of `clara status`: the first line must start with `● Recording` or equal `Not recording.` (`clara-menu.sh:109-124`), and the elapsed time is cut out of the parentheses. The summarize flow reads the reason for a refused cloud summary from the first line of output (`clara-menu.sh:90`). Rewording a message for a human breaks the menu, and nothing says which words are the contract.

A native menu-bar app is planned as a shell over the CLI with no rules of its own. It needs a contract it can parse, and it needs it before Clara is published, because the output then becomes something other people's scripts depend on.

Depends on `toml-config`: the JSON also carries the settings a menu needs, read from the single config definition that change introduces.

## What Changes

- `clara status --json` prints one JSON object and nothing else:
  - the state: idle, recording, or a recording that ended unexpectedly;
  - for a current session: its name, title, summary mode, start time and elapsed seconds;
  - warnings, each with a stable code and the sentence shown today (no call audio captured, mic recording silence);
  - how many sessions are waiting for transcription and how many failed;
  - whether a transcription run is active now, which today can only be guessed from the pending count;
  - the settings a menu needs: the calls folder and the default summary mode;
  - a schema version number.
- `clara summarize … --json` prints one JSON object describing the outcome: summary written, started in the background, a summary already exists, consent needed (with the reason), or an error (with the message). The exit statuses stay as they are: 0, 1, 3 and 4. With `--json` it never asks a question on the terminal; a missing consent is reported as an outcome.
- The text output of `clara status` and `clara summarize` does not change. JSON is opt-in.
- The contract is documented: every field, every outcome and every warning code, with the rule that fields may be added but not renamed or removed within a schema version.

Nothing new leaves the Mac. The JSON goes to standard output on the user's machine. It contains session names and titles, as the text output already does.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `recording`: the Status requirement gains the `--json` form, its fields, the warning codes and the active-transcription flag.
- `summary`: the on-demand requirements gain the `--json` form: one outcome per exit status, the consent reason as a field, and no terminal question when `--json` is given.

`menu-bar` is not modified here; see the first open question.

## Impact

- **Code:** `clara` (`cmd_status`, `cmd_summarize` argument handling), `transcribe.py` (`summarize_call` and `cloud_consent` report an outcome as well as printing), the config module from `toml-config`, and `tests/` (unit tests for the status object in each state and for each summarize outcome).
- **Config keys:** none.
- **Existing data:** none touched. Reading status never writes to `~/Calls` or `~/Calls/.raw`.
- **Docs:** `README.md` (the command list; a short "Scripting" section pointing at the contract), `ARCHITECTURE.md` (§4.4 Commands, §4.4.1 Menu bar, §5.9 Summary, and a new subsection holding the field tables), `HOW-IT-WORKS.md` (no change expected).
- **Dependencies:** none.

## Open questions

To settle in the design, each with a proposed default:

- **Does the SwiftBar plugin switch to JSON now?** Proposed: no. Bash cannot parse JSON without a helper, and the plugin is removed when the native app reaches parity. The plugin stays on the unchanged text output, and the JSON's first consumer is the app. The cost is that the wording coupling lives until then.
- **Who builds the JSON.** Proposed: Python, in or beside the config module, so quoting is never done by hand in bash. `clara status` runs every 5 s from the menu; a stdlib-only Python start measured about 20 ms.
- **Scope.** Proposed: `status` and `summarize` only. `start`, `stop` and `import` are used by the menu only for success or failure, which their exit status already gives. `import --json` can follow if the app needs the per-file report.
- **Times.** Proposed: the start time as an ISO 8601 string with offset, and elapsed time as whole seconds, so a consumer never parses `12m34s`.
