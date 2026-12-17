"""
Unit tests for WebappInternal.fill_select_element on the start program/environment screen
(wa-combobox with shadow root).

The combobox autocompletes what is typed with the first option that starts with it: with the
options "env_clone", "env" and "env3", typing "env" leaves "env_clone" in the field, every retry
does the same and the test fails with "Couldn't fill '#selectEnv' element.". When the value is
one of the options, it is chosen in the list instead of typed.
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

WebappInternal = webapp_internal.WebappInternal

COMBO = "<body><wa-combobox id='selectEnv'></wa-combobox></body>"


class FakeCombobox:
    """wa-combobox: options of the inner select and the value of the inner input."""

    def __init__(self, options, value):
        self.options = list(options)
        self.value = value

    def select_index(self, index):
        self.value = self.options[index]

    def type(self, text):
        # Autocomplete: the first option that starts with the typed text.
        self.value = next((o for o in self.options if o.startswith(text)), text)


def build_webapp(combo):
    webapp = WebappInternal.__new__(WebappInternal)
    webapp.config = SimpleNamespace(time_out=2)
    webapp.restart_counter = 0
    webapp.webapp_shadowroot = mock.Mock(return_value=True)
    webapp.get_current_DOM = mock.Mock(side_effect=lambda: BeautifulSoup(COMBO, "html.parser"))
    webapp.soup_to_selenium = mock.Mock(return_value="host")
    webapp.read_select_element_value = mock.Mock(side_effect=lambda element: combo.value)
    webapp.clear_select_element = mock.Mock()
    webapp.set_element_focus = mock.Mock()
    webapp.click = mock.Mock()
    webapp.try_send_keys = mock.Mock(side_effect=lambda element, value, counter: combo.type(value))
    webapp.log_error = mock.Mock()

    def execute_script(script, *args):
        if "selectedIndex" in script and "findIndex" not in script:
            combo.select_index(args[1])
            return None
        return [o.strip() for o in combo.options]

    webapp.driver = SimpleNamespace(execute_script=mock.Mock(side_effect=execute_script))
    return webapp


class FillSelectElementTest(unittest.TestCase):

    def test_option_that_is_prefix_of_another_is_chosen_in_the_list(self):
        combo = FakeCombobox(["env_clone", "env", "env3"], "env_clone")
        webapp = build_webapp(combo)

        webapp.fill_select_element("#selectEnv", "env")

        self.assertEqual(combo.value, "env")
        webapp.try_send_keys.assert_not_called()
        webapp.log_error.assert_not_called()

    def test_value_already_selected_is_kept(self):
        combo = FakeCombobox(["env"], "env")
        webapp = build_webapp(combo)

        webapp.fill_select_element("#selectEnv", "env")

        self.assertEqual(combo.value, "env")
        webapp.try_send_keys.assert_not_called()

    def test_value_not_in_the_list_is_typed(self):
        combo = FakeCombobox([], "")
        webapp = build_webapp(combo)

        webapp.fill_select_element("#selectEnv", "other")

        self.assertEqual(combo.value, "other")
        webapp.try_send_keys.assert_called()


if __name__ == "__main__":
    unittest.main()
