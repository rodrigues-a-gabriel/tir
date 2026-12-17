"""
Unit tests for WebappInternal.wait_login_screen: the wait for the login screen logs when it
starts, every minute while it lasts and how it ends (found, or not found with the dialogs on
screen), so a webapp that never shows the login screen does not look like a frozen test.
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

from bs4 import BeautifulSoup  # noqa: E402

from tir.technologies import webapp_internal  # noqa: E402
from tir.technologies.core.language import LanguagePack  # noqa: E402

WebappInternal = webapp_internal.WebappInternal

DIALOG = "<body><wa-dialog><wa-text-view caption='Aguarde'></wa-text-view></wa-dialog></body>"


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def time(self):
        return self.now


def build_webapp(clock, found_after=None, dom="<body></body>", language="en-us"):
    webapp = WebappInternal.__new__(WebappInternal)
    webapp.language = LanguagePack(language)
    webapp.config = SimpleNamespace(time_out=90, poui_login=False)

    def wait_element_timeout(term, scrap_type, timeout, main_container, twebview):
        if found_after is not None and clock.now + timeout >= found_after:
            clock.now = found_after
            return True
        clock.now += timeout
        return False

    webapp.wait_element_timeout = mock.Mock(side_effect=wait_element_timeout)
    webapp.get_current_DOM = mock.Mock(return_value=BeautifulSoup(dom, "html.parser"))
    return webapp


class WaitLoginScreenTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        patcher = mock.patch.object(webapp_internal.time, "time", self.clock.time)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.logger = mock.Mock()
        patcher = mock.patch.object(webapp_internal, "logger", return_value=self.logger)
        patcher.start()
        self.addCleanup(patcher.stop)

    def messages(self, level):
        return [call.args[0] for call in getattr(self.logger, level).call_args_list]

    def test_found_logs_start_and_how_long_it_took(self):
        webapp = build_webapp(self.clock, found_after=75)
        self.assertTrue(webapp.wait_login_screen("[name=cGetUser]", timeout=270))
        self.assertEqual(self.messages("info"), [
            "Waiting for the login screen (up to 270s)",
            "Still waiting for the login screen (60s of 270s)",
            "Login screen found in 75s",
        ])
        self.logger.warning.assert_not_called()

    def test_not_found_says_so_every_minute_and_at_the_end(self):
        webapp = build_webapp(self.clock, dom=DIALOG)
        self.assertFalse(webapp.wait_login_screen("[name=cGetUser]", timeout=270))
        self.assertEqual(self.messages("info"), [
            "Waiting for the login screen (up to 270s)",
            "Still waiting for the login screen (60s of 270s)",
            "Still waiting for the login screen (120s of 270s)",
            "Still waiting for the login screen (180s of 270s)",
            "Still waiting for the login screen (240s of 270s)",
        ])
        timeouts = [call.kwargs["timeout"] for call in webapp.wait_element_timeout.call_args_list]
        self.assertEqual(timeouts, [60, 60, 60, 60, 30])
        warning, = self.messages("warning")
        self.assertIn("Login screen not found after 270s", warning)
        self.assertIn("Aguarde", warning)

    def test_messages_follow_the_language(self):
        webapp = build_webapp(self.clock, language="pt-br")
        self.assertFalse(webapp.wait_login_screen("[name=cGetUser]", timeout=90))
        self.assertEqual(self.messages("info"), [
            "Aguardando a tela de login (até 90s)",
            "Ainda aguardando a tela de login (60s de 90s)",
        ])
        warning, = self.messages("warning")
        self.assertEqual(warning, "Tela de login não encontrada após 90s: o webapp não mostrou a tela de "
                                  "usuário/senha. Diálogos na tela: nenhum")

    def test_every_language_has_the_messages(self):
        for language in ("en-us", "pt-br", "es-es", "ru-ru"):
            messages = LanguagePack(language).messages
            messages.login_screen_waiting.format(timeout=1)
            messages.login_screen_still_waiting.format(elapsed=1, timeout=1)
            messages.login_screen_found.format(elapsed=1)
            messages.login_screen_not_found.format(timeout=1, dialogs="x")
            self.assertTrue(messages.login_screen_no_dialogs)
            self.assertTrue(messages.login_screen_restart)

    def test_user_screen_restarts_the_browser_when_not_found(self):
        webapp = build_webapp(self.clock)
        webapp.config = SimpleNamespace(time_out=90, poui_login=False, user="u", password="p",
                                        user_cfg="", password_cfg="", smart_test=False)
        webapp.webapp_shadowroot = mock.Mock(return_value=True)
        webapp.wait_login_screen = mock.Mock(return_value=False)
        webapp.reload_user_screen = mock.Mock(side_effect=RuntimeError("stop here"))
        # Login screen missing: the environment is checked (STARTPATH) before reloading
        webapp.check_environment_entry = mock.Mock(return_value=False)
        with mock.patch.object(webapp_internal.browser_prompts, "check_browser_prompts"):
            with self.assertRaises(RuntimeError):
                webapp.user_screen()
        webapp.wait_login_screen.assert_called_once_with("[name=cGetUser], [name=cUser]", timeout=90, twebview=False)
        webapp.check_environment_entry.assert_called_once_with(timeout=webapp_internal.WebappInternal.ENVIRONMENT_CHECK_TIMEOUT)
        self.assertIn("Restarting the browser", self.messages("warning")[0])


if __name__ == "__main__":
    unittest.main()
