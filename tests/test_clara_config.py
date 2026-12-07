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
    "CALLS_DIR": f"{HOME}/Calls", "MIC_DEVICE": "default", "CAPTURE": "tap", "CAPTURE_DEVICE": "BlackHole 2ch",
    "SWITCH_OUTPUT": True, "SILENCE_CHECK_SECONDS": 30,
    "MODEL": "mlx-community/whisper-large-v3-mlx", "LANGS": "en,pt", "PROMPT": "",
    "KEEP_AUDIO": False, "DIARIZE": True, "DIARIZATION_MODEL": "pyannote/speaker-diarization-community-1",
    "SUMMARY": "off", "SUMMARY_CLOUD_PROVIDER": "claude-cli", "SUMMARY_CLOUD_MODEL": "claude-opus-5-5",
    "SUMMARY_CLOUD_BASE_URL": "", "SUMMARY_CLAUDE_CONFIG_DIR": "", "SUMMARY_LOCAL_PROVIDER": "mlx",
    "SUMMARY_LOCAL_MODEL": "mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit", "SUMMARY_LOCAL_BASE_URL": "",
}
DERIVED = {"SUMMARY_CHOSEN": False}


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
        self.assertEqual(values, DEFAULTS | DERIVED | {"VOICES_FILE": str(self.folder / "voices.json")})

    def test_no_summary_keys_set(self):
        values = self.load('CALLS_DIR = "/tmp/calls"\n')
        self.assertEqual((values["SUMMARY"], values["SUMMARY_CHOSEN"]), ("off", False))
        self.assertEqual((values["SUMMARY_CLOUD_PROVIDER"], values["SUMMARY_CLOUD_MODEL"]), ("claude-cli", "claude-opus-5-5"))
        self.assertEqual(values["SUMMARY_LOCAL_PROVIDER"], "mlx")

    def test_writing_summary_counts_as_a_choice(self):
        self.assertIs(self.load('SUMMARY = "off"\n')["SUMMARY_CHOSEN"], True)
        self.assertIs(self.load('SUMMARY = "cloud"\n')["SUMMARY_CHOSEN"], True)

    def test_provider_slots(self):
        values = self.load('SUMMARY_CLOUD_PROVIDER = "openai-compatible"\n'
                           'SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"\nSUMMARY_CLOUD_MODEL = "m1"\n'
                           'SUMMARY_LOCAL_PROVIDER = "openai-compatible"\n'
                           'SUMMARY_LOCAL_BASE_URL = "http://[::1]:11434/v1"\nSUMMARY_LOCAL_MODEL = "~/m"\n')
        self.assertEqual(values["SUMMARY_CLOUD_BASE_URL"], "https://llm.example.com/v1")
        self.assertEqual(values["SUMMARY_LOCAL_BASE_URL"], "http://[::1]:11434/v1")
        self.assertEqual(values["SUMMARY_LOCAL_MODEL"], f"{HOME}/m")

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
                           'DIARIZATION_MODEL = "a/~/b"\nSUMMARY_LOCAL_MODEL = "~user/m"\n'
                           'PROMPT = "~/not a path"\n')
        self.assertEqual(values["CALLS_DIR"], f"{HOME}/Work calls")
        self.assertEqual(values["VOICES_FILE"], HOME)
        self.assertEqual(values["MODEL"], f"{HOME}/models/w")
        self.assertEqual(values["SUMMARY_CLAUDE_CONFIG_DIR"], "$HOME/.claude-work")
        self.assertEqual(values["DIARIZATION_MODEL"], "a/~/b")
        self.assertEqual(values["SUMMARY_LOCAL_MODEL"], "~user/m")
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

    def test_unknown_capture(self):
        self.assertEqual(self.error('CAPTURE = "loopback"\n'),
                         f"{self.toml}: CAPTURE must be one of tap, blackhole, not 'loopback'")

    def test_blackhole_capture(self):
        self.assertEqual(self.load('CAPTURE = "blackhole"\n')["CAPTURE"], "blackhole")

    def test_missing_base_url(self):
        self.assertEqual(self.error('SUMMARY_CLOUD_PROVIDER = "openai-compatible"\n'),
                         f"{self.toml}: SUMMARY_CLOUD_BASE_URL is required when SUMMARY_CLOUD_PROVIDER is openai-compatible")
        self.assertEqual(self.error('SUMMARY_LOCAL_PROVIDER = "openai-compatible"\n'),
                         f"{self.toml}: SUMMARY_LOCAL_BASE_URL is required when SUMMARY_LOCAL_PROVIDER is openai-compatible")

    def test_mlx_in_the_cloud_slot(self):
        self.assertEqual(self.error('SUMMARY_CLOUD_PROVIDER = "mlx"\n'),
                         f"{self.toml}: SUMMARY_CLOUD_PROVIDER must be one of claude-cli, anthropic, "
                         "openai-compatible, not 'mlx'")

    def test_cloud_cli_in_the_local_slot(self):
        self.assertEqual(self.error('SUMMARY_LOCAL_PROVIDER = "anthropic"\n'),
                         f"{self.toml}: SUMMARY_LOCAL_PROVIDER must be one of mlx, openai-compatible, not 'anthropic'")

    def test_base_url_must_be_http(self):
        for url in ("ftp://llm.example.com/v1", "llm.example.com/v1", "http://", "http://[::1"):
            with self.subTest(url=url):
                self.assertEqual(self.error(f'SUMMARY_CLOUD_BASE_URL = "{url}"\n'),
                                 f"{self.toml}: SUMMARY_CLOUD_BASE_URL must be an http or https URL, not {url!r}")

    def test_remote_host_in_the_local_slot(self):
        for url, host in (("https://llm.example.com/v1", "llm.example.com"),
                          ("http://localhost.example.com:11434/v1", "localhost.example.com"),
                          ("http://192.168.1.5:11434/v1", "192.168.1.5"), ("http://[::2]/v1", "::2")):
            with self.subTest(url=url):
                self.assertEqual(self.error(f'SUMMARY_LOCAL_PROVIDER = "openai-compatible"\n'
                                            f'SUMMARY_LOCAL_BASE_URL = "{url}"\n'),
                                 f"{self.toml}: SUMMARY_LOCAL_BASE_URL must point at this Mac "
                                 f"(localhost, 127.0.0.1 or ::1), not {host}")

    def test_a_remote_local_url_is_refused_even_with_mlx(self):
        self.assertIn("must point at this Mac", self.error('SUMMARY_LOCAL_BASE_URL = "https://llm.example.com/v1"\n'))

    def test_loopback_hosts_in_the_local_slot(self):
        for url in ("http://localhost:11434/v1", "http://127.0.0.1:8080/v1", "http://[::1]:8080/v1",
                    "https://LOCALHOST/v1"):
            with self.subTest(url=url):
                self.load(f'SUMMARY_LOCAL_PROVIDER = "openai-compatible"\nSUMMARY_LOCAL_BASE_URL = "{url}"\n')

    def test_old_model_keys_name_the_new_ones(self):
        self.assertEqual(self.error('SUMMARY_MODEL = "claude-opus-5-5"\n'),
                         f"{self.toml}: SUMMARY_MODEL was renamed to SUMMARY_CLOUD_MODEL")
        self.assertEqual(self.error('LOCAL_SUMMARY_MODEL = "org/m"\n'),
                         f"{self.toml}: LOCAL_SUMMARY_MODEL was renamed to SUMMARY_LOCAL_MODEL")

    def test_removed_call_output_says_to_delete_it(self):
        self.assertEqual(self.error('CALL_OUTPUT = "Calls Output"\n'),
                         f"{self.toml}: CALL_OUTPUT was removed: Clara now builds the call output itself; delete this line")

    def test_a_key_in_the_config_is_refused_without_echoing_it(self):
        secret = "sk-ant-not-a-real-key-123"
        cases = {"ANTHROPIC_API_KEY": "CLARA_ANTHROPIC_API_KEY", "OPENAI_API_KEY": "CLARA_OPENAI_API_KEY",
                 "SUMMARY_LOCAL_API_KEY": "CLARA_LOCAL_OPENAI_API_KEY", "anthropic_auth_token": "CLARA_ANTHROPIC_API_KEY",
                 "HF_TOKEN": "CLARA_OPENAI_API_KEY"}
        for key, variable in cases.items():
            with self.subTest(key=key):
                msg = self.error(f'{key} = "{secret}"\n')
                self.assertEqual(msg, f"{self.toml}: API keys are not read from the config; run clara setup "
                                      f"to store it in the Keychain, or set {variable}")
                self.assertNotIn(secret, msg)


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
        self.assertEqual([line.split("=", 1)[0] for line in out.splitlines()],
                         list(cc.KEYS) + ["SUMMARY_CHOSEN", "SUMMARY_CLOUD_LABEL"])

    def test_derived_summary_values(self):
        self.assertEqual(self.bash_values("SUMMARY_CHOSEN", "SUMMARY_CLOUD_LABEL"), ["false", "Claude"])
        self.toml.write_text('SUMMARY = "cloud"\nSUMMARY_CLOUD_PROVIDER = "openai-compatible"\n'
                             'SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"\n')
        self.assertEqual(self.bash_values("SUMMARY_CHOSEN", "SUMMARY_CLOUD_LABEL"), ["true", "llm.example.com"])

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


class DestinationTest(unittest.TestCase):
    """Where the cloud slot sends a transcript, and whether that leaves the Mac."""

    def values(self, provider, url=""):
        return cc.parse(f'SUMMARY_CLOUD_PROVIDER = "{provider}"\nSUMMARY_CLOUD_BASE_URL = "{url}"\n',
                        Path("/tmp/clara/config.toml"))

    def test_each_cloud_provider(self):
        cases = {("claude-cli", ""): ("Anthropic (Claude, through the claude CLI)", "Claude", True),
                 ("anthropic", ""): ("Claude (the Anthropic API)", "Claude API", True),
                 ("openai-compatible", "https://llm.example.com/v1"): ("llm.example.com", "llm.example.com", True),
                 ("openai-compatible", "http://localhost.example.com/v1"):
                     ("localhost.example.com", "localhost.example.com", True)}
        for (provider, url), expected in cases.items():
            with self.subTest(provider=provider, url=url):
                v = self.values(provider, url)
                self.assertEqual((cc.destination(v), cc.cloud_label(v), cc.leaves_mac(v)), expected)

    def test_a_loopback_cloud_slot_stays_on_the_mac(self):
        for url in ("http://127.0.0.1:8080/v1", "http://localhost:8080/v1", "http://[::1]:8080/v1"):
            with self.subTest(url=url):
                self.assertFalse(cc.leaves_mac(self.values("openai-compatible", url)))

    def test_a_base_url_left_over_from_another_provider_does_not_count(self):
        self.assertTrue(cc.leaves_mac(self.values("anthropic", "http://127.0.0.1:8080/v1")))


class TemplateTest(ConfigCase):
    def test_template_gives_exactly_the_defaults(self):
        self.assertEqual(self.load(cc.template()), self.load(""))

    def test_template_makes_no_summary_choice(self):
        text = cc.template()
        self.assertIn('\n# SUMMARY = "off"\n', text)
        self.assertNotRegex(text, r"(?m)^SUMMARY = ")
        self.assertIs(self.load(text)["SUMMARY_CHOSEN"], False)

    def test_template_leaves_capture_commented(self):
        # An older Clara stops on keys it doesn't know; a starter config must still work after a rollback.
        text = cc.template()
        self.assertIn('\n# CAPTURE = "tap"\n', text)
        self.assertNotRegex(text, r"(?m)^CAPTURE = ")

    def test_template_lists_every_key(self):
        text = cc.template()
        for key in cc.KEYS:
            self.assertRegex(text, rf"(?m)^(# )?{key} = ")
        tomllib.loads(text)  # valid TOML on its own


if __name__ == "__main__":
    unittest.main()
