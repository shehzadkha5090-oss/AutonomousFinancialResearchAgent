"""Day 3 tests: configuration loading and structured logging.

Everything here runs on the standard library only — no installs —
matching the free-stack rule that a reviewer can verify the project
from a bare clone.
"""

import json
import logging
import tempfile
import unittest
from pathlib import Path

from agent.config import ConfigError, load_settings
from agent.logging_setup import (
    ROOT_LOGGER_NAME,
    JsonFormatter,
    get_logger,
    log_event,
    setup_logging,
)


def load(env):
    """load_settings from a fixed mapping, ignoring any real .env."""
    return load_settings(env=env, dotenv_path=None)


class TestModeResolution(unittest.TestCase):
    def test_no_keys_means_mock_mode(self):
        settings = load({})
        self.assertTrue(settings.mock_mode)
        self.assertEqual(settings.effective_mode, "mock")
        self.assertIsNone(settings.llm_provider)

    def test_auto_with_key_means_live(self):
        settings = load({"OPENAI_API_KEY": "sk-test"})
        self.assertFalse(settings.mock_mode)
        self.assertEqual(settings.effective_mode, "live")
        self.assertEqual(settings.llm_provider, "openai")

    def test_anthropic_key_detected(self):
        settings = load({"ANTHROPIC_API_KEY": "sk-ant-test"})
        self.assertEqual(settings.llm_provider, "anthropic")
        self.assertFalse(settings.mock_mode)

    def test_mock_mode_forced_even_with_key(self):
        settings = load({"ARA1_MODE": "mock", "OPENAI_API_KEY": "sk-test"})
        self.assertTrue(settings.mock_mode)

    def test_live_without_key_degrades_to_mock_with_warning(self):
        settings = load({"ARA1_MODE": "live"})
        self.assertTrue(settings.mock_mode)
        self.assertEqual(len(settings.warnings), 1)
        self.assertIn("mock mode", settings.warnings[0])

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ConfigError):
            load({"ARA1_MODE": "turbo"})

    def test_invalid_log_level_rejected(self):
        with self.assertRaises(ConfigError):
            load({"ARA1_LOG_LEVEL": "CHATTY"})


class TestValues(unittest.TestCase):
    def test_defaults(self):
        settings = load({})
        self.assertEqual(settings.max_tool_calls, 25)
        self.assertEqual(settings.log_level, "INFO")
        self.assertEqual(settings.cache_ttl_seconds, 300)
        self.assertIn("ARA1", settings.sec_edgar_user_agent)

    def test_numeric_overrides(self):
        settings = load(
            {
                "ARA1_MAX_TOOL_CALLS": "10",
                "ARA1_CACHE_TTL_SECONDS": "60",
                "ARA1_REQUEST_TIMEOUT_SECONDS": "5.5",
            }
        )
        self.assertEqual(settings.max_tool_calls, 10)
        self.assertEqual(settings.cache_ttl_seconds, 60)
        self.assertEqual(settings.request_timeout_seconds, 5.5)

    def test_bad_numbers_rejected(self):
        for env in (
            {"ARA1_MAX_TOOL_CALLS": "many"},
            {"ARA1_MAX_TOOL_CALLS": "0"},
            {"ARA1_REQUEST_TIMEOUT_SECONDS": "-1"},
        ):
            with self.assertRaises(ConfigError):
                load(env)

    def test_search_providers_listed_best_first(self):
        settings = load({"NEWSAPI_KEY": "n", "TAVILY_API_KEY": "t"})
        self.assertEqual(settings.search_providers, ("tavily", "newsapi"))


class TestSecretSafety(unittest.TestCase):
    def test_repr_and_summary_never_show_keys(self):
        settings = load({"OPENAI_API_KEY": "sk-very-secret"})
        self.assertNotIn("sk-very-secret", repr(settings))
        self.assertNotIn("sk-very-secret", json.dumps(settings.summary()))
        self.assertEqual(settings.summary()["llm_provider"], "openai")

    def test_redact_scrubs_known_keys(self):
        settings = load({"OPENAI_API_KEY": "sk-very-secret"})
        cleaned = settings.redact("provider said: bad key sk-very-secret !!")
        self.assertNotIn("sk-very-secret", cleaned)
        self.assertIn("***", cleaned)


class TestDotenvFile(unittest.TestCase):
    def test_env_file_read_and_real_env_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                "# comment\n"
                "ARA1_MODE=mock\n"
                'ARA1_LOG_LEVEL="DEBUG"\n'
                "OPENAI_API_KEY=sk-from-file\n",
                encoding="utf-8",
            )
            settings = load_settings(
                env={"ARA1_LOG_LEVEL": "WARNING"}, dotenv_path=env_file
            )
        self.assertEqual(settings.mode, "mock")
        self.assertEqual(settings.log_level, "WARNING")  # real env wins
        self.assertTrue(settings.has_llm_key)

    def test_missing_env_file_is_fine(self):
        settings = load_settings(env={}, dotenv_path="/nonexistent/.env")
        self.assertTrue(settings.mock_mode)


class TestLogging(unittest.TestCase):
    def tearDown(self):
        root = logging.getLogger(ROOT_LOGGER_NAME)
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()

    def test_setup_is_idempotent(self):
        setup_logging(level="INFO")
        setup_logging(level="INFO")
        root = logging.getLogger(ROOT_LOGGER_NAME)
        self.assertEqual(len(root.handlers), 1)

    def test_get_logger_namespaces_under_ara1(self):
        self.assertEqual(get_logger("agent.core").name, "ara1.agent.core")
        self.assertEqual(get_logger("ara1.tools").name, "ara1.tools")

    def test_json_formatter_shape(self):
        record = logging.LogRecord(
            name="ara1.agent.core",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="plan_created",
            args=(),
            exc_info=None,
        )
        record.event = "plan_created"
        record.fields = {"steps": 6}
        payload = json.loads(JsonFormatter().format(record))
        self.assertEqual(payload["level"], "INFO")
        self.assertEqual(payload["event"], "plan_created")
        self.assertEqual(payload["fields"], {"steps": 6})
        self.assertTrue(payload["timestamp"].endswith("Z"))

    def test_log_file_gets_json_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "logs" / "ara1.log"
            setup_logging(level="INFO", log_file=log_path)
            log_event(get_logger("agent.core"), "run_started", mode="mock")
            for handler in logging.getLogger(ROOT_LOGGER_NAME).handlers:
                handler.flush()
            lines = log_path.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 1)
        payload = json.loads(lines[0])
        self.assertEqual(payload["event"], "run_started")
        self.assertEqual(payload["fields"], {"mode": "mock"})

    def test_bad_level_rejected(self):
        with self.assertRaises(ValueError):
            setup_logging(level="CHATTY")


if __name__ == "__main__":
    unittest.main()
