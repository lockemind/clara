"""Tests for `clara status`: the text the SwiftBar plugin parses, and the JSON contract.

Run with the app's Python:  ~/.local/share/clara/venv/bin/python -m unittest discover tests
The golden tests run the real `clara` script from this repo through a temp app folder, with a
temp config and calls folder: never the real ~/Calls or ~/.config/clara.
"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Never look at the real ~/.config/clara, even by accident.
_xdg = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _xdg.name

NO_CALL_AUDIO = "  no call audio captured so far — is the call app's speaker set to the system default?\n"
MIC_SILENT = "  your mic is recording silence — check the input device and microphone permission\n"
INTERRUPTED = "The last recording ended unexpectedly — run: clara stop  (to transcribe what was captured)\n"


def dead_pid() -> int:
    p = subprocess.Popen(["true"])
    p.wait()
    return p.pid


class StatusCase(unittest.TestCase):
    """A temp app folder (symlinks to this repo's files), data folder, config and calls folder. The data
    folder's venv is the Python running the tests, so `clara` never falls back to an installed one in
    ~/.local/share/clara: on a clean machine (CI) there is none, and these tests failed there."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.app, self.xdg, self.calls = base / "app", base / "xdg", base / "calls"
        self.app.mkdir()
        for name in ("clara", "clara_config.py", "clara_status.py", "transcribe.py", "clara_providers.py", "clara_setup.py"):
            if (ROOT / name).exists():
                (self.app / name).symlink_to(ROOT / name)
        self.data = base / "data"
        self.data.mkdir()
        (self.data / "venv").symlink_to(sys.prefix)
        (self.xdg / "clara").mkdir(parents=True)
        self.config(f'CALLS_DIR = "{self.calls}"\nSUMMARY = "off"\n')
        self.raw = self.calls / ".raw"
        self.raw.mkdir(parents=True)

    def config(self, text):
        (self.xdg / "clara" / "config.toml").write_text(text)

    def env(self):
        return {**os.environ, "CLARA_APP_DIR": str(self.app), "CLARA_DATA_DIR": str(self.data),
                "XDG_CONFIG_HOME": str(self.xdg)}

    def clara(self, *args):
        return subprocess.run([str(self.app / "clara"), *args], capture_output=True, text=True, env=self.env())

    def session(self, name="2026-11-30_1430_weekly-sync", title="Weekly sync", mode="local",
                elapsed=754, pid=None, me=True, others=True, current=True):
        """A session folder; `current` makes it the recording `.current` points at."""
        s = self.raw / name
        s.mkdir()
        (s / "title").write_text(title + "\n")
        (s / "summary").write_text(mode + "\n")
        (s / "started").write_text(f"{int(time.time()) - elapsed}\n")
        if pid is not None:
            (s / "record.pid").write_text(f"{pid}\n")
        for track, sound in (("me.wav", me), ("others.wav", others)):
            (s / track).write_bytes(b"\0" * 4096 + (b"\1\2" if sound else b"\0\0") * 1000)
        if current:
            (self.raw / ".current").write_text(f"{s}\n")
        return s

    def finished(self, name, failed=False):
        s = self.raw / name
        s.mkdir()
        (s / "done").touch()
        if failed:
            (s / "failed").write_text("RuntimeError('x')")
        return s


class StatusTextTest(StatusCase):
    """The text output, byte for byte: the SwiftBar plugin matches on it."""

    def assertStatus(self, *expected):
        r = self.clara("status")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(r.stdout, expected)

    def recording(self, extra=""):
        # elapsed is 754 s when the session is written; allow for the clock ticking once.
        return [f"● Recording 2026-11-30_1430_weekly-sync ({t})\n{extra}" for t in ("12m34s", "12m35s")]

    def test_idle(self):
        self.assertStatus("Not recording.\n")

    def test_recording(self):
        self.session(pid=os.getpid())
        self.assertStatus(*self.recording())

    def test_recording_with_no_call_audio(self):
        self.session(pid=os.getpid(), others=False)
        self.assertStatus(*self.recording(NO_CALL_AUDIO))

    def test_recording_with_a_silent_mic(self):
        self.session(pid=os.getpid(), me=False)
        self.assertStatus(*self.recording(MIC_SILENT))

    def test_recording_with_both_tracks_silent(self):
        self.session(pid=os.getpid(), me=False, others=False)
        self.assertStatus(*self.recording(NO_CALL_AUDIO + MIC_SILENT))

    def test_recording_before_the_tracks_exist(self):
        s = self.session(pid=os.getpid())
        (s / "me.wav").unlink()
        (s / "others.wav").unlink()
        self.assertStatus(*self.recording(NO_CALL_AUDIO + MIC_SILENT))

    def test_interrupted(self):
        self.session(pid=dead_pid())
        self.assertStatus(INTERRUPTED)

    def test_interrupted_without_a_pid_file(self):
        self.session()
        self.assertStatus(INTERRUPTED)

    def test_current_pointing_at_a_missing_folder_is_idle(self):
        (self.raw / ".current").write_text(f"{self.raw / 'gone'}\n")
        self.assertStatus("Not recording.\n")

    def test_two_pending(self):
        self.finished("a")
        self.finished("b")
        self.assertStatus(f"Not recording.\n2 recording(s) waiting for / in transcription (log: {self.raw}/process.log)\n")

    def test_one_failed(self):
        self.finished("a", failed=True)
        self.assertStatus(f"Not recording.\n1 recording(s) waiting for / in transcription (log: {self.raw}/process.log)\n"
                          "1 recording(s) failed to transcribe — retry with: clara process\n")

    def test_recording_with_a_queue(self):
        self.session(pid=os.getpid(), others=False)
        self.finished("a")
        self.assertStatus(*(t + f"1 recording(s) waiting for / in transcription (log: {self.raw}/process.log)\n"
                            for t in self.recording(NO_CALL_AUDIO)))

    def test_a_hidden_session_folder_is_counted(self):
        self.finished(".hidden")
        self.assertStatus(f"Not recording.\n1 recording(s) waiting for / in transcription (log: {self.raw}/process.log)\n")


class ModuleTextTest(StatusTextTest):
    """The same golden text, produced by clara_status.py directly."""

    def clara(self, *args):
        assert args == ("status",)
        return subprocess.run([sys.executable, str(ROOT / "clara_status.py")], capture_output=True, text=True,
                              env=self.env())


import json  # noqa: E402  (after the golden tests, which need no module import)
from datetime import datetime  # noqa: E402

import clara_config  # noqa: E402
import clara_status as cs  # noqa: E402


class StatusObjectTest(StatusCase):
    def values(self):
        return clara_config.load(self.xdg / "clara")

    def status(self, now=None):
        return cs.status(self.values(), now)

    def test_idle(self):
        self.assertEqual(self.status(), {
            "schema": 1, "state": "idle", "session": None, "warnings": [], "pending": 0, "failed": 0,
            "transcribing": False, "config": {"calls_dir": str(self.calls), "summary": "off", "cloud_label": "Claude"},
            "version": None,
        })

    def test_recording_for_12_minutes_34_seconds(self):
        s = self.session(pid=os.getpid(), elapsed=0)
        started = int((s / "started").read_text())
        st = self.status(now=started + 754)
        self.assertEqual(st["state"], "recording")
        self.assertEqual(st["session"], {
            "name": "2026-11-30_1430_weekly-sync", "title": "Weekly sync", "summary": "local",
            "started": datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds"),
            "elapsed_seconds": 754,
        })
        self.assertRegex(st["session"]["started"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")

    def test_recorder_crashed(self):
        self.session(pid=dead_pid())
        st = self.status()
        self.assertEqual(st["state"], "interrupted")
        self.assertEqual(st["session"]["name"], "2026-11-30_1430_weekly-sync")
        self.assertIsNone(st["session"]["elapsed_seconds"])
        self.assertEqual(st["warnings"], [])

    def test_missing_session_files_are_null(self):
        s = self.session(pid=os.getpid())
        for name in ("title", "summary", "started"):
            (s / name).unlink()
        self.assertEqual(self.status()["session"] | {"name": None},
                         {"name": None, "title": None, "summary": None, "started": None, "elapsed_seconds": None})

    def test_output_not_routed(self):
        self.session(pid=os.getpid(), others=False)
        self.assertEqual(self.status()["warnings"], [{
            "code": "no_call_audio",
            "message": "no call audio captured so far — is the call app's speaker set to the system default?",
        }])

    def test_tap_gets_nothing(self):
        s = self.session(pid=os.getpid(), others=False)
        (s / "capture").write_text("tap\n")
        self.assertEqual(self.status()["warnings"], [{
            "code": "no_call_audio",
            "message": "no call audio captured so far — is Clara allowed to record system audio? (System Settings → Privacy & Security)",
        }])

    def test_both_tracks_silent(self):
        self.session(pid=os.getpid(), others=False, me=False)
        self.assertEqual([w["code"] for w in self.status()["warnings"]], ["no_call_audio", "mic_silent"])

    def test_sound_anywhere_after_the_header_counts(self):
        s = self.session(pid=os.getpid())
        (s / "others.wav").write_bytes(b"\0" * (3 << 20) + b"\1")
        (s / "me.wav").write_bytes(b"\7" * 4096 + b"\0" * 100)  # sound only in the header
        self.assertEqual([w["code"] for w in self.status()["warnings"]], ["mic_silent"])

    def test_failed_session_nothing_running(self):
        self.finished("a", failed=True)
        st = self.status()
        self.assertEqual((st["pending"], st["failed"], st["transcribing"]), (1, 1, False))

    def test_a_run_is_transcribing_one_of_two_sessions(self):
        self.finished("a")
        self.finished("b")
        (self.raw / ".lock").write_text(f"{os.getpid()}\n")
        st = self.status()
        self.assertEqual((st["pending"], st["transcribing"]), (2, True))

    def test_transcribing_is_false_without_a_live_pid(self):
        for content in (None, "", "garbage\n", f"{dead_pid()}\n"):
            with self.subTest(content=content):
                (self.raw / ".lock").unlink(missing_ok=True)
                if content is not None:
                    (self.raw / ".lock").write_text(content)
                self.assertFalse(self.status()["transcribing"])

    def test_custom_calls_folder(self):
        self.config('CALLS_DIR = "~/Work/Calls"\nSUMMARY = "local"\n')
        self.assertEqual(self.status()["config"], {"calls_dir": f"{Path.home()}/Work/Calls", "summary": "local",
                                                   "cloud_label": "Claude"})

    def test_cloud_label_for_an_endpoint(self):
        self.config(f'CALLS_DIR = "{self.calls}"\nSUMMARY_CLOUD_PROVIDER = "openai-compatible"\n'
                    'SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"\nSUMMARY_CLOUD_MODEL = "m"\n')
        self.assertEqual(self.status()["config"]["cloud_label"], "llm.example.com")


class StatusJsonTest(StatusCase):
    def run_json(self):
        r = subprocess.run([sys.executable, str(ROOT / "clara_status.py"), "--json"], capture_output=True,
                           text=True, env=self.env())
        self.assertTrue(r.stdout.endswith("\n") and r.stdout.count("\n") == 1, r.stdout)
        return r, json.loads(r.stdout)

    def test_one_object_for_every_state(self):
        cases = {
            "idle": lambda: None,
            "recording": lambda: self.session(pid=os.getpid(), others=False),
            "interrupted": lambda: self.session(pid=dead_pid()),
        }
        for state, make in cases.items():
            with self.subTest(state=state):
                for p in self.raw.iterdir():
                    subprocess.run(["rm", "-rf", str(p)], check=True)
                make()
                self.finished("q", failed=True)
                r, obj = self.run_json()
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(obj["state"], state)
                self.assertEqual(set(obj), {"schema", "state", "session", "warnings", "pending", "failed",
                                            "transcribing", "config", "version"})
                self.assertEqual(obj["schema"], 1)

    def test_version_unknown_without_the_file(self):
        r, obj = self.run_json()
        self.assertIsNone(obj["version"])

    def test_version_is_the_installed_line(self):
        # Read beside the clara_status.py that runs: the app folder's link, not the repo's file.
        (self.app / "installed-version").write_text("clara 0.1.0 (a1b2c3d, installed 2026-12-04)\n")
        r = subprocess.run([sys.executable, str(self.app / "clara_status.py"), "--json"], capture_output=True,
                           text=True, env=self.env())
        self.assertEqual(json.loads(r.stdout)["version"], "clara 0.1.0 (a1b2c3d, installed 2026-12-04)")

    def test_non_ascii_title_is_kept(self):
        self.session(pid=os.getpid(), title='Reunião "semanal"')
        r, obj = self.run_json()
        self.assertEqual(obj["session"]["title"], 'Reunião "semanal"')

    def test_invalid_config(self):
        self.config("KEEP_AUDIO = 1\n")
        r, obj = self.run_json()
        self.assertEqual(r.returncode, 1)
        toml = self.xdg / "clara" / "config.toml"
        self.assertEqual(obj, {"schema": 1, "error": f"{toml}: KEEP_AUDIO must be true or false, not 1"})

    def test_removed_call_output(self):
        self.config('CALL_OUTPUT = "Headset + BlackHole"\n')
        r, obj = self.run_json()
        self.assertEqual(r.returncode, 1)
        toml = self.xdg / "clara" / "config.toml"
        self.assertEqual(obj, {"schema": 1, "error": f"{toml}: CALL_OUTPUT was removed: "
                                                     "Clara now builds the call output itself; delete this line"})


class StatusChangesNothingTest(StatusCase):
    def snapshot(self):
        return sorted((str(p), p.stat().st_size, p.stat().st_mtime_ns)
                      for p in self.calls.parent.rglob("*") if not p.is_symlink())

    def test_both_outputs_leave_every_file_alone(self):
        self.session(pid=os.getpid(), others=False)
        self.finished("a", failed=True)
        for with_lock in (False, True):
            with self.subTest(with_lock=with_lock):
                if with_lock:
                    (self.raw / ".lock").write_text(f"{os.getpid()}\n")
                before = self.snapshot()
                for args in ([], ["--json"]):
                    r = subprocess.run([sys.executable, str(ROOT / "clara_status.py"), *args],
                                       capture_output=True, text=True, env=self.env())
                    self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.snapshot(), before)
                self.assertEqual((self.raw / ".lock").exists(), with_lock)

    def test_a_missing_calls_folder_is_not_created(self):
        subprocess.run(["rm", "-rf", str(self.calls)], check=True)
        r = subprocess.run([sys.executable, str(ROOT / "clara_status.py"), "--json"], capture_output=True,
                           text=True, env=self.env())
        self.assertEqual(json.loads(r.stdout)["state"], "idle")
        self.assertFalse(self.calls.exists())

    def test_import_loads_neither_numpy_nor_the_transcriber(self):
        r = subprocess.run([sys.executable, "-c", "import sys, clara_status; "
                            "print('numpy' in sys.modules, 'transcribe' in sys.modules)"],
                           capture_output=True, text=True, cwd=ROOT, env=self.env())
        self.assertEqual(r.stdout.split(), ["False", "False"], r.stderr)



class CliJsonTest(StatusCase):
    """`--json` through the real `clara` script: outcomes, config errors, unknown options."""

    def json_of(self, r):
        self.assertTrue(r.stdout.endswith("\n") and r.stdout.count("\n") == 1, (r.stdout, r.stderr))
        return json.loads(r.stdout)

    def test_status_json_through_the_cli(self):
        obj = self.json_of(self.clara("status", "--json"))
        self.assertEqual((obj["state"], obj["config"]["calls_dir"]), ("idle", str(self.calls)))

    def test_summarize_a_missing_call(self):
        r = self.clara("summarize", "nope", "--private", "--json")
        self.assertEqual(r.returncode, 1)
        obj = self.json_of(r)
        self.assertEqual((obj["outcome"], obj["call"]), ("error", None))
        self.assertIn("No transcript", obj["message"])

    def test_import_reminds_to_choose_a_summary_until_one_is_chosen(self):
        hint = "Summaries are off until you choose: run clara setup."
        missing = str(self.calls / "nope.m4a")  # nothing is imported or transcribed
        self.config(f'CALLS_DIR = "{self.calls}"\n')
        r = self.clara("import", missing)
        self.assertEqual(r.stdout.splitlines()[0], hint, r.stderr)
        for flag in ("--no-summary", "--private", "--cloud"):  # a flag chose for this call
            with self.subTest(flag=flag):
                self.assertNotIn(hint, self.clara("import", flag, missing).stdout)
        self.config(f'CALLS_DIR = "{self.calls}"\nSUMMARY = "off"\n')  # writing it counts as a choice
        self.assertNotIn(hint, self.clara("import", missing).stdout)

    def test_summarize_without_a_mode_when_none_is_chosen(self):
        for args in (("summarize", "nope"), ("summarize", "nope", "--json")):
            with self.subTest(args=args):
                r = self.clara(*args)
                self.assertEqual(r.returncode, 1)
                self.assertIn("Choose a summary: add --private (on this Mac) or --cloud.", r.stdout)

    def test_invalid_config(self):
        self.config("KEEP_AUDIO = 1\n")
        toml = self.xdg / "clara" / "config.toml"
        for args in (("status", "--json"), ("summarize", "x", "--json")):
            with self.subTest(args=args):
                r = self.clara(*args)
                self.assertEqual(r.returncode, 1)
                self.assertEqual(self.json_of(r), {"schema": 1, "error": f"{toml}: KEEP_AUDIO must be true or false, not 1"})

    def test_unknown_option(self):
        for cmd in (("status",), ("summarize", "x")):
            with self.subTest(cmd=cmd):
                r = self.clara(*cmd, "--bogus", "--json")
                self.assertEqual(r.returncode, 1)
                self.assertEqual(self.json_of(r), {"schema": 1, "error": "unknown option: --bogus"})
                r = self.clara(*cmd, "--bogus")
                self.assertEqual((r.returncode, r.stdout, r.stderr), (1, "", "clara: unknown option: --bogus\n"))

    def test_text_output_without_json_is_unchanged(self):
        self.config("KEEP_AUDIO = 1\n")
        r = self.clara("status")
        self.assertEqual(r.stdout, "")
        self.assertTrue(r.stderr.startswith("clara: ") and r.stderr.endswith("not 1\n"))

if __name__ == "__main__":
    unittest.main()
