"""Unit tests for clara_setup.py, driven with a fake terminal (answers fed to input()).

Run with the app's Python:  ~/.local/share/clara/venv/bin/python -m unittest discover tests
"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_xdg = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _xdg.name

import clara_config as cc
import clara_setup as cs

NO_ENV_KEYS = {k: v for k, v in os.environ.items() if not k.startswith("CLARA_")}
# A user's file: comments, odd spacing and keys in their own order, all of which must survive.
USER_FILE = """# my Clara settings
CALLS_DIR = "~/Work calls"   # where they go

# SUMMARY = "off"
KEEP_AUDIO = true
SUMMARY_LOCAL_PROVIDER = "mlx"
#   a comment about nothing
"""


class SetupCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "clara"
        self.toml = self.folder / "config.toml"
        patcher = mock.patch.dict(os.environ, NO_ENV_KEYS | {"XDG_CONFIG_HOME": tmp.name}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_setup(self, *answers, tty=True, keychain=None, store_ok=True, typed="sk-typed-key"):
        """Run `clara setup` answering `answers` in turn: (exit status, printed text).
        A fake Keychain: `keychain` is the anthropic item's value (None: no item; "" an empty one),
        and `typed` is what the user types at security's own prompt when a key is stored."""
        self.keychain = {} if keychain is None else {"anthropic": keychain}

        def run(args, **kwargs):
            account = args[args.index("-a") + 1] if "-a" in args else None
            if args[1] == "find-generic-password":
                if account not in self.keychain:
                    return mock.Mock(returncode=44, stdout="", stderr="")
                return mock.Mock(returncode=0, stdout=self.keychain[account] + "\n" if "-w" in args else "", stderr="")
            if args[1] == "add-generic-password":
                if store_ok:
                    self.keychain[account] = typed
                return mock.Mock(returncode=0 if store_ok else 1)
            if args[1] == "delete-generic-password":
                self.keychain.pop(account, None)
                return mock.Mock(returncode=0)
            raise AssertionError(f"unexpected command {args}")
        out = io.StringIO()
        feed = iter(answers)
        # One patch covers clara_providers too: both modules use the same subprocess module.

        def answer(prompt):
            out.write(prompt)
            try:
                return next(feed)
            except StopIteration:
                raise EOFError from None
        with mock.patch.object(cs.sys.stdin, "isatty", return_value=tty), \
                mock.patch("builtins.input", side_effect=answer), \
                mock.patch.object(cs.subprocess, "run", side_effect=run) as self.run_mock, \
                mock.patch.object(cs.cp, "mlx_downloaded", return_value=True), \
                redirect_stdout(out):
            rc = cs.main([])
        return rc, out.getvalue()

    def write(self, text):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.toml.write_text(text)


class SetupTest(SetupCase):
    def test_private_summaries_with_mlx_change_only_two_lines(self):
        self.write(USER_FILE)
        rc, out = self.run_setup("1", "1", "")  # local, mlx, Enter for the model
        self.assertEqual(rc, 0, out)
        before, after = USER_FILE.split("\n"), self.toml.read_text().split("\n")
        self.assertEqual(len(before), len(after))
        changed = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(changed, [('# SUMMARY = "off"', 'SUMMARY = "local"')])
        values = cc.load(self.folder)
        self.assertEqual((values["SUMMARY"], values["SUMMARY_LOCAL_PROVIDER"]), ("local", "mlx"))

    def test_keys_missing_from_the_file_are_appended(self):
        self.write('CALLS_DIR = "/tmp/calls"\n')
        rc, out = self.run_setup("local", "mlx", "")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.toml.read_text(),
                         'CALLS_DIR = "/tmp/calls"\nSUMMARY = "local"\nSUMMARY_LOCAL_PROVIDER = "mlx"\n')

    def test_no_file_starts_from_the_template(self):
        rc, out = self.run_setup("3")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.toml.read_text(), cc.template().replace('# SUMMARY = "off"', 'SUMMARY = "off"'))
        self.assertIs(cc.load(self.folder)["SUMMARY_CHOSEN"], True)

    def test_consent_given_saves_the_cloud_choice(self):
        self.write(USER_FILE)
        rc, out = self.run_setup("cloud", "anthropic", "", "y", keychain="sk-stored")
        self.assertEqual(rc, 0, out)
        self.assertIn("It goes to Claude (the Anthropic API).", out)
        self.assertIn("Send every call recorded as cloud there? [y/N] ", out)
        self.assertIn("Using the API key from the Keychain.", out)
        values = cc.load(self.folder)
        self.assertEqual((values["SUMMARY"], values["SUMMARY_CLOUD_PROVIDER"]), ("cloud", "anthropic"))

    def test_consent_refused_changes_nothing(self):
        self.write(USER_FILE)
        before = self.toml.stat().st_mtime_ns
        rc, out = self.run_setup("cloud", "anthropic", "", "")
        self.assertEqual(rc, 1)
        self.assertTrue(out.rstrip().endswith("Nothing was changed."), out)
        self.assertEqual(self.toml.read_text(), USER_FILE)
        self.assertEqual(self.toml.stat().st_mtime_ns, before)
        for call in self.run_mock.call_args_list:  # and no key was stored
            self.assertNotEqual(call.args[0][1], "add-generic-password")

    def test_no_terminal(self):
        self.write(USER_FILE)
        rc, out = self.run_setup(tty=False)
        self.assertEqual((rc, out), (1, "clara setup asks questions: run it in a terminal.\n"))
        self.assertEqual(self.toml.read_text(), USER_FILE)

    def test_old_bash_config_alone_stops(self):
        self.folder.mkdir(parents=True)
        (self.folder / "config").write_text("SUMMARY=cloud\n")
        rc, out = self.run_setup("1", "1", "")
        self.assertEqual(rc, 1)
        self.assertIn(f"{self.folder / 'config'} is no longer read.", out)
        self.assertFalse(self.toml.exists())

    def test_ctrl_d_changes_nothing(self):
        self.write(USER_FILE)
        rc, out = self.run_setup("cloud")
        self.assertEqual(rc, 1)
        self.assertTrue(out.rstrip().endswith("Nothing was changed."))
        self.assertEqual(self.toml.read_text(), USER_FILE)

    def test_a_cloud_slot_on_this_mac_needs_no_consent(self):
        rc, out = self.run_setup("cloud", "openai-compatible", "m1", "http://127.0.0.1:8080/v1", "")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("[y/N] \n", out.split("Base URL")[1].split("Does the server")[0])
        self.assertIn("is on this Mac", out)
        values = cc.load(self.folder)
        self.assertEqual((values["SUMMARY_CLOUD_MODEL"], values["SUMMARY_CLOUD_BASE_URL"]),
                         ("m1", "http://127.0.0.1:8080/v1"))

    def test_a_remote_url_is_refused_for_the_local_slot(self):
        rc, out = self.run_setup("local", "openai-compatible", "m1", "https://llm.example.com/v1",
                                 "http://localhost:11434/v1", "")
        self.assertEqual(rc, 0, out)
        self.assertIn("must be localhost, 127.0.0.1 or ::1, not llm.example.com", out)
        self.assertEqual(cc.load(self.folder)["SUMMARY_LOCAL_BASE_URL"], "http://localhost:11434/v1")

    def test_storing_a_key_runs_security_without_the_key(self):
        rc, out = self.run_setup("cloud", "anthropic", "", "y", "")
        self.assertEqual(rc, 0, out)
        stored = [c.args[0] for c in self.run_mock.call_args_list if c.args[0][1] == "add-generic-password"]
        self.assertEqual(stored, [["security", "add-generic-password", "-U", "-s", "clara", "-a", "anthropic", "-w"]])
        self.assertNotIn("KEY", self.toml.read_text())

    def test_an_empty_key_is_not_kept(self):
        rc, out = self.run_setup("cloud", "anthropic", "", "y", "", typed="")
        self.assertEqual(rc, 0, out)
        self.assertIn("No key was typed, so nothing was stored. Set CLARA_ANTHROPIC_API_KEY", out)
        self.assertNotIn("Stored in the Keychain", out)
        self.assertEqual(self.keychain, {})

    def test_an_empty_keychain_item_is_offered_again(self):
        rc, out = self.run_setup("cloud", "anthropic", "", "y", "", keychain="")
        self.assertEqual(rc, 0, out)
        self.assertIn("The Keychain item for anthropic is empty; it will be replaced.", out)
        self.assertNotIn("Using the API key", out)
        self.assertEqual(self.keychain, {"anthropic": "sk-typed-key"})

    def test_a_refused_key_still_saves_and_says_what_to_do(self):
        rc, out = self.run_setup("cloud", "anthropic", "", "y", "n")
        self.assertEqual(rc, 0, out)
        self.assertIn("Until there is a key, cloud summaries fail: set CLARA_ANTHROPIC_API_KEY", out)


class SetKeysTest(unittest.TestCase):
    def test_replaces_the_active_line_before_a_commented_one(self):
        text = '# SUMMARY = "off"\nSUMMARY = "cloud"\n'
        self.assertEqual(cs.set_keys(text, {"SUMMARY": "local"}), '# SUMMARY = "off"\nSUMMARY = "local"\n')

    def test_a_key_that_starts_another_key_is_not_matched(self):
        text = 'SUMMARY_CLOUD_MODEL = "x"\n'
        self.assertEqual(cs.set_keys(text, {"SUMMARY": "off"}), 'SUMMARY_CLOUD_MODEL = "x"\nSUMMARY = "off"\n')

    def test_a_file_without_a_final_newline(self):
        self.assertEqual(cs.set_keys('KEEP_AUDIO = true', {"SUMMARY": "off"}), 'KEEP_AUDIO = true\nSUMMARY = "off"')


if __name__ == "__main__":
    unittest.main()
