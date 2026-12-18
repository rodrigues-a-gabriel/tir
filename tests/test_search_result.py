"""
Unit tests for WebappInternal.open_search_result: the "Search results" dialog of the menu search
(routine in more than one place of the menu) is only handled with Program(..., search_result=...).
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

from tir.technologies import webapp_internal  # noqa: E402

WebappInternal = webapp_internal.WebappInternal


def build_webapp(*script_results):
    webapp = WebappInternal.__new__(WebappInternal)
    webapp.config = SimpleNamespace(time_out=30)
    webapp.driver = mock.Mock()
    webapp.driver.execute_script = mock.Mock(side_effect=list(script_results))
    webapp.send_action = mock.Mock()
    webapp.click = mock.Mock()
    webapp.log_error = mock.Mock()
    return webapp


@mock.patch.object(webapp_internal, "logger", mock.Mock())
@mock.patch.object(webapp_internal.time, "sleep", lambda _: None)
class OpenSearchResultTests(unittest.TestCase):
    def test_off_by_default_only_warns(self):
        for value in (False, None, ""):
            with self.subTest(value=value):
                webapp = build_webapp()
                self.assertFalse(webapp.open_search_result("AGRA045", value))
                webapp.driver.execute_script.assert_not_called()
                webapp.send_action.assert_not_called()
                webapp.log_error.assert_not_called()

    def test_true_expands_group_and_opens_first_entry(self):
        webapp = build_webapp(
            {"action": "group", "element": "g", "text": "Produto (2)"},
            {"action": "link", "element": "l", "text": "locais de estoque"},
            None,
        )
        self.assertTrue(webapp.open_search_result("AGRA045", True))
        self.assertEqual(webapp.send_action.call_count, 2)
        self.assertIs(webapp.driver.execute_script.call_args_list[0].args[1], True)
        webapp.log_error.assert_not_called()

    def test_text_is_passed_to_the_script(self):
        webapp = build_webapp({"action": "entry", "element": "e", "text": "Locais de Estoque"}, None)
        self.assertTrue(webapp.open_search_result("AGRA045", "Locais de Estoque"))
        self.assertEqual(webapp.driver.execute_script.call_args_list[0].args[1:], ("Locais de Estoque", False))

    def test_entry_not_found_fails_listing_the_entries(self):
        webapp = build_webapp({"action": "none", "entries": ["Saldo Atual", "Saldos Iniciais"], "links": []})
        self.assertFalse(webapp.open_search_result("Saldo", "Nao Existe"))
        message = webapp.log_error.call_args.args[0]
        self.assertIn("Couldn't find the entry 'Nao Existe'", message)
        self.assertIn("Saldo Atual, Saldos Iniciais", message)
        webapp.send_action.assert_not_called()


if __name__ == "__main__":
    unittest.main()
