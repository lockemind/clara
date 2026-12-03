"""Unit tests for the pure logic in transcribe.py (no audio, no models).

Run with the app's Python:  ~/.local/share/clara/venv/bin/python -m unittest discover tests
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# transcribe reads config.toml at import: point it at an empty folder, never the real ~/.config/clara.
_xdg = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _xdg.name

import transcribe as tr
from transcribe import Line


def seg(text, no_speech_prob=0.0, compression_ratio=1.0):
    return {"text": text, "no_speech_prob": no_speech_prob, "compression_ratio": compression_ratio}


BY = {"cloud": "claude-opus-5-5 through the claude CLI",
      "local": "the local model Qwen3-30B-A3B-Instruct-2507-4bit with MLX on this Mac"}


def providers(cloud="cloud", local="local", cloud_by=BY["cloud"], local_by=BY["local"]):
    """Patch clara_providers.ask with one stub per slot: (patcher, cloud, local). Each stub gets the
    prompt; `cloud`/`local` is its reply text, or a dict of Mock settings (e.g. side_effect)."""
    stubs = {}
    for slot, reply, by in (("cloud", cloud, cloud_by), ("local", local, local_by)):
        settings = reply if isinstance(reply, dict) else {"return_value": tr.clara_providers.Reply(reply, by)}
        stubs[slot] = mock.Mock(**settings)
    patcher = mock.patch.object(tr.clara_providers, "ask",
                                side_effect=lambda slot, values, prompt: stubs[slot](prompt))
    return patcher, stubs["cloud"], stubs["local"]


def cloud_slot(text):
    """Patch transcribe's CONFIG with a cloud slot from config.toml `text`."""
    return mock.patch.object(tr, "CONFIG", tr.clara_config.parse(text, Path("/tmp/clara/config.toml")))


class TranscriberConfigTest(unittest.TestCase):
    """The transcriber reads config.toml itself; clara passes it nothing."""

    def run_py(self, toml, code, **env):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "clara").mkdir()
            (Path(tmp) / "clara" / "config.toml").write_text(toml)
            return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT,
                                  env={**os.environ, "XDG_CONFIG_HOME": tmp, **env}), tmp

    def test_settings_come_from_the_file_not_the_environment(self):
        r, tmp = self.run_py('CALLS_DIR = "/tmp/a"\nKEEP_AUDIO = true\nDIARIZATION_MODEL = "org/m"\n',
                             "import transcribe as t; print(t.CALLS_DIR, t.KEEP_AUDIO, t.DIARIZATION_MODEL, t.VOICES_FILE)",
                             CALLS_DIR="/tmp/b", KEEP_AUDIO="0", DIARIZATION_MODEL="org/env")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), ["/tmp/a", "True", "org/m", f"{tmp}/clara/voices.json"])

    def test_invalid_config_exits_1_with_the_message(self):
        r, tmp = self.run_py('KEEP_AUDIO = 1\n', "import transcribe")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, f"clara: {tmp}/clara/config.toml: KEEP_AUDIO must be true or false, not 1\n")


class TimestampTest(unittest.TestCase):
    def test_minutes_and_seconds(self):
        self.assertEqual(tr.ts(0), "00:00")
        self.assertEqual(tr.ts(192.9), "03:12")

    def test_hours_appear_only_when_needed(self):
        self.assertEqual(tr.ts(3599), "59:59")
        self.assertEqual(tr.ts(3725), "1:02:05")


class MergeTest(unittest.TestCase):
    def test_joins_same_speaker_and_language_within_gap(self):
        out = tr.merge([Line(0, 2, "Me", "en", "Hello."), Line(3, 4, "Me", "en", "How are you?")])
        self.assertEqual([(l.start, l.end, l.text) for l in out], [(0, 4, "Hello. How are you?")])

    def test_keeps_lines_apart_beyond_gap(self):
        gap = tr.MERGE_GAP_SECONDS + 0.1
        out = tr.merge([Line(0, 2, "Me", "en", "a"), Line(2 + gap, 5, "Me", "en", "b")])
        self.assertEqual(len(out), 2)

    def test_long_monologue_is_cut_into_timestamped_lines(self):
        step = tr.MAX_TURN_SECONDS / 2
        out = tr.merge([Line(i * step, i * step + step - 0.5, "Me", "en", str(i)) for i in range(5)])
        self.assertEqual([(l.start, l.text) for l in out],
                         [(0, "0 1"), (2 * step, "2 3"), (4 * step, "4")])

    def test_language_switch_starts_a_new_line(self):
        out = tr.merge([Line(0, 2, "Me", "en", "Hello."), Line(2.2, 4, "Me", "pt", "Olá.")])
        self.assertEqual([l.lang for l in out], ["en", "pt"])

    def test_interleaves_tracks_by_start_time(self):
        out = tr.merge([
            Line(0, 2, "Me", "en", "one"), Line(6, 7, "Me", "en", "three"),
            Line(3, 5, "Others", "en", "two"),
        ])
        self.assertEqual([(l.speaker, l.text) for l in out],
                         [("Me", "one"), ("Others", "two"), ("Me", "three")])

    def test_an_interjection_does_not_cut_the_other_speakers_turn(self):
        out = tr.merge([
            Line(0, 3, "Me", "pt", "Então, sobre o deploy"), Line(3.2, 3.6, "Others", "pt", "Ok."),
            Line(3.8, 6, "Me", "pt", "de amanhã, está tudo pronto."),
        ])
        self.assertEqual([(l.speaker, l.text) for l in out],
                         [("Me", "Então, sobre o deploy de amanhã, está tudo pronto."), ("Others", "Ok.")])

    def test_does_not_modify_its_input(self):
        first = Line(0, 2, "Me", "en", "Hello.")
        tr.merge([first, Line(2.5, 4, "Me", "en", "Again.")])
        self.assertEqual((first.end, first.text), (2, "Hello."))


class ChooseLanguagesTest(unittest.TestCase):
    # Clear speech of a few seconds or more scores above 0.99 for its language.
    PT, EN = {"en": 0.005, "pt": 0.995}, {"en": 0.995, "pt": 0.005}

    def test_takes_the_most_probable_language(self):
        self.assertEqual(tr.choose_languages([(10, self.PT)]), ["pt"])
        self.assertEqual(tr.choose_languages([(10, self.EN)]), ["en"])

    def test_a_short_confident_english_reply_does_not_flip_portuguese_speech(self):
        out = tr.choose_languages([(10, self.PT), (1, {"en": 0.97, "pt": 0.03}), (10, self.PT)])
        self.assertEqual(out, ["pt", "pt", "pt"])

    def test_a_long_stretch_in_the_other_language_switches(self):
        out = tr.choose_languages([(10, self.PT), (12, self.EN), (10, self.PT)])
        self.assertEqual(out, ["pt", "en", "pt"])

    def test_a_lasting_switch_is_followed(self):
        out = tr.choose_languages([(10, self.EN), (5, self.PT), (5, self.PT), (5, self.PT)])
        self.assertEqual(out, ["en", "pt", "pt", "pt"])

    def test_short_chunks_at_the_start_follow_what_comes_next(self):
        out = tr.choose_languages([(1, {"en": 0.9, "pt": 0.1}), (10, self.PT)])
        self.assertEqual(out, ["pt", "pt"])

    def test_stray_english_at_the_edges_of_a_portuguese_track_is_not_followed(self):
        stray = (2.5, {"en": 0.99, "pt": 0.01})
        out = tr.choose_languages([stray, stray, (10, self.PT), (10, self.PT), stray, stray])
        self.assertEqual(out, ["pt"] * 6)

    def test_a_speaker_with_only_short_replies_follows_the_given_main_language(self):
        short_en = (1.5, {"en": 0.97, "pt": 0.03})
        self.assertEqual(tr.choose_languages([short_en] * 6), ["en"] * 6)
        self.assertEqual(tr.choose_languages([short_en] * 6, main="pt"), ["pt"] * 6)

    def test_sustained_speech_overrides_the_given_main_language(self):
        self.assertEqual(tr.choose_languages([(10, self.EN)] * 3, main="pt"), ["en"] * 3)

    def test_no_chunks(self):
        self.assertEqual(tr.choose_languages([]), [])


class SplitBySpeakerTest(unittest.TestCase):
    def test_a_chunk_is_cut_where_the_speaker_changes(self):
        out = tr.split_by_speaker([(0, 10)], [(0, 4, "A"), (4.2, 10, "B")])
        self.assertEqual(out, [(0, 4.2, "A"), (4.2, 10, "B")])

    def test_one_speaker_keeps_the_chunk_whole(self):
        self.assertEqual(tr.split_by_speaker([(1, 5)], [(0, 3, "A"), (3.5, 9, "A")]), [(1, 5, "A")])

    def test_a_too_short_piece_joins_its_longer_neighbour(self):
        out = tr.split_by_speaker([(0, 10)], [(0, 2, "A"), (2, 2.3, "B"), (2.3, 10, "C")])
        self.assertEqual(out, [(0, 2, "A"), (2, 10, "C")])

    def test_a_chunk_outside_every_turn_takes_the_nearest_speaker(self):
        out = tr.split_by_speaker([(20, 22)], [(0, 5, "A"), (23, 30, "B")])
        self.assertEqual(out, [(20, 22, "B")])

    def test_without_turns_nothing_is_assigned(self):
        self.assertEqual(tr.split_by_speaker([(0, 2)], []), [])


class NameSpeakersTest(unittest.TestCase):
    def test_labels_become_numbered_in_order_of_first_appearance(self):
        out = tr.name_speakers([(0, 1, "SPEAKER_01"), (1, 2, "SPEAKER_00"), (2, 3, "SPEAKER_01")], "Others")
        self.assertEqual([lab for _, _, lab in out], ["Speaker 1", "Speaker 2", "Speaker 1"])

    def test_a_single_speaker_keeps_the_track_label(self):
        out = tr.name_speakers([(0, 1, "SPEAKER_00"), (1, 2, "SPEAKER_00")], "Others")
        self.assertEqual([lab for _, _, lab in out], ["Others", "Others"])

    def test_a_single_speaker_on_a_mixed_recording_is_speaker_1(self):
        out = tr.name_speakers([(0, 1, "SPEAKER_00"), (1, 2, "SPEAKER_00")], tr.MIXED)
        self.assertEqual([lab for _, _, lab in out], ["Speaker 1", "Speaker 1"])


class SeparationFailureTest(unittest.TestCase):
    def test_a_failed_separation_keeps_the_tracks_own_label(self):
        audio = np.full(tr.SR * 4, 0.1, dtype=np.float32)
        with mock.patch.object(tr, "speech_chunks", return_value=[(0.0, 2.0)]), \
                mock.patch.object(tr, "diarize", side_effect=RuntimeError("no model")), \
                mock.patch.object(tr, "LANGS", ["en"]), mock.patch.object(tr, "log"), \
                mock.patch.object(tr, "transcribe_chunk",
                                  return_value={"segments": [{"text": " Welcome.", "start": 0, "end": 2}]}):
            lines, warnings, voices = tr.transcribe_track(audio, tr.MIXED, separate_speakers=True)
        self.assertEqual([l.speaker for l in lines], ["Speaker 1"])
        self.assertEqual(warnings, ["Speakers in the recording were not separated (RuntimeError)."])
        self.assertEqual(voices, {})


class RecognizeTest(unittest.TestCase):
    A, B, C = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])

    def test_a_close_voice_gets_the_name(self):
        out = tr.recognize({"Speaker 1": np.array([0.9, 0.1, 0])}, {"Ana": [self.A], "Rui": [self.B]})
        self.assertEqual(out, {"Speaker 1": "Ana"})

    def test_an_unknown_voice_stays_unnamed(self):
        self.assertEqual(tr.recognize({"Speaker 1": self.C}, {"Ana": [self.A]}), {})

    def test_the_best_of_a_persons_samples_counts(self):
        self.assertEqual(tr.recognize({"Speaker 1": self.B}, {"Ana": [self.A, self.B]}), {"Speaker 1": "Ana"})

    def test_a_name_goes_to_one_speaker_only_the_closest(self):
        voices = {"Speaker 1": np.array([0.8, 0.6, 0]), "Speaker 2": np.array([0.95, 0.3, 0])}
        self.assertEqual(tr.recognize(voices, {"Ana": [self.A]}), {"Speaker 2": "Ana"})


class NameSpeakerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.calls = Path(tmp.name)
        for name, value in (("CALLS_DIR", self.calls), ("SPEAKERS_DIR", self.calls / ".speakers"),
                            ("VOICES_FILE", self.calls / "voices.json")):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        (self.calls / "call.md").write_text("**[00:01] Speaker 1** (en): Hi.  \n**[00:02] Speaker 2** (en): Hello.  \n")
        tr.save_call_voices("call", {"Speaker 1": np.array([1.0, 0]), "Speaker 2": np.array([0, 1.0])})

    def name(self, *args):
        with mock.patch("builtins.print"):
            return tr.name_speaker(*args)

    def test_renames_the_speaker_and_remembers_the_voice(self):
        self.assertEqual(self.name("call", "Speaker 2", "Ana"), 0)
        self.assertIn("] Ana** (en): Hello.", (self.calls / "call.md").read_text())
        self.assertEqual({k: [list(v) for v in s] for k, s in tr.load_library().items()}, {"Ana": [[0, 1.0]]})

    def test_naming_again_does_not_duplicate_the_sample(self):
        self.name("call.md", "Speaker 2", "Ana")
        self.name("call", "Ana", "Ana")
        self.assertEqual(len(tr.load_library()["Ana"]), 1)

    def test_an_unknown_label_changes_nothing(self):
        self.assertEqual(self.name("call", "Speaker 9", "Ana"), 1)
        self.assertEqual(tr.load_library(), {})


class FrontMatterTest(unittest.TestCase):
    def test_present(self):
        self.assertEqual(tr.split_front_matter("---\nsummary: local\n---\n# t\n"), ({"summary": "local"}, "# t\n"))

    def test_absent(self):
        self.assertEqual(tr.split_front_matter("# t\n"), ({}, "# t\n"))

    def test_no_closing_fence_is_treated_as_absent(self):
        text = "---\nsummary: local\n# t\n"
        self.assertEqual(tr.split_front_matter(text), ({}, text))


class TranscriptLayoutTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.calls = Path(tmp.name)
        for name, value in (("CALLS_DIR", self.calls), ("RAW_DIR", self.calls / ".raw"),
                            ("SPEAKERS_DIR", self.calls / ".speakers"), ("KEEP_AUDIO", False)):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.session = self.calls / ".raw" / "2026-10-12_1540_weekly-sync"
        self.session.mkdir(parents=True)
        (self.session / "title").write_text("Weekly sync\n")
        (self.session / "summary").write_text("local\n")
        (self.session / "others.wav").write_bytes(b"\0" * 2048)

    def test_starts_with_front_matter_then_the_title_and_the_naming_hint(self):
        line = Line(1, 2, "Speaker 1", "en", "Hi.")
        with mock.patch.object(tr, "load_audio", return_value=np.ones(tr.SR, dtype=np.float32)), \
                mock.patch.object(tr, "transcribe_track", return_value=([line], [], {})), \
                mock.patch.object(tr, "summarize") as summarize, mock.patch.object(tr, "log"):
            out = tr.process_session(self.session)
        lines = out.read_text().splitlines()
        self.assertEqual(lines[:4], ["---", "summary: local", "---", "# Weekly sync"])
        self.assertTrue(lines[7].startswith("> To name a speaker"))
        summarize.assert_called_once_with(out, "local")


class SummarizeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(tr, "RAW_DIR", Path(tmp.name) / ".raw")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.transcript = Path(tmp.name) / "call.md"
        self.transcript.write_text("# stand-up\n\n**[00:01] Me** (en): Hi.  \n")

    def summarize(self, mode, reply="## Summary\n- Hi.", **by):
        patcher, claude, local = providers(reply, reply, **by)
        with patcher:
            out = tr.summarize(self.transcript, mode)
        return out, claude, local

    def test_writes_a_separate_file_and_leaves_the_transcript_alone(self):
        out, claude, local = self.summarize("cloud")
        self.assertEqual(out.name, "call.summary.md")
        self.assertTrue(claude.call_args.args[0].endswith(self.transcript.read_text()))
        local.assert_not_called()
        text = out.read_text()
        self.assertTrue(text.startswith("# stand-up — summary\n\nWritten by claude-opus-5-5 through the claude CLI "
                                        "from [the transcript](call.md).\n\n## Summary"))
        self.assertNotIn("⚠️", text)
        self.assertEqual(self.transcript.read_text(), "# stand-up\n\n**[00:01] Me** (en): Hi.  \n")

    def test_private_uses_the_local_model_and_says_so(self):
        out, claude, local = self.summarize("local")
        claude.assert_not_called()
        local.assert_called_once()
        self.assertIn("⚠️ Local models", out.read_text())

    def test_the_attribution_line_names_the_provider(self):
        cases = {  # (mode, what the provider says wrote it) -> the line
            ("cloud", "claude-opus-5-5 through the claude CLI"):
                "Written by claude-opus-5-5 through the claude CLI from [the transcript](call.md).",
            ("cloud", "claude-opus-4-8 through the Anthropic API"):
                "Written by claude-opus-4-8 through the Anthropic API from [the transcript](call.md).",
            ("cloud", "m1 at llm.example.com"): "Written by m1 at llm.example.com from [the transcript](call.md).",
            ("local", "the local model Qwen3 with MLX on this Mac"):
                "Written by the local model Qwen3 with MLX on this Mac from [the transcript](call.md).",
        }
        for (mode, by), line in cases.items():
            with self.subTest(by=by):
                out, _, _ = self.summarize(mode, cloud_by=by, local_by=by)
                self.assertEqual(out.read_text().splitlines()[2], line)

    def test_a_local_server_summary_carries_the_warning_too(self):
        out, claude, local = self.summarize("local", local_by="m1 at 127.0.0.1")
        claude.assert_not_called()
        lines = out.read_text().splitlines()
        self.assertEqual(lines[2], "Written by m1 at 127.0.0.1 from [the transcript](call.md).")
        self.assertEqual(lines[4], "> ⚠️ Local models can miss or invent actions: check against the transcript.")

    def test_the_slot_and_config_reach_the_provider(self):
        with mock.patch.object(tr.clara_providers, "ask", return_value=tr.clara_providers.Reply("x", "y")) as ask:
            tr.summarize(self.transcript, "local")
        self.assertEqual(ask.call_args.args[:2], ("local", tr.CONFIG))
        self.assertEqual(ask.call_args.args[2], tr.SUMMARY_PROMPT + self.transcript.read_text())

    def test_a_failed_provider_writes_nothing(self):
        for error in (tr.clara_providers.ProviderError("no key for the Anthropic API: set CLARA_ANTHROPIC_API_KEY"),
                      tr.clara_providers.ProviderError("couldn't reach the server at http://localhost:11434/v1")):
            with self.subTest(error=str(error)):
                patcher, _, _ = providers(cloud={"side_effect": error}, local={"side_effect": error})
                with patcher, self.assertRaises(tr.clara_providers.ProviderError):
                    tr.summarize(self.transcript, "cloud")
                self.assertFalse(tr.summary_path(self.transcript).exists())

    def test_a_rerun_with_overwrite_replaces_the_summary(self):
        self.summarize("cloud", "first")
        out, _, _ = self.summarize("cloud", "second")
        self.assertIn("second", out.read_text())
        self.assertNotIn("first", out.read_text())

    def test_front_matter_is_not_sent_or_used_as_the_title(self):
        self.transcript.write_text("---\nsummary: cloud\n---\n# stand-up\n\n**[00:01] Me** (en): Hi.  \n")
        out, claude, _ = self.summarize("cloud")
        self.assertTrue(out.read_text().startswith("# stand-up — summary"))
        self.assertNotIn("summary:", claude.call_args.args[0])

    def hold_lock(self, then=""):
        """A process that holds the summary lock for a second, runs `then`, and lets go."""
        tr.RAW_DIR.mkdir(parents=True, exist_ok=True)
        code = ("import fcntl, sys, time; f = open(sys.argv[1], 'w'); fcntl.flock(f, fcntl.LOCK_EX); "
                f"print('held', flush=True); time.sleep(1); {then}")
        p = subprocess.Popen([sys.executable, "-c", code, str(tr.RAW_DIR / ".summary.lock"), str(self.transcript)],
                             stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.assertEqual(p.stdout.readline().strip(), "held")

    def test_a_second_summary_waits_for_the_first(self):
        self.hold_lock()
        t0 = time.time()
        with mock.patch.object(tr, "log") as log:
            self.summarize("local")
        self.assertGreater(time.time() - t0, 0.5)
        log.assert_called_with("Waiting for another summary to finish")

    def test_a_summary_written_while_waiting_is_left_alone(self):
        self.hold_lock("open(sys.argv[2][:-3] + '.summary.md', 'w').write('first')")
        with mock.patch.object(tr, "log"):
            out = tr.summarize(self.transcript, "local", overwrite=False)
        self.assertIsNone(out)
        self.assertEqual(tr.summary_path(self.transcript).read_text(), "first")


class ProcessingLockTest(unittest.TestCase):
    """The run's lock holds its pid, and a run that finds it taken leaves that pid alone."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(tr, "RAW_DIR", Path(tmp.name) / ".raw")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_holder_writes_its_pid(self):
        lock = tr.take_processing_lock()
        self.addCleanup(lock.close)
        self.assertEqual((tr.RAW_DIR / ".lock").read_text(), f"{os.getpid()}\n")

    def test_a_second_run_backs_off_without_wiping_the_pid(self):
        lock = tr.take_processing_lock()
        self.addCleanup(lock.close)
        self.assertIsNone(tr.take_processing_lock())
        self.assertEqual((tr.RAW_DIR / ".lock").read_text(), f"{os.getpid()}\n")

    def test_a_stale_pid_is_replaced(self):
        tr.RAW_DIR.mkdir(parents=True)
        (tr.RAW_DIR / ".lock").write_text("99999999\nleftover\n")
        lock = tr.take_processing_lock()
        self.addCleanup(lock.close)
        self.assertEqual((tr.RAW_DIR / ".lock").read_text(), f"{os.getpid()}\n")


class SummarizeCallTest(unittest.TestCase):
    """The checks of `clara summarize`, in order: right file, existing summary, consent."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.calls = Path(tmp.name).resolve()
        for name, value in (("CALLS_DIR", self.calls), ("RAW_DIR", self.calls / ".raw")):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.write("call", "local")

    def write(self, call, mode=None):
        front = f"---\nsummary: {mode}\n---\n" if mode else ""
        (self.calls / f"{call}.md").write_text(f"{front}# stand-up\n\n**[00:01] Me** (en): Hi.  \n")

    def run_call(self, *args, tty=False, answer="", cloud="cloud", local="local", **kwargs):
        patcher, claude, local = providers(cloud, local)
        with patcher, \
                mock.patch.object(tr.sys.stdin, "isatty", return_value=tty), \
                mock.patch("builtins.input", return_value=answer) as asked, \
                mock.patch.object(tr.subprocess, "Popen") as popen, \
                mock.patch("builtins.print") as printed:
            rc = tr.summarize_call(*args, **kwargs)
        self.claude, self.local, self.popen, self.asked = claude, local, popen, asked
        self.output = "\n".join(" ".join(map(str, c.args)) for c in printed.call_args_list)
        return rc

    def test_recorded_mode_from_front_matter(self):
        self.assertEqual(tr.recorded_mode(self.calls / "call.md"), "local")

    def test_recorded_mode_from_the_raw_session(self):
        self.write("old")
        (self.calls / ".raw" / "old").mkdir(parents=True)
        (self.calls / ".raw" / "old" / "summary").write_text("off\n")
        self.assertEqual(tr.recorded_mode(self.calls / "old.md"), "off")

    def test_recorded_mode_unknown(self):
        self.write("old")
        self.assertIsNone(tr.recorded_mode(self.calls / "old.md"))

    def test_a_suffixed_call_without_front_matter_is_unknown(self):
        self.write("old-2")
        (self.calls / ".raw" / "old").mkdir(parents=True)
        (self.calls / ".raw" / "old" / "summary").write_text("cloud\n")
        self.assertIsNone(tr.recorded_mode(self.calls / "old-2.md"))

    def test_a_summary_file_is_rejected(self):
        (self.calls / "call.summary.md").write_text("x")
        self.assertEqual(self.run_call("call.summary.md", "local"), 1)
        self.assertIn("pick the transcript", self.output)
        self.assertFalse((self.calls / "call.summary.summary.md").exists())

    def test_a_file_outside_calls_dir_is_rejected(self):
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "call.md").write_text("# x\n")
            self.assertEqual(self.run_call(f"{other}/call.md", "local"), 1)
        self.assertIn("Only transcripts in", self.output)
        self.local.assert_not_called()

    def test_a_bare_name_and_a_path_in_calls_dir_resolve(self):
        self.assertEqual(self.run_call("call", "local"), 0)
        self.assertEqual(self.run_call(str(self.calls / "call.md"), "local", overwrite=True), 0)

    def test_an_existing_summary_is_kept_without_overwrite(self):
        (self.calls / "call.summary.md").write_text("old")
        for tty in (False, True):
            self.assertEqual(self.run_call("call", "local", tty=tty, answer="y"), 4)
            self.local.assert_not_called()
        self.assertEqual((self.calls / "call.summary.md").read_text(), "old")

    def test_an_existing_summary_is_replaced_with_overwrite(self):
        (self.calls / "call.summary.md").write_text("old")
        self.assertEqual(self.run_call("call", "local", overwrite=True), 0)
        self.assertIn("local", (self.calls / "call.summary.md").read_text())

    def test_a_private_call_with_a_summary_sent_to_the_cloud_exits_4_not_3(self):
        (self.calls / "call.summary.md").write_text("old")
        self.assertEqual(self.run_call("call", "cloud"), 4)

    def test_consent_for_each_recorded_mode(self):
        cases = {  # (allow_cloud, tty, answer) -> exit status for a non-cloud call
            (True, False, ""): 0, (False, True, "y"): 0, (False, True, ""): 3, (False, False, ""): 3,
        }
        for recorded in ("local", "off", None):
            for (allow, tty, answer), expected in cases.items():
                with self.subTest(recorded=recorded, allow=allow, tty=tty, answer=answer):
                    self.write("call", recorded)
                    (self.calls / "call.summary.md").unlink(missing_ok=True)
                    rc = self.run_call("call", "cloud", allow_cloud=allow, tty=tty, answer=answer)
                    self.assertEqual(rc, expected)
                    self.assertEqual(self.claude.called, expected == 0)
                    if expected == 3 and not tty:
                        self.assertIn(tr.CONSENT_REASONS[recorded], self.output)

    def test_a_cloud_call_and_a_private_summary_are_never_checked(self):
        self.assertEqual(self.run_call("call", "local"), 0)
        self.write("cloudy", "cloud")
        self.assertEqual(self.run_call("cloudy", "cloud"), 0)
        self.claude.assert_called_once()

    def test_background_starts_a_detached_run_after_the_checks(self):
        self.assertEqual(self.run_call("call", "local", overwrite=True, background=True), 0)
        self.local.assert_not_called()
        args, kwargs = self.popen.call_args
        self.assertEqual(args[0][2:], ["--summarize", "call", "local", "--allow-cloud", "--detached", "--overwrite"])
        self.assertTrue(kwargs["start_new_session"])

    def test_background_does_not_start_when_refused(self):
        self.assertEqual(self.run_call("call", "cloud", background=True), 3)
        (self.calls / "call.summary.md").write_text("old")
        self.assertEqual(self.run_call("call", "local", background=True), 4)
        self.popen.assert_not_called()

    def test_the_detached_run_notifies(self):
        with mock.patch.object(tr, "notify") as notify, mock.patch.object(tr, "log") as log:
            self.run_call("call", "local", allow_cloud=True, detached=True)
            notify.assert_called_with("Summary written: stand-up")
            failed = tr.clara_providers.ProviderError("couldn't reach the server at http://localhost:11434/v1")
            rc = self.run_call("call", "local", overwrite=True, detached=True, local={"side_effect": failed})
            self.assertEqual(rc, 1)
            notify.assert_called_with("Summary failed: stand-up (see process.log)")
            log.assert_any_call("  summary failed: couldn't reach the server at http://localhost:11434/v1")
        self.assertIn("local", (self.calls / "call.summary.md").read_text())  # the first one, kept

    def test_no_mode_chosen_anywhere(self):
        for tty in (False, True):
            self.assertEqual(self.run_call("call", "off", tty=tty), 1)
            self.assertEqual(self.output, "Choose a summary: add --private (on this Mac) or --cloud.")
            self.claude.assert_not_called()
            self.local.assert_not_called()
        self.assertFalse((self.calls / "call.summary.md").exists())

    def test_a_call_recorded_with_no_summary_can_be_sent_to_the_cloud(self):
        self.write("standup", "off")
        self.assertEqual(self.run_call("standup", "cloud", allow_cloud=True), 0)
        self.claude.assert_called_once()

    def test_a_provider_failure_in_the_foreground(self):
        for error in ("no key for the Anthropic API: set CLARA_ANTHROPIC_API_KEY, or run clara setup to store it "
                      "in the Keychain", "couldn't reach the server at http://localhost:11434/v1 (Connection refused)"):
            with self.subTest(error=error):
                failed = tr.clara_providers.ProviderError(error)
                rc = self.run_call("call", "cloud", allow_cloud=True, cloud={"side_effect": failed})
                self.assertEqual(rc, 1)
                self.assertIn(f"Summary failed: {error}. No summary was written.", self.output)
                self.assertFalse((self.calls / "call.summary.md").exists())
                self.assertTrue((self.calls / "call.md").exists())

    def test_private_call_in_a_terminal_names_the_destination(self):
        with cloud_slot('SUMMARY_CLOUD_PROVIDER = "anthropic"\n'):
            self.assertNotEqual(self.run_call("call", "cloud", tty=True, answer=""), 0)
        self.assertEqual(self.asked.call_args.args[0],
                         "This call was recorded as private. Send it to Claude (the Anthropic API) anyway? [y/N] ")
        self.assertEqual(self.output, "Nothing was sent.")
        self.claude.assert_not_called()

    def test_private_call_without_a_terminal_names_the_host(self):
        with cloud_slot('SUMMARY_CLOUD_PROVIDER = "openai-compatible"\n'
                        'SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"\n'):
            self.assertEqual(self.run_call("call", "cloud"), 3)
        self.assertEqual(self.output, "This call was recorded as private. Send it to llm.example.com anyway?\n"
                                      "Nothing was sent. To send it, add --allow-cloud.")
        self.claude.assert_not_called()

    def test_a_cloud_slot_on_this_mac_is_never_checked(self):
        for recorded in ("local", "off", None):
            with self.subTest(recorded=recorded), cloud_slot(
                    'SUMMARY_CLOUD_PROVIDER = "openai-compatible"\nSUMMARY_CLOUD_BASE_URL = "http://localhost:8080/v1"\n'):
                self.write("call", recorded)
                (self.calls / "call.summary.md").unlink(missing_ok=True)
                self.assertEqual(self.run_call("call", "cloud", tty=False), 0)
                self.claude.assert_called_once()
                self.asked.assert_not_called()

    def test_the_default_cloud_slot_names_the_claude_cli(self):
        self.assertEqual(self.run_call("call", "cloud"), 3)
        self.assertIn("Send it to Anthropic (Claude, through the claude CLI) anyway?", self.output)


class HallucinationTest(unittest.TestCase):
    def test_subtitle_credits_are_always_dropped(self):
        self.assertTrue(tr.is_hallucination(seg(" Legendas pela comunidade Amara.org")))
        self.assertTrue(tr.is_hallucination(seg(" Thanks for watching!")))

    def test_filler_is_dropped_only_when_probably_not_speech(self):
        self.assertTrue(tr.is_hallucination(seg(" Thank you.", no_speech_prob=0.8)))
        self.assertFalse(tr.is_hallucination(seg(" Thank you.", no_speech_prob=0.1)))
        self.assertTrue(tr.is_hallucination(seg(" Obrigado.", no_speech_prob=0.8)))

    def test_real_sentences_survive_a_high_no_speech_prob(self):
        self.assertFalse(tr.is_hallucination(seg(" Thank you for the update on the release.", no_speech_prob=0.9)))

    def test_low_confidence_text_is_dropped(self):
        self.assertTrue(tr.is_hallucination(dict(seg(" Americans need it?"), avg_logprob=-4.3)))
        self.assertFalse(tr.is_hallucination(dict(seg(" Sim, sim, tá bem."), avg_logprob=-0.6)))

    def test_sounds_that_are_not_words_are_dropped(self):
        for text in (" Mm-hmm.", " Hmm.", " Uh-huh.", " Mm-hmm. Mm-hmm."):
            self.assertTrue(tr.is_hallucination(seg(text)), text)
        self.assertFalse(tr.is_hallucination(seg(" Ok.")))

    def test_repetition_loops_are_dropped(self):
        self.assertTrue(tr.is_hallucination(seg(" no no no no no no no no", compression_ratio=3.1)))
        self.assertFalse(tr.is_hallucination(seg(" A normal sentence.", compression_ratio=1.4)))


class BleedTest(unittest.TestCase):
    def test_a_much_quieter_mic_than_the_call_is_bleed(self):
        call = np.full(1600, 0.07, dtype=np.float32)
        self.assertTrue(tr.is_bleed(np.full(1600, 0.004, dtype=np.float32), call))
        self.assertFalse(tr.is_bleed(np.full(1600, 0.02, dtype=np.float32), call))

    def test_speaking_while_the_call_is_silent_is_not_bleed(self):
        self.assertFalse(tr.is_bleed(np.full(1600, 0.01, dtype=np.float32), np.zeros(1600, dtype=np.float32)))


class PendingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name)
        patcher = mock.patch.object(tr, "RAW_DIR", self.raw)
        patcher.start()
        self.addCleanup(patcher.stop)

    def session(self, name, done=True, attempts=None):
        path = self.raw / name
        path.mkdir()
        if done:
            (path / "done").touch()
        if attempts is not None:
            (path / "attempts").write_text(f"{attempts}\n")
        return path

    def test_only_finished_recordings_are_pending(self):
        ready = self.session("a")
        self.session("b", done=False)
        self.assertEqual(tr.pending(), [ready])

    def test_sessions_at_the_attempt_limit_are_skipped(self):
        retryable = self.session("a", attempts=tr.MAX_ATTEMPTS - 1)
        given_up = self.session("b", attempts=tr.MAX_ATTEMPTS)
        self.assertEqual(tr.pending(), [retryable])
        self.assertEqual(tr.pending(retry_failed=True), [retryable, given_up])

    def test_unreadable_attempts_file_counts_as_zero(self):
        path = self.session("a")
        (path / "attempts").write_text("not a number")
        self.assertEqual(tr.attempts(path), 0)



class SessionTracksTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.session = Path(tmp.name)

    def test_a_recorded_call_has_the_mic_and_call_tracks(self):
        self.assertEqual([lab for _, lab in tr.session_tracks(self.session)], ["Me", "Others"])

    def test_an_imported_recording_is_the_only_track(self):
        (self.session / "mixed.m4a").write_bytes(b"x")
        self.assertEqual(tr.session_tracks(self.session), [(self.session / "mixed.m4a", "Speaker 1")])

    def test_an_imported_recording_gets_no_track_warnings(self):
        self.assertIsNone(tr.track_warning(tr.MIXED, missing=False, silent=False))
        self.assertEqual(tr.track_warning(tr.MIXED, missing=False, silent=True), "The recording was silent.")

    def test_a_recorded_call_still_warns_about_its_tracks(self):
        self.assertEqual(tr.track_warning("Me", missing=True, silent=False), "No me track was recorded.")
        self.assertIn("Multi-Output Device", tr.track_warning("Others", missing=False, silent=True))


class ImportStartTimeTest(unittest.TestCase):
    def test_the_stamp_in_a_voice_recorder_name_wins(self):
        started = tr.import_start_time(Path("Voice 261110_100416.m4a"), 2700, "2020-01-01T00:00:00Z", 0)
        self.assertEqual(datetime.fromtimestamp(started), datetime(2026, 11, 10, 10, 4, 16))

    def test_a_long_year_stamp(self):
        started = tr.import_start_time(Path("rec_20261110_100416.m4a"), 0, None, 0)
        self.assertEqual(datetime.fromtimestamp(started), datetime(2026, 11, 10, 10, 4, 16))

    def test_without_a_stamp_the_creation_time_marks_the_end(self):
        started = tr.import_start_time(Path("talk.m4a"), 45 * 60, "2026-11-10T10:49:00.000000Z", 0)
        self.assertEqual(datetime.fromtimestamp(started, timezone.utc),
                         datetime(2026, 11, 10, 10, 4, tzinfo=timezone.utc))

    def test_without_metadata_the_modified_time_marks_the_end(self):
        self.assertEqual(tr.import_start_time(Path("talk.m4a"), 600, None, 1_800_000_600.5), 1_800_000_000)

    def test_an_impossible_stamp_falls_back(self):
        self.assertEqual(tr.import_start_time(Path("Voice 261340_999999.m4a"), 0, None, 1000), 1000)


class SessionNameTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name)
        patcher = mock.patch.object(tr, "RAW_DIR", self.raw)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.started = int(datetime(2026, 11, 10, 10, 4, 16).timestamp())

    def test_voice_recorder_file(self):
        self.assertEqual(tr.session_name(self.started, "Voice 261110_100416"),
                         "2026-11-10_1004_voice-261110-100416")

    def test_accented_title_matches_clara_start(self):
        self.assertEqual(tr.session_name(self.started, "Reunião Ação"), "2026-11-10_1004_reuni-o-a-o")

    def test_empty_title(self):
        self.assertEqual(tr.session_name(self.started, "✨"), "2026-11-10_1004_call")

    def test_a_taken_name_gets_a_suffix(self):
        (self.raw / "2026-11-10_1004_talk").mkdir()
        (self.raw / "2026-11-10_1004_talk-2").mkdir()
        self.assertEqual(tr.session_name(self.started, "talk"), "2026-11-10_1004_talk-3")


class ImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name) / "raw"
        self.src = Path(tmp.name) / "Voice Recorder"
        self.src.mkdir()
        patcher = mock.patch.object(tr, "RAW_DIR", self.raw)
        patcher.start()
        self.addCleanup(patcher.stop)
        # ffprobe stand-in: anything whose content starts with "audio" is a 60 s recording.
        probe = mock.patch.object(tr, "probe", side_effect=lambda p: {"duration": 60.0, "creation_time": None}
                                  if p.read_bytes().startswith(b"audio") else None)
        probe.start()
        self.addCleanup(probe.stop)

    def recording(self, name, content=b"audio 1"):
        path = self.src / name
        path.write_bytes(content)
        return path

    def test_a_folder_imports_only_its_audio(self):
        self.recording("Voice 261110_100416.m4a")
        self.recording(".DS_Store", b"audio-looking junk")
        self.recording("notes.txt", b"audio notes")
        out = tr.import_files([self.src], "off")
        self.assertEqual([(p.name, o, d) for p, o, d in out],
                         [("Voice 261110_100416.m4a", "imported", "2026-11-10_1004_voice-261110-100416")])
        session = self.raw / "2026-11-10_1004_voice-261110-100416"
        self.assertEqual(sorted(f.name for f in session.iterdir()),
                         ["done", "mixed.m4a", "started", "summary", "title"])
        self.assertEqual((session / "title").read_text(), "Voice 261110_100416\n")
        self.assertEqual((session / "summary").read_text(), "off\n")

    def test_the_same_content_is_imported_once_wherever_it_lives(self):
        self.recording("Voice 261110_100416.m4a")
        tr.import_files([self.src], "cloud")
        moved = self.recording("renamed.m4a")
        new = self.recording("Voice 261110_113000.m4a", b"audio 2")
        out = tr.import_files([self.src], "cloud")
        self.assertEqual({p.name: (o, d) for p, o, d in out}, {
            "Voice 261110_100416.m4a": ("already", "2026-11-10_1004_voice-261110-100416"),
            moved.name: ("already", "2026-11-10_1004_voice-261110-100416"),
            new.name: ("imported", "2026-11-10_1130_voice-261110-113000"),
        })
        self.assertEqual(len((self.raw / "imported.tsv").read_text().splitlines()), 2)

    def test_a_file_without_audio_is_reported(self):
        notes = self.recording("notes.txt", b"just text")
        self.assertEqual(tr.import_files([notes], "cloud"), [(notes, "not-audio", "")])
        self.assertFalse(self.raw.exists() and any(self.raw.iterdir()))

    def test_the_original_is_left_untouched(self):
        src = self.recording("talk.m4a", b"audio talk")
        os.utime(src, (1_700_000_000, 1_700_000_000))
        tr.import_files([src], "cloud")
        self.assertEqual(src.read_bytes(), b"audio talk")
        self.assertEqual(src.stat().st_mtime, 1_700_000_000)

    def test_the_session_is_pending_only_after_the_copy(self):
        src = self.recording("talk.m4a")
        seen = {}

        def copy(a, b):
            seen["done during copy"] = (Path(b).parent / "done").exists()
            raise OSError("disk full")
        with mock.patch.object(tr.shutil, "copyfile", side_effect=copy):
            out = tr.import_files([src], "cloud")
        self.assertEqual(out[0][1], "failed")
        self.assertFalse(seen["done during copy"])
        self.assertEqual(tr.pending(), [])
        self.assertEqual(tr.read_ledger(), {})


class RecordingGateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name)
        for name, value in (("RAW_DIR", self.raw), ("log", mock.Mock()), ("notify", mock.Mock())):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name in ("a", "b"):
            (self.raw / name).mkdir()
            (self.raw / name / "done").touch()

    def recording(self, pid):
        live = self.raw / "live-call"
        live.mkdir()
        (live / "record.pid").write_text(f"{pid}\n")
        (self.raw / ".current").write_text(f"{live}\n")

    def dead_pid(self):
        p = subprocess.Popen(["true"])
        p.wait()
        return p.pid

    def test_no_current_session_is_not_recording(self):
        self.assertFalse(tr.recording_in_progress())

    def test_a_live_recorder_stops_the_run_before_the_next_session(self):
        seen = []

        def process(session):
            seen.append(session.name)
            self.recording(os.getpid())  # a call starts while "a" is being transcribed
            (session / "done").unlink()
            return session
        with mock.patch.object(tr, "process_session", side_effect=process):
            self.assertEqual(tr.process_all([]), 0)
        self.assertEqual(seen, ["a"])
        self.assertTrue((self.raw / "b" / "done").exists())

    def test_a_dead_recorder_does_not_stop_the_run(self):
        self.recording(self.dead_pid())
        self.assertFalse(tr.recording_in_progress())

        def process(session):
            (session / "done").unlink()
            return session
        with mock.patch.object(tr, "process_session", side_effect=process) as ps:
            tr.process_all([])
        self.assertEqual([c.args[0].name for c in ps.call_args_list], ["a", "b"])


class SummarizeJsonTest(SummarizeCallTest):
    """`clara summarize --json`: one JSON object on stdout per outcome, never a question."""

    def run_json(self, *args, ask_local=None, **kwargs):
        prints = []
        patcher, claude, local = providers(local=ask_local or "local")
        with patcher, \
                mock.patch.object(tr.sys.stdin, "isatty", return_value=kwargs.pop("tty", False)), \
                mock.patch("builtins.input", return_value="y") as asked, \
                mock.patch.object(tr.subprocess, "Popen") as popen, \
                mock.patch("builtins.print", side_effect=lambda *a, **k: prints.append((a, k))):
            rc = tr.summarize_call(*args, as_json=True, **kwargs)
        self.claude, self.local, self.popen, self.asked = claude, local, popen, asked
        stdout = [a for a, k in prints if k.get("file") is None]
        self.stderr = [" ".join(map(str, a)) for a, k in prints if k.get("file") is tr.sys.stderr]
        self.assertEqual(len(stdout), 1, prints)
        return rc, json.loads(stdout[0][0])

    def test_private_summary_written(self):
        rc, obj = self.run_json("call", "local")
        self.assertEqual(rc, 0)
        self.assertEqual(obj, {"schema": 1, "outcome": "written", "mode": "local", "call": "call",
                               "summary": str(self.calls / "call.summary.md")})
        self.assertEqual(self.stderr, ["Summarizing call.md (local)…"])

    def test_background_summary_started(self):
        rc, obj = self.run_json("call", "local", background=True)
        self.assertEqual((rc, obj["outcome"]), (0, "started"))
        self.local.assert_not_called()
        self.popen.assert_called_once()

    def test_summary_already_exists(self):
        (self.calls / "call.summary.md").write_text("old")
        rc, obj = self.run_json("call", "local")
        self.assertEqual((rc, obj), (4, {"schema": 1, "outcome": "exists", "mode": "local", "call": "call"}))
        self.local.assert_not_called()
        self.assertEqual((self.calls / "call.summary.md").read_text(), "old")

    def test_not_a_transcript(self):
        rc, obj = self.run_json("call.summary.md", "local")
        self.assertEqual((rc, obj["outcome"], obj["call"]), (1, "error", None))
        self.assertIn("pick the transcript", obj["message"])

    def test_the_model_fails_in_the_foreground(self):
        rc, obj = self.run_json("call", "local", ask_local={"side_effect": RuntimeError("model ran out of memory")})
        self.assertEqual(rc, 1)
        self.assertEqual(obj, {"schema": 1, "outcome": "error", "mode": "local", "call": "call",
                               "message": "summary failed: model ran out of memory"})
        self.assertFalse((self.calls / "call.summary.md").exists())

    def test_consent_refused_for_a_private_call_in_a_terminal(self):
        rc, obj = self.run_json("call", "cloud", tty=True)
        self.assertEqual(rc, 3)
        self.assertEqual(obj, {"schema": 1, "outcome": "consent_needed", "mode": "cloud", "call": "call",
                               "reason": "This call was recorded as private.", "recorded_mode": "local"})
        self.asked.assert_not_called()
        self.claude.assert_not_called()

    def test_consent_refused_for_an_unknown_recording(self):
        self.write("call")
        rc, obj = self.run_json("call", "cloud")
        self.assertEqual(rc, 3)
        self.assertEqual((obj["reason"], obj["recorded_mode"]),
                         ("Clara doesn't know how this call was recorded.", None))
        self.claude.assert_not_called()

    def test_consent_given(self):
        rc, obj = self.run_json("call", "cloud", allow_cloud=True)
        self.assertEqual((rc, obj["outcome"]), (0, "written"))
        self.claude.assert_called_once()

    def test_no_mode_chosen(self):
        rc, obj = self.run_json("call", "off")
        self.assertEqual((rc, obj), (1, {"schema": 1, "outcome": "error", "mode": "off", "call": None,
                                         "message": "Choose a summary: add --private (on this Mac) or --cloud."}))
        self.local.assert_not_called()

    def test_a_provider_failure_is_an_error_outcome(self):
        failed = {"side_effect": tr.clara_providers.ProviderError("couldn't reach the server at http://localhost:11434/v1")}
        rc, obj = self.run_json("call", "local", ask_local=failed)
        self.assertEqual((rc, obj["outcome"]), (1, "error"))
        self.assertEqual(obj["message"], "summary failed: couldn't reach the server at http://localhost:11434/v1")
        self.assertFalse((self.calls / "call.summary.md").exists())


class NotifyTest(unittest.TestCase):
    """Notification text is passed to osascript as an argument, never pasted into the script:
    a quote would break it, and a crafted title would run (fix-notification-quoting)."""

    MESSAGES = ['Summary written: 1:1 "Q4" review', "Summary failed: notes \\ (see process.log)",
                'Summary written: x" & (do shell script "touch /tmp/clara-notify-marker") & "',
                "No call audio captured yet — is the output set to 'Desk \"Main\" Output'?",
                "Recording started \\"]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name)
        self.record = self.bin / "calls.jsonl"
        fake = self.bin / "osascript"  # records its arguments instead of showing anything
        fake.write_text(f"#!{sys.executable}\nimport json, sys\n"
                        f"open({str(self.record)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n")
        fake.chmod(0o755)
        self.path = f"{self.bin}:{os.environ['PATH']}"

    def calls(self):
        return [json.loads(line) for line in self.record.read_text().splitlines()]

    def assertPassedAsArgument(self, args, msg):
        scripts = [args[i + 1] for i, a in enumerate(args[:-1]) if a == "-e"]
        self.assertIn(msg, args)
        for script in scripts:
            self.assertNotIn(msg, script)
        self.assertEqual(scripts, ["on run argv", 'display notification (item 1 of argv) with title "Clara"', "end run"])

    def test_transcriber_passes_the_message_as_an_argument(self):
        with mock.patch.dict(os.environ, {"PATH": self.path}):
            for msg in self.MESSAGES:
                tr.notify(msg)
        for args, msg in zip(self.calls(), self.MESSAGES, strict=True):
            with self.subTest(msg=msg):
                self.assertPassedAsArgument(args, msg)

    def test_cli_passes_the_message_as_an_argument(self):
        func = next(line for line in (ROOT / "clara").read_text().splitlines() if line.startswith("notify()"))
        for msg in self.MESSAGES:
            r = subprocess.run(["bash", "-c", f'{func}\nnotify "$1"', "_", msg], capture_output=True, text=True,
                               env={**os.environ, "PATH": self.path})
            self.assertEqual(r.returncode, 0, r.stderr)
        for args, msg in zip(self.calls(), self.MESSAGES, strict=True):
            with self.subTest(msg=msg):
                self.assertPassedAsArgument(args, msg)


if __name__ == "__main__":
    unittest.main()
