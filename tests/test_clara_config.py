"""Unit tests for clara_config.py: defaults, parsing, errors, the shell output and the template.

Run with the app's Python:  ~/.local/share/clara/venv/bin/python -m unittest discover tests
"""
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Never look at the real ~/.config/clara, even by accident.
_xdg = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _xdg.name

import clara_config as cc

HOME = str(Path.home())
DEFAULTS = {
    "CALLS_DIR": f"{HOME}/Calls", "MIC_DEVICE": "default", "CAPTURE_DEVICE": "BlackHole 2ch",
    "CALL_OUTPUT": "Calls Output", "SWITCH_OUTPUT": True, "SILENCE_CHECK_SECONDS": 30,
    "MODEL": "mlx-community/whisper-large-v3-mlx", "LANGS": "en,pt", "PROMPT": "",
    "KEEP_AUDIO": False, "DIARIZE": True, "DIARIZATION_MODEL": "pyannote/speaker-diarization-community-1",
    "SUMMARY": "cloud", "SUMMARY_MODEL": "claude-opus-5-5", "SUMMARY_CLAUDE_CONFIG_DIR": "",
    "LOCAL_SUMMARY_MODEL": "mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit",
}


class ConfigCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "clara"
        self.folder.mkdir()
        self.toml = self.folder / "config.toml"

    def load(self, text=None):
        if text is not None:
            self.toml.write_text(text)
        return cc.load(self.folder)

    def error(self, text):
        with self.assertRaises(cc.ConfigError) as ctx:
            self.load(text)
        return str(ctx.exception)


class ConfigFileTest(ConfigCase):
    def test_defaults_without_a_file(self):
        values = self.load()
        self.assertEqual(values, DEFAULTS | {"VOICES_FILE": str(self.folder / "voices.json")})

    def test_every_key_has_a_default_in_the_spec_table(self):
        self.assertEqual(set(cc.KEYS), set(DEFAULTS) | {"VOICES_FILE"})

    def test_keys_in_the_file_override_the_defaults(self):
        values = self.load('CALLS_DIR = "/tmp/calls"\nKEEP_AUDIO = true\nSILENCE_CHECK_SECONDS = 0\n'
                           'DIARIZATION_MODEL = "org/other"\nSUMMARY = "off"\n')
        self.assertEqual(values["CALLS_DIR"], "/tmp/calls")
        self.assertIs(values["KEEP_AUDIO"], True)
        self.assertEqual(values["SILENCE_CHECK_SECONDS"], 0)
        self.assertEqual(values["DIARIZATION_MODEL"], "org/other")
        self.assertEqual(values["SUMMARY"], "off")
        self.assertEqual(values["MODEL"], DEFAULTS["MODEL"])

    def test_empty_file_gives_the_defaults(self):
        self.assertEqual(self.load(""), self.load())

    def test_voices_file_follows_the_config_folder(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "/tmp/x"}):
            self.assertEqual(cc.config_dir(), Path("/tmp/x/clara"))
        self.assertEqual(self.load()["VOICES_FILE"], str(self.folder / "voices.json"))
        self.assertEqual(self.load('VOICES_FILE = "/tmp/v.json"\n')["VOICES_FILE"], "/tmp/v.json")

    def test_without_xdg_config_home_the_folder_is_in_home(self):
        env = {k: v for k, v in os.environ.items() if k != "XDG_CONFIG_HOME"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(cc.config_dir(), Path.home() / ".config" / "clara")

    def test_only_a_leading_tilde_is_expanded(self):
        values = self.load('CALLS_DIR = "~/Work calls"\nVOICES_FILE = "~"\nMODEL = "~/models/w"\n'
                           'SUMMARY_CLAUDE_CONFIG_DIR = "$HOME/.claude-work"\n'
                           'DIARIZATION_MODEL = "a/~/b"\nLOCAL_SUMMARY_MODEL = "~user/m"\n'
                           'PROMPT = "~/not a path"\n')
        self.assertEqual(values["CALLS_DIR"], f"{HOME}/Work calls")
        self.assertEqual(values["VOICES_FILE"], HOME)
        self.assertEqual(values["MODEL"], f"{HOME}/models/w")
        self.assertEqual(values["SUMMARY_CLAUDE_CONFIG_DIR"], "$HOME/.claude-work")
        self.assertEqual(values["DIARIZATION_MODEL"], "a/~/b")
        self.assertEqual(values["LOCAL_SUMMARY_MODEL"], "~user/m")
        self.assertEqual(values["PROMPT"], "~/not a path")  # not a path key

    def test_environment_does_not_override_the_file(self):
        self.toml.write_text('CALLS_DIR = "/tmp/a"\n')
        with mock.patch.dict(os.environ, {"CALLS_DIR": "/tmp/b", "KEEP_AUDIO": "1", "MODEL": "x"}):
            values = cc.load(self.folder)
        self.assertEqual(values["CALLS_DIR"], "/tmp/a")
        self.assertIs(values["KEEP_AUDIO"], False)
        self.assertEqual(values["MODEL"], DEFAULTS["MODEL"])

    def test_old_bash_config_alone_stops(self):
        old = self.folder / "config"
        old.write_text('CALLS_DIR="$HOME/Calls"\nKEEP_AUDIO=1\n')
        before = (old.read_bytes(), old.stat().st_mtime_ns)
        msg = self.error(None)
        self.assertEqual(msg, f'{old} is no longer read. Write your settings as TOML in {self.toml} '
                              f'(see README, "Config"). The old file is left as it is.')
        self.assertEqual((old.read_bytes(), old.stat().st_mtime_ns), before)
        self.assertFalse(self.toml.exists())

    def test_toml_wins_when_both_files_exist(self):
        (self.folder / "config").write_text("this is not read\n")
        self.assertEqual(self.load('SUMMARY = "local"\n')["SUMMARY"], "local")


class ConfigErrorTest(ConfigCase):
    def test_not_toml(self):
        msg = self.error("CALLS_DIR=~/Calls\n")
        self.assertTrue(msg.startswith(f"{self.toml}: not valid TOML: "), msg)

    def test_unknown_key_suggests_the_closest(self):
        self.assertEqual(self.error('CALL_DIR = "/tmp/x"\n'),
                         f"{self.toml}: unknown key CALL_DIR (did you mean CALLS_DIR?)")

    def test_unknown_key_without_a_close_match(self):
        self.assertEqual(self.error('ZZZ = 1\n'), f"{self.toml}: unknown key ZZZ")

    def test_a_table_is_an_unknown_key(self):
        self.assertTrue(self.error('[summary]\nmode = "off"\n').startswith(f"{self.toml}: unknown key summary"))

    def test_lower_case_key_is_unknown(self):
        self.assertIn("unknown key calls_dir (did you mean CALLS_DIR?)", self.error('calls_dir = "/x"\n'))

    def test_number_where_a_string_is_expected(self):
        self.assertEqual(self.error("LANGS = 3\n"), f"{self.toml}: LANGS must be a string, not 3")

    def test_zero_or_one_for_a_switch_is_an_error(self):
        self.assertEqual(self.error("KEEP_AUDIO = 1\n"), f"{self.toml}: KEEP_AUDIO must be true or false, not 1")
        self.assertEqual(self.error("DIARIZE = 0\n"), f"{self.toml}: DIARIZE must be true or false, not 0")
        self.assertEqual(self.error('SWITCH_OUTPUT = "1"\n'),
                         f'{self.toml}: SWITCH_OUTPUT must be true or false, not "1"')

    def test_negative_or_non_whole_delay(self):
        self.assertEqual(self.error("SILENCE_CHECK_SECONDS = -5\n"),
                         f"{self.toml}: SILENCE_CHECK_SECONDS must be a whole number, 0 or more, not -5")
        self.assertIn("not 2.5", self.error("SILENCE_CHECK_SECONDS = 2.5\n"))
        self.assertIn("not true", self.error("SILENCE_CHECK_SECONDS = true\n"))
        self.assertIn('not "30"', self.error('SILENCE_CHECK_SECONDS = "30"\n'))

    def test_unknown_summary_mode(self):
        self.assertEqual(self.error('SUMMARY = "private"\n'),
                         f"{self.toml}: SUMMARY must be one of cloud, local, off, not 'private'")


class ShellOutputTest(ConfigCase):
    def bash_values(self, *keys, env=None):
        """Run --shell in a subprocess and read `keys` back through bash."""
        script = ('eval "$("$PY" "$MOD" --shell)" || exit 9\n'
                  + "".join(f'printf "%s\\0" "${k}"\n' for k in keys))
        env = {**os.environ, "XDG_CONFIG_HOME": str(self.folder.parent), "PY": sys.executable,
               "MOD": str(ROOT / "clara_config.py"), **(env or {})}
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, check=True).stdout
        return out.split("\0")[:-1]

    def test_values_survive_bash(self):
        self.toml.write_text('PROMPT = """it\'s "quoted" $HOME `cmd` \\\\ and\na newline"""\n'
                             'CALLS_DIR = "~/My Calls"\nKEEP_AUDIO = true\n')
        prompt, calls, keep, diarize, secs = self.bash_values(
            "PROMPT", "CALLS_DIR", "KEEP_AUDIO", "DIARIZE", "SILENCE_CHECK_SECONDS")
        self.assertEqual(prompt, 'it\'s "quoted" $HOME `cmd` \\ and\na newline')
        self.assertEqual(calls, f"{HOME}/My Calls")
        self.assertEqual((keep, diarize, secs), ("true", "true", "30"))

    def test_environment_variable_does_not_change_the_output(self):
        self.assertEqual(self.bash_values("CALLS_DIR", env={"CALLS_DIR": "/tmp/b"}), [f"{HOME}/Calls"])

    def test_every_key_is_assigned(self):
        out = cc.shell(cc.load(self.folder))
        self.assertEqual([line.split("=", 1)[0] for line in out.splitlines()], list(cc.KEYS))

    def test_error_exits_1_with_the_message(self):
        self.toml.write_text("KEEP_AUDIO = 1\n")
        r = subprocess.run([sys.executable, str(ROOT / "clara_config.py"), "--shell"], capture_output=True,
                           text=True, env={**os.environ, "XDG_CONFIG_HOME": str(self.folder.parent)})
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr, f"clara: {self.toml}: KEEP_AUDIO must be true or false, not 1\n")

    def test_module_loads_neither_numpy_nor_the_transcriber(self):
        code = "import clara_config, sys; print(sorted({'numpy', 'transcribe'} & set(sys.modules)))"
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, check=True)
        self.assertEqual(r.stdout.strip(), "[]")


class TemplateTest(ConfigCase):
    def test_template_gives_exactly_the_defaults(self):
        self.assertEqual(self.load(cc.template()), self.load(""))

    def test_template_lists_every_key(self):
        text = cc.template()
        for key in cc.KEYS:
            self.assertRegex(text, rf"(?m)^(# )?{key} = ")
        tomllib.loads(text)  # valid TOML on its own


if __name__ == "__main__":
    unittest.main()
