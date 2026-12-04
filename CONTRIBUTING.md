# Contributing to Clara

Thanks for helping. Clara records and transcribes calls, so two rules come before everything else:

- **Never put real call content anywhere public**: not in issues, pull requests, tests, specs or examples. No transcripts, audio, names of people on calls, or session folder names (they contain titles and names). Use invented examples ("Ana", "Weekly sync") and synthetic audio (`say`, an `ffmpeg` sine tone).
- **Never make a test send a transcript off the Mac.** Test with `SUMMARY = "off"`, `--private`, a stub OpenAI-compatible server on 127.0.0.1, or the providers' stubbed unit tests. API keys never go in `config.toml`, a command line or a log.

## Set up

You need what the README lists (Apple Silicon, macOS 14+, Homebrew, the Command Line Tools).

```bash
git clone https://github.com/lockemind/clara && cd clara
./install.sh            # Homebrew packages, the app in ~/.local/share/clara, then clara setup
./install.sh --update   # after each edit: installs your changes in seconds
clara --version         # names the commit that is installed
```

The repo is not what runs: `clara` runs the copy in `~/.local/share/clara`, so run `./install.sh --update` before trying a change (not during a recording).

## Check a change

```bash
scripts/check.sh
```

It runs the unit tests (no audio or models needed), `bash -n` on the shell scripts, the audio helper build, `openspec validate --all --strict` (npm: `@fission-ai/openspec`) and the formula's style, in about 20 seconds with the venv `./install.sh` built. `./install.sh` also switches on the repo's hooks (`git config core.hooksPath .githooks`), so it runs before every `git push` (skip once with `--no-verify`). Run it before opening a pull request: nothing checks pull requests automatically.

CI (`.github/workflows/ci.yml`) runs the same checks on a clean Mac with the whole lock installed, but only for a release tag or when started from the Actions tab: it is heavy.

To try something end to end without touching your own calls or settings, `scripts/test-env.sh <dir>` makes a throwaway Clara (the repo's files, a temp config whose calls folder is in `<dir>`, summaries off); `source <dir>/env`, then run `"$CLARA_APP_DIR/clara" …`. To check audio capture, play a 1 kHz tone during a test recording and measure it with `scripts/tone-check.py <session>`. Testing `clara setup` itself: set `CLARA_DATA_DIR` to a temp folder too, and `CLARA_APP_DIR` to your installed folder, so it doesn't relink your menu bar item.

## Python packages

`requirements.txt` lists the top-level packages and why each is there; `requirements.lock` pins every package with hashes and is what gets installed. To add or change one: edit `requirements.txt`, run `scripts/lock.sh` (needs `uv`: `brew install uv`), then `./install.sh --update`, and commit both files. Never edit the lock by hand.

## How changes are made

- **Read first:** `openspec/specs/<capability>/spec.md` says what Clara must do; [ARCHITECTURE.md](ARCHITECTURE.md) explains how and why; [HOW-IT-WORKS.md](HOW-IT-WORKS.md) is the plain-language version.
- **A change in behaviour is an [OpenSpec](https://github.com/Fission-AI/OpenSpec) change** in `openspec/changes/`: a proposal, the spec changes, a design and tasks, then the code, then archiving it, which updates `openspec/specs/`. Three kinds: `spec-driven` (new or changed behaviour), `bugfix` (a check that fails before the fix and passes after), `tuning` (quality measured on recordings, reported as numbers only).
- **Docs move with the code:** update README, ARCHITECTURE and HOW-IT-WORKS where they describe what changed.
- **Investigations and plans** that change no behaviour go in `docs/initiatives/`, with a row in its README.
- **Style:** small functions, short comments that say *why*, the standard library first. `clara_config.py` and `clara_status.py` stay standard-library only.
- **Commits:** conventional, with a scope (`fix(clara): …`, `feat(transcribe): …`, `docs: …`), one concern each.

## Releasing (maintainers)

ARCHITECTURE §2, "Releasing": set `VERSION`, tag `vX.Y.Z`, then fill the formula's `url` and `sha256` from the tag's archive.
