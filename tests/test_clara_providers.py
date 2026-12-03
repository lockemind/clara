"""Unit tests for clara_providers.py: key lookup, the four providers and doctor's checks.

No request leaves the machine: the Anthropic API is a stub transport, OpenAI-compatible servers
are an http.server on 127.0.0.1, and `security` and `claude` are stubbed.

Run with the app's Python:  ~/.local/share/clara/venv/bin/python -m unittest discover tests
"""
import io
import json
import os
import socket
import socketserver
import sys
import tempfile
import threading
import types
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_xdg = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _xdg.name

import clara_config as cc
import clara_providers as cp

SECRET = "sk-test-not-a-real-key"
NO_ENV_KEYS = {k: v for k, v in os.environ.items() if not k.startswith("CLARA_")}


def values(text=""):
    return cc.parse(text, Path(_xdg.name) / "clara" / "config.toml")


def security(found=None):
    """A stub for subprocess.run that answers `security find-generic-password` like the Keychain."""
    def run(args, **kwargs):
        ok = found is not None
        return mock.Mock(returncode=0 if ok else 44, stdout=(found + "\n") if ok and "-w" in args else "", stderr="")
    return mock.Mock(side_effect=run)


class KeyLookupTest(unittest.TestCase):
    def test_environment_wins(self):
        run = security("from-keychain")
        with mock.patch.dict(os.environ, {"CLARA_ANTHROPIC_API_KEY": SECRET}), \
                mock.patch.object(cp.subprocess, "run", run):
            self.assertEqual(cp.find_key("cloud", "anthropic"), SECRET)
        run.assert_not_called()

    def test_keychain_when_the_variable_is_unset(self):
        run = security(SECRET)
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), mock.patch.object(cp.subprocess, "run", run):
            self.assertEqual(cp.find_key("cloud", "anthropic"), SECRET)
        self.assertEqual(run.call_args.args[0],
                         ["security", "find-generic-password", "-s", "clara", "-a", "anthropic", "-w"])

    def test_each_slot_has_its_own_account(self):
        for (slot, provider), (variable, account) in {
                ("cloud", "openai-compatible"): ("CLARA_OPENAI_API_KEY", "openai-compatible"),
                ("local", "openai-compatible"): ("CLARA_LOCAL_OPENAI_API_KEY", "openai-compatible-local")}.items():
            run = security(SECRET)
            with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), mock.patch.object(cp.subprocess, "run", run):
                cp.find_key(slot, provider)
            self.assertEqual(run.call_args.args[0][5], account)
            with mock.patch.dict(os.environ, {variable: "env"}):
                self.assertEqual(cp.find_key(slot, provider), "env")

    def test_no_key_anywhere(self):
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), \
                mock.patch.object(cp.subprocess, "run", security(None)), \
                mock.patch.object(cp, "ask_anthropic") as sent:
            with self.assertRaises(cp.ProviderError) as ctx:
                cp.ask("cloud", values('SUMMARY_CLOUD_PROVIDER = "anthropic"\n'), "prompt")
        self.assertIn("CLARA_ANTHROPIC_API_KEY", str(ctx.exception))
        self.assertIn("clara setup", str(ctx.exception))
        sent.assert_not_called()

    def test_the_key_never_appears_in_an_argument_list(self):
        run = security(SECRET)
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), mock.patch.object(cp.subprocess, "run", run):
            cp.find_key("cloud", "anthropic")
            cp.key_source("cloud", "anthropic")
        for call in run.call_args_list:
            self.assertNotIn(SECRET, " ".join(call.args[0]))
            self.assertNotIn("input", call.kwargs)

    def test_presence_is_checked_without_reading_the_secret(self):
        run = security(SECRET)
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), mock.patch.object(cp.subprocess, "run", run):
            self.assertEqual(cp.key_source("cloud", "anthropic"), "the Keychain")
        self.assertNotIn("-w", run.call_args.args[0])


class ClaudeCliTest(unittest.TestCase):
    def run_claude(self, config_text):
        folder = Path(tempfile.mkdtemp())
        (folder / "config.toml").write_text(config_text)
        done = mock.Mock(returncode=0, stdout="## Summary\n- Hi.", stderr="")
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "/inherited"}), \
                mock.patch.object(cp.subprocess, "run", return_value=done) as run:
            reply = cp.ask("cloud", cc.load(folder), "prompt")
        return reply, run

    def test_claude_runs_with_the_configured_account(self):
        _, run = self.run_claude('SUMMARY_CLAUDE_CONFIG_DIR = "~/.claude-work"\n')
        self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CONFIG_DIR"], f"{Path.home()}/.claude-work")
        _, run = self.run_claude("")
        self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CONFIG_DIR"], "/inherited")

    def test_claude_runs_bare_with_the_cloud_model(self):
        reply, run = self.run_claude('SUMMARY_CLOUD_MODEL = "claude-sonnet-5-5"\nCALLS_DIR = "/tmp/calls"\n')
        self.assertEqual(run.call_args.args[0][1:], ["-p", "--model", "claude-sonnet-5-5", "--tools", "",
                                                    "--setting-sources", "", "--strict-mcp-config",
                                                    "--no-session-persistence"])
        self.assertEqual(run.call_args.kwargs["input"], "prompt")
        self.assertEqual(run.call_args.kwargs["cwd"], Path("/tmp/calls"))
        self.assertEqual((reply.text, reply.by), ("## Summary\n- Hi.", "claude-sonnet-5-5 through the claude CLI"))

    def test_a_failed_run_raises(self):
        failed = mock.Mock(returncode=1, stdout="", stderr="not logged in")
        with mock.patch.object(cp.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(cp.ProviderError, "claude CLI exited 1: not logged in"):
                cp.ask("cloud", values(), "prompt")


def sse(text="## Summary\n- Hi.", stop_reason="end_turn", model="claude-opus-5-5"):
    events = [
        ("message_start", {"type": "message_start", "message": {
            "id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": [],
            "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}}),
        ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}),
        ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}}),
        ("content_block_stop", {"type": "content_block_stop", "index": 0}),
        ("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None},
                           "usage": {"output_tokens": 5}}),
        ("message_stop", {"type": "message_stop"}),
    ]
    return "".join(f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in events).encode()


class AnthropicTest(unittest.TestCase):
    """The request through a stub transport: where it goes, with which key, carrying what."""

    def setUp(self):
        import anthropic
        import httpx2
        self.anthropic, self.httpx = anthropic, httpx2
        self.requests = []
        self.respond = lambda request: httpx2.Response(200, headers={"content-type": "text/event-stream"},
                                                        content=sse())
        # Another tool's settings, which must all be ignored.
        env = NO_ENV_KEYS | {"ANTHROPIC_BASE_URL": "https://proxy.example.com", "ANTHROPIC_API_KEY": "sk-other",
                             "ANTHROPIC_AUTH_TOKEN": "tok-other", "ANTHROPIC_CUSTOM_HEADERS": "X-Leak: yes"}
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        sleep = mock.patch("anthropic._base_client.time.sleep")  # retries without waiting
        sleep.start()
        self.addCleanup(sleep.stop)

    def client(self):
        def handler(request):
            self.requests.append(request)
            return self.respond(request)
        return self.anthropic.DefaultHttpxClient(transport=self.httpx.MockTransport(handler))

    def ask(self, model="claude-opus-5-5", prompt="PROMPT\n# stand-up\n"):
        return cp.ask_anthropic(model, prompt, SECRET, http_client=self.client())

    def error(self, status, kind, message="nope", **kwargs):
        self.respond = lambda request: self.httpx.Response(
            status, json={"type": "error", "error": {"type": kind, "message": message}},
            headers={"retry-after-ms": "1"})
        with self.assertRaises(cp.ProviderError) as ctx:
            self.ask(**kwargs)
        return str(ctx.exception)

    def test_request_goes_to_api_anthropic_com_with_claras_key(self):
        reply = self.ask()
        (request,) = self.requests
        self.assertEqual(str(request.url), "https://api.anthropic.com/v1/messages?beta=true")
        self.assertEqual(request.headers["x-api-key"], SECRET)
        self.assertNotIn("authorization", request.headers)
        self.assertNotIn("x-leak", request.headers)
        self.assertEqual(request.headers["anthropic-beta"], cp.FALLBACK_BETA)
        body = json.loads(request.content)
        self.assertEqual(body, {"model": "claude-opus-5-5", "max_tokens": 16000, "stream": True,
                                "output_config": {"effort": "high"}, "fallbacks": "default",
                                "messages": [{"role": "user", "content": "PROMPT\n# stand-up\n"}]})
        self.assertEqual((reply.text, reply.by), ("## Summary\n- Hi.", "claude-opus-5-5 through the Anthropic API"))
        self.assertFalse([k for k in os.environ if k.startswith("ANTHROPIC_")])

    def test_keychain_key_through_ask(self):
        with mock.patch.object(cp.subprocess, "run", security(SECRET)), \
                mock.patch.object(cp, "ask_anthropic", return_value=cp.Reply("x", "y")) as sent:
            cp.ask("cloud", values('SUMMARY_CLOUD_PROVIDER = "anthropic"\n'), "prompt")
        self.assertEqual(sent.call_args.args, ("claude-opus-5-5", "prompt", SECRET))

    def test_no_fallback_for_a_model_without_it(self):
        self.ask(model="claude-haiku-5-5")
        body = json.loads(self.requests[0].content)
        self.assertNotIn("fallbacks", body)
        self.assertNotIn("anthropic-beta", self.requests[0].headers)

    def test_the_model_that_answered_is_named(self):
        self.respond = lambda r: self.httpx.Response(200, headers={"content-type": "text/event-stream"},
                                                     content=sse(model="claude-opus-4-8"))
        self.assertEqual(self.ask().by, "claude-opus-4-8 through the Anthropic API")

    def test_refusal_and_max_tokens_write_nothing(self):
        for stop, expected in (("refusal", "declined"), ("max_tokens", "cut off")):
            with self.subTest(stop=stop):
                self.respond = lambda r, stop=stop: self.httpx.Response(
                    200, headers={"content-type": "text/event-stream"}, content=sse(stop_reason=stop))
                with self.assertRaisesRegex(cp.ProviderError, expected):
                    self.ask()

    def test_each_error_class_has_its_message(self):
        self.assertEqual(self.error(401, "authentication_error"),
                         "the Anthropic API refused Clara's key (check it, or store a new one with clara setup)")
        self.assertEqual(self.error(429, "rate_limit_error"), "the Anthropic API is busy, try again later")
        self.assertEqual(self.error(529, "overloaded_error"), "the Anthropic API is busy, try again later")
        self.assertEqual(self.error(400, "invalid_request_error", "prompt is too long: 1200000 tokens > 1000000 maximum"),
                         "the transcript is too long for claude-opus-5-5 (Anthropic API)")
        self.assertIn("rejected the request: bad field", self.error(400, "invalid_request_error", "bad field"))

    def test_busy_is_retried_before_failing(self):
        self.error(529, "overloaded_error")
        self.assertEqual(len(self.requests), 3)

    def test_unreachable(self):
        def refuse(request):
            raise self.httpx.ConnectError("no route")
        self.respond = refuse
        with self.assertRaises(cp.ProviderError) as ctx:
            self.ask()
        self.assertEqual(str(ctx.exception), "couldn't reach api.anthropic.com")


class Server:
    """An OpenAI-compatible server on 127.0.0.1 that records what it was sent."""

    def __init__(self, status=200, reply=None):
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                outer.requests.append((self.path, dict(self.headers), json.loads(body)))
                self.respond()

            def do_GET(self):
                outer.requests.append((self.path, dict(self.headers), None))
                self.respond()

            def respond(self):
                data = reply if reply is not None else {"choices": [{"message": {"content": "## Summary\n- Hi."}}]}
                out = data.encode() if isinstance(data, str) else json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            def log_message(self, *args):
                pass

        self.httpd = LocalHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"
        serve(self.httpd)

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class LocalHTTPServer(HTTPServer):
    """HTTPServer without its reverse DNS lookup of the host name on bind (slow, and not loopback-only)."""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


def serve(httpd):
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()


def closed_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class OpenAICompatibleTest(unittest.TestCase):
    def serve(self, **kwargs):
        server = Server(**kwargs)
        self.addCleanup(server.close)
        return server

    def local(self, url):
        return values(f'SUMMARY_LOCAL_PROVIDER = "openai-compatible"\nSUMMARY_LOCAL_BASE_URL = "{url}"\n'
                      'SUMMARY_LOCAL_MODEL = "m1"\n')

    def test_request_without_a_key(self):
        server = self.serve()
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), \
                mock.patch.object(cp.subprocess, "run", security(None)):
            reply = cp.ask("local", self.local(server.url), "PROMPT\nbody")
        ((path, headers, body),) = server.requests
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(body, {"model": "m1", "messages": [{"role": "user", "content": "PROMPT\nbody"}]})
        self.assertNotIn("Authorization", headers)
        self.assertEqual((reply.text, reply.by), ("## Summary\n- Hi.", "m1 at 127.0.0.1"))

    def test_request_with_the_slots_key(self):
        server = self.serve()
        with mock.patch.dict(os.environ, NO_ENV_KEYS | {"CLARA_LOCAL_OPENAI_API_KEY": SECRET,
                                                        "CLARA_OPENAI_API_KEY": "the-cloud-key"}, clear=True):
            cp.ask("local", self.local(server.url + "/"), "p")
        self.assertEqual(server.requests[0][1]["Authorization"], f"Bearer {SECRET}")

    def test_a_proxy_is_never_used_for_this_mac(self):
        server = self.serve()
        with mock.patch.dict(os.environ, NO_ENV_KEYS | {"http_proxy": f"http://127.0.0.1:{closed_port()}",
                                                        "HTTP_PROXY": f"http://127.0.0.1:{closed_port()}"}, clear=True), \
                mock.patch.object(cp.subprocess, "run", security(None)):
            cp.ask("local", self.local(server.url), "p")
        self.assertEqual(len(server.requests), 1)

    def test_a_server_error_names_the_status_and_the_body(self):
        server = self.serve(status=500, reply="model not loaded: " + "x" * 400)
        with mock.patch.object(cp.subprocess, "run", security(None)), self.assertRaises(cp.ProviderError) as ctx:
            cp.ask("local", self.local(server.url), "p")
        self.assertTrue(str(ctx.exception).startswith(f"the server at {server.url} answered 500: model not loaded: xxx"))
        self.assertLess(len(str(ctx.exception)), 400)

    def test_nothing_listening_names_the_address(self):
        url = f"http://localhost:{closed_port()}/v1"
        with mock.patch.object(cp.subprocess, "run", security(None)), self.assertRaises(cp.ProviderError) as ctx:
            cp.ask("local", self.local(url), "p")
        self.assertIn(f"couldn't reach the server at {url}", str(ctx.exception))

    def test_a_redirect_is_not_followed(self):
        class Redirect(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(307)
                self.send_header("Location", "http://llm.example.com/v1/chat/completions")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass
        httpd = LocalHTTPServer(("127.0.0.1", 0), Redirect)
        serve(httpd)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        with mock.patch.object(cp.subprocess, "run", security(None)), \
                self.assertRaisesRegex(cp.ProviderError, "answered 307"):
            cp.ask("local", self.local(f"http://127.0.0.1:{httpd.server_port}/v1"), "p")

    def test_an_answer_without_text(self):
        server = self.serve(reply={"choices": []})
        with mock.patch.object(cp.subprocess, "run", security(None)), \
                self.assertRaisesRegex(cp.ProviderError, "without a chat completion"):
            cp.ask("local", self.local(server.url), "p")


def no_remote_connections(test):
    """Patch socket connections so any to a non-loopback address fails the test."""
    real = socket.socket.connect

    def connect(sock, address):
        if address[0] not in ("127.0.0.1", "::1", "localhost"):
            test.fail(f"connected to {address}")
        return real(sock, address)
    return mock.patch.object(socket.socket, "connect", connect)


class MlxTest(unittest.TestCase):
    def test_runs_in_process_without_the_network(self):
        tok = mock.Mock()
        tok.apply_chat_template.return_value = "chat"
        mlx_lm = types.ModuleType("mlx_lm")
        mlx_lm.load = mock.Mock(return_value=("model", tok))
        mlx_lm.generate = mock.Mock(return_value=" ## Summary\n")
        sample_utils = types.ModuleType("mlx_lm.sample_utils")
        sample_utils.make_sampler = mock.Mock()

        def connect(*args):
            raise AssertionError("the MLX provider opened a socket")
        with mock.patch.dict(sys.modules, {"mlx_lm": mlx_lm, "mlx_lm.sample_utils": sample_utils}), \
                mock.patch.object(socket.socket, "connect", connect):
            reply = cp.ask("local", values(), "PROMPT")
        mlx_lm.load.assert_called_once_with("mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit")
        tok.apply_chat_template.assert_called_once_with([{"role": "user", "content": "PROMPT"}], add_generation_prompt=True)
        self.assertEqual((reply.text, reply.by),
                         ("## Summary", "the local model Qwen3-30B-A3B-Instruct-2507-4bit with MLX on this Mac"))


class CheckTest(unittest.TestCase):
    """`--check`: doctor's lines. Nothing is sent off the Mac and no secret is read."""

    def check(self, text, slots=("cloud", "local"), keychain=None, claude=None):
        run = security(keychain)
        lines = io.StringIO()
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), \
                mock.patch.object(cp.subprocess, "run", run), \
                mock.patch.object(cp, "claude_account", return_value=claude), \
                mock.patch.object(cp, "mlx_downloaded", return_value=False), \
                no_remote_connections(self), redirect_stdout(lines):
            rc = cp.check(list(slots), values(text))
        for call in run.call_args_list:
            self.assertNotIn("-w", call.args[0])
        return rc, lines.getvalue().splitlines()

    def test_anthropic_without_a_key(self):
        rc, lines = self.check('SUMMARY = "cloud"\nSUMMARY_CLOUD_PROVIDER = "anthropic"\n', slots=["cloud"])
        self.assertEqual(rc, 1)
        self.assertTrue(lines[0].startswith("  ✗ cloud summaries: no key for the Anthropic API"), lines)
        self.assertIn("CLARA_ANTHROPIC_API_KEY", lines[0])
        self.assertIn("clara setup", lines[0])

    def test_anthropic_with_a_keychain_key(self):
        rc, lines = self.check('SUMMARY = "cloud"\nSUMMARY_CLOUD_PROVIDER = "anthropic"\n', ["cloud"], keychain=SECRET)
        self.assertEqual(rc, 0)
        self.assertIn("key from the Keychain", lines[0])
        self.assertNotIn(SECRET, "\n".join(lines))

    def test_local_server_down_while_cloud_is_used(self):
        url = f"http://localhost:{closed_port()}/v1"
        rc, lines = self.check(f'SUMMARY = "cloud"\nSUMMARY_LOCAL_PROVIDER = "openai-compatible"\n'
                               f'SUMMARY_LOCAL_BASE_URL = "{url}"\n', claude=(True, "me@example.com"))
        self.assertEqual(rc, 0)
        self.assertTrue(lines[1].startswith(f"  · local summaries: nothing answers at {url}"), lines)

    def test_local_server_down_while_local_is_used(self):
        url = f"http://127.0.0.1:{closed_port()}/v1"
        rc, lines = self.check(f'SUMMARY = "local"\nSUMMARY_LOCAL_PROVIDER = "openai-compatible"\n'
                               f'SUMMARY_LOCAL_BASE_URL = "{url}"\n', slots=["local"])
        self.assertEqual(rc, 1)
        self.assertTrue(lines[0].startswith("  ✗ local summaries: nothing answers"))

    def test_local_server_up(self):
        server = Server(status=404)
        self.addCleanup(server.close)
        rc, lines = self.check(f'SUMMARY = "local"\nSUMMARY_LOCAL_PROVIDER = "openai-compatible"\n'
                               f'SUMMARY_LOCAL_BASE_URL = "{server.url}"\n', slots=["local"])
        self.assertEqual(rc, 0)
        self.assertEqual(server.requests[0][0], "/v1/models")
        self.assertNotIn("Authorization", server.requests[0][1])

    def test_remote_endpoint_is_never_contacted(self):
        rc, lines = self.check('SUMMARY = "cloud"\nSUMMARY_CLOUD_PROVIDER = "openai-compatible"\n'
                               'SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"\n', ["cloud"])
        self.assertEqual(rc, 0)
        self.assertIn("llm.example.com", lines[0])
        self.assertIn("not contacted by doctor", lines[0])

    def test_summaries_not_chosen(self):
        rc, lines = self.check("", claude=None)
        self.assertEqual(rc, 0)
        self.assertEqual(lines[0], "  · summaries are off until you choose: run clara setup")
        self.assertTrue(all(line.startswith("  · ") for line in lines), lines)

    def test_claude_not_logged_in_fails_only_for_cloud(self):
        rc, lines = self.check('SUMMARY = "cloud"\n', ["cloud"], claude=(False, ""))
        self.assertEqual(rc, 1)
        self.assertIn("claude is not logged in", lines[0])
        rc, lines = self.check('SUMMARY = "local"\n', ["cloud"], claude=(False, ""))
        self.assertEqual(rc, 0)
        self.assertTrue(lines[0].startswith("  · "))

    def test_the_login_is_checked_as_the_summary_runs(self):
        done = mock.Mock(stdout='{\n  "loggedIn": true,\n  "email": "me@example.com"\n}')
        env = NO_ENV_KEYS | {"CLAUDE_CONFIG_DIR": "/inherited"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(cp.os, "access", return_value=True), \
                mock.patch.object(cp.subprocess, "run", return_value=done) as run:
            self.assertEqual(cp.claude_account(""), (True, "me@example.com"))
            self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CONFIG_DIR"], "/inherited")
            cp.claude_account("/x/.claude-work")
            self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CONFIG_DIR"], "/x/.claude-work")
        with mock.patch.dict(os.environ, NO_ENV_KEYS, clear=True), mock.patch.object(cp.os, "access", return_value=True), \
                mock.patch.object(cp.subprocess, "run", return_value=done) as run:
            cp.claude_account("")
            self.assertNotIn("CLAUDE_CONFIG_DIR", run.call_args.kwargs["env"])

    def test_module_loads_neither_anthropic_nor_mlx(self):
        import subprocess
        code = "import clara_providers, sys; print(sorted({'anthropic', 'mlx_lm', 'numpy'} & set(sys.modules)))"
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, check=True)
        self.assertEqual(r.stdout.strip(), "[]")


if __name__ == "__main__":
    unittest.main()
