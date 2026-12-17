"""
Unit tests for WebappInternal.check_login_result, which runs right after Enter on the login
screen, until the environment screen shows up:

- a login error (invalid password, blocked user...) fails the test right away, with the
  Protheus message and without a restart to try again;
- the password change dialog is left to update_password;
- other dialogs are only logged.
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


def build_webapp(*dialogs, environment_after=None, alert=None, language="pt-br", poui_login=False):
    """dialogs: one list of dialog texts per loop; environment_after: loop where the environment screen shows up."""
    webapp = WebappInternal.__new__(WebappInternal)
    webapp.config = SimpleNamespace(time_out=30, poui_login=poui_login, user="tir_user")
    webapp.language = LanguagePack(language)
    webapp.restart_counter = 0
    webapp.webapp_shadowroot = mock.Mock(return_value=True)
    loops = {"n": 0}

    def element_exists(**_):
        loops["n"] += 1
        return environment_after is not None and loops["n"] > environment_after

    webapp.element_exists = mock.Mock(side_effect=element_exists)
    webapp.alert_text = mock.Mock(return_value=alert)
    webapp.screen_dialog_messages = mock.Mock(side_effect=[list(d) for d in dialogs] + [[]] * 1000)
    webapp.update_password = mock.Mock()
    webapp.log_error = mock.Mock()
    return webapp


def fake_clock():
    clock = iter(range(0, 10000))
    return mock.patch.object(webapp_internal.time, "time", lambda: next(clock))


@mock.patch.object(webapp_internal, "logger", mock.Mock())
class LoginErrorTests(unittest.TestCase):
    def assert_login_error(self, webapp, text):
        with self.assertRaises(ValueError) as error:
            webapp.check_login_result()
        self.assertIn("Couldn't log in with the user 'tir_user'", str(error.exception))
        self.assertIn(text, str(error.exception))
        webapp.log_error.assert_called_once_with(str(error.exception))
        self.assertEqual(webapp.restart_counter, 3)
        return error

    def test_invalid_password_fails_right_away_with_the_message(self):
        webapp = build_webapp([], ["TOTVS Usuário/Senha inválido. Ok"])
        self.assert_login_error(webapp, "Usuário/Senha inválido.")
        self.assertEqual(webapp.screen_dialog_messages.call_count, 2)

    def test_terms_of_every_language(self):
        for text in ("Usuário não autenticado", "Invalid user or password", "Contraseña incorrecta", "Usuário bloqueado",
                     "User blocked", "Acesso NÃO autorizado", "Access denied"):
            with self.subTest(text=text):
                self.assert_login_error(build_webapp([text]), text)

    def test_poui_toaster_not_authenticated(self):
        webapp = build_webapp(["Usuário não autenticado"], poui_login=True)
        with mock.patch.object(webapp_internal.time, "sleep", lambda _: None):
            self.assert_login_error(webapp, "Usuário não autenticado")
        self.assertEqual(webapp.element_exists.call_args.kwargs["term"], ".po-datepicker")
        self.assertTrue(webapp.element_exists.call_args.kwargs["twebview"])
        webapp.update_password.assert_not_called()

    def test_login_error_in_browser_alert(self):
        webapp = build_webapp(alert="Senha incorreta")
        self.assert_login_error(webapp, "Senha incorreta")
        webapp.screen_dialog_messages.assert_not_called()

    def test_every_term_is_folded(self):
        for term in WebappInternal.LOGIN_ERROR_TERMS:
            self.assertEqual(term, WebappInternal.fold_text(term))


@mock.patch.object(webapp_internal, "logger", mock.Mock())
class LoginWithoutErrorTests(unittest.TestCase):
    def test_environment_screen_ends_the_check(self):
        webapp = build_webapp(environment_after=2)
        self.assertTrue(webapp.check_login_result())
        self.assertEqual(webapp.update_password.call_count, 2)
        webapp.log_error.assert_not_called()

    def test_poui_parameters_screen_ends_the_check(self):
        webapp = build_webapp(environment_after=1, poui_login=True)
        with mock.patch.object(webapp_internal.time, "sleep", lambda _: None):
            self.assertTrue(webapp.check_login_result())
        webapp.update_password.assert_not_called()

    def test_password_change_dialog_is_left_to_update_password(self):
        webapp = build_webapp(["Alterar Senha Senha expirada, informe uma senha inválida não"], environment_after=1)
        self.assertTrue(webapp.check_login_result())
        webapp.update_password.assert_called_once()
        webapp.log_error.assert_not_called()

    def test_other_dialog_is_only_logged(self):
        webapp = build_webapp(["Aguarde, carregando"], environment_after=3)
        self.assertTrue(webapp.check_login_result())
        webapp.log_error.assert_not_called()

    def test_timeout_returns_false_without_failing(self):
        webapp = build_webapp(["Aguarde"])
        with fake_clock():
            self.assertFalse(webapp.check_login_result(timeout=5))
        webapp.log_error.assert_not_called()


class ScreenDialogMessagesTests(unittest.TestCase):
    def test_page_source_when_javascript_fails(self):
        webapp = WebappInternal.__new__(WebappInternal)
        webapp.driver = None
        long_text = "x" * 300
        webapp.get_current_DOM = mock.Mock(return_value=BeautifulSoup(
            f"<body><wa-message-box><wa-text-view caption='Senha inválida {long_text}'></wa-text-view></wa-message-box></body>",
            "html.parser"))
        with mock.patch.object(webapp_internal, "logger", mock.Mock()):
            messages = webapp.screen_dialog_messages()
        self.assertEqual(len(messages), 1)
        self.assertTrue(messages[0].startswith("Senha inválida"))
        self.assertNotIn("...", messages[0])


if __name__ == "__main__":
    unittest.main()
