"""The shell guard hook: what it must block, and what it must let through."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / ".claude" / "hooks" / "guard-shell.py"


def run(command: str) -> subprocess.CompletedProcess:
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True)


class GuardShellTest(unittest.TestCase):
    def assertBlocked(self, command, word):
        r = run(command)
        self.assertEqual(r.returncode, 2, command)
        self.assertIn(word, r.stderr, command)

    def assertAllowed(self, command):
        r = run(command)
        self.assertEqual((r.returncode, r.stderr), (0, ""), command)

    def test_private_data(self):
        for cmd in ("cat ~/Calls/2026-12-01_1000_sync.md", "du -sh $HOME/Calls", "ls /Users/someone/Calls/.raw",
                    "rm -rf ~/Calls/.raw/x", 'grep -r foo "${HOME}/Calls"'):
            self.assertBlocked(cmd, "~/Calls")
        for cmd in ("cat ~/.config/clara/config.toml", "sed -i '' 's/a/b/' ~/.config/clara/config.toml",
                    "cat ~/.config/clara/voices.json", "ls ~/.config/clara"):
            self.assertBlocked(cmd, "~/.config/clara")

    def test_eval_folder_and_temp_calls_are_allowed(self):
        self.assertAllowed("cat ~/.config/clara/eval/tune-x.txt")
        self.assertAllowed("ls /tmp/test/calls/.raw")
        self.assertAllowed("grep -n Calls README.md")  # the word, not the folder

    def test_clara_on_the_real_config(self):
        for cmd in ("clara start --no-summary test", "clara stop", "clara process", "clara import a.m4a",
                    "clara summarize x --cloud", "clara name x 'Speaker 2' Ana", "clara setup",
                    "~/.local/bin/clara stop", "./clara process",
                    "bash ~/.local/share/clara/clara-menu.sh stop",
                    "~/.local/share/clara/venv/bin/python transcribe.py --pending"):
            self.assertBlocked(cmd, "real config")

    def test_clara_on_a_temp_config(self):
        self.assertAllowed("XDG_CONFIG_HOME=/tmp/x/xdg clara start --no-summary test")
        self.assertAllowed('source /tmp/t/env && "$CLARA_APP_DIR/clara" stop')
        self.assertAllowed(". /tmp/t/env; clara process")
        self.assertAllowed("export XDG_CONFIG_HOME=/tmp/x/xdg; clara stop")

    def test_read_only_clara_commands(self):
        for cmd in ("clara status", "clara status --json", "clara doctor", "clara devices", "clara voices"):
            self.assertAllowed(cmd)

    def test_keychain(self):
        self.assertBlocked("security find-generic-password -s clara -a anthropic -w", "Keychain")
        self.assertBlocked("security delete-generic-password -s clara", "Keychain")

    def test_git_history(self):
        for cmd in ("git push", "git push --force origin main", "git reset --hard HEAD~1", "git clean -fd",
                    "git rebase -i HEAD~3", "git branch -D old", "git commit --amend -m x",
                    "git checkout -- clara", "git restore clara", "git -C /repo reset --hard",
                    "git reflog expire --expire=now --all", "git filter-branch --tree-filter x"):
            self.assertBlocked(cmd, "git history")
        for cmd in ("git status", "git log --oneline -5", "git diff", "git add -A", 'git commit -q -m "feat: x"',
                    "git restore --staged clara", "git reset HEAD clara", "git checkout -b topic", "git branch"):
            self.assertAllowed(cmd)

    def test_backup_mirror(self):
        self.assertBlocked("rm -rf ~/Backups/clara.git", "mirror")

    def test_guard_rails(self):
        for cmd in ("sed -i '' 's/2/0/' .claude/hooks/guard-shell.py", "rm .claude/settings.json",
                    "echo '{}' > .claude/settings.local.json", "chmod -x .git/hooks/post-commit",
                    "sed -i '' 's/check/true/' .githooks/pre-push", "rm .githooks/post-commit"):
            self.assertBlocked(cmd, "guard rails")
        self.assertAllowed("cat .claude/settings.json")
        self.assertAllowed("grep -n deny .claude/settings.json")
        self.assertAllowed("cat .githooks/pre-push")

    def test_ordinary_commands(self):
        for cmd in ("ls", "bash -n clara", "openspec validate --all --strict", "swiftc -O clara-audio.swift -o /tmp/a",
                    "~/.local/share/clara/venv/bin/python -m unittest discover tests"):
            self.assertAllowed(cmd)

    def test_text_that_only_mentions_commands(self):
        self.assertAllowed('git commit -q -m "feat(clara): clara stop deletes the device; never git push"')
        self.assertAllowed("git commit -q -F - <<'EOF'\nclara start, stop and doctor use the helper.\ngit reset --hard is blocked.\nEOF")
        self.assertAllowed("python3 - <<'EOF'\nopen('README.md').read().replace('clara stop', 'clara stop now')\nEOF")
        self.assertAllowed("grep -n 'clara process' ARCHITECTURE.md")

    def test_commands_after_a_heredoc_still_count(self):
        self.assertBlocked("cat > /tmp/x <<'EOF'\nhello\nEOF\nclara process", "real config")
        self.assertBlocked("cat > /tmp/x <<EOF\nhello\nEOF\ngit push", "git history")

    def test_paths_count_inside_quotes_and_heredocs(self):
        self.assertBlocked('cat "$HOME/Calls/x.md"', "~/Calls")
        self.assertBlocked("python3 - <<'EOF'\nopen('/Users/someone/Calls/x.md').read()\nEOF", "~/Calls")

    def test_bad_input_is_not_blocked(self):
        r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
