"""
Switch da Nova Home na tela de parâmetros (login PO UI, 12.1.2610+): is_new_home lê o
aria-checked e set_new_home_switch deixa o switch como o NewHome do config.json.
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


def switch(checked):
    html = (f'<div class="session-new-home-switch"><po-switch><div role="switch" '
            f'class="po-switch-container" aria-checked="{checked}"></div></po-switch></div>')
    return BeautifulSoup(html, "html.parser").select_one("[role=switch]")


def build(states, new_home=True, poui_login=True):
    """states: aria-checked de cada leitura (None = tela sem o switch)."""
    webapp = WebappInternal.__new__(WebappInternal)
    webapp.config = SimpleNamespace(poui_login=poui_login, new_home=new_home)
    webapp.web_scrap = mock.Mock(side_effect=[[switch(s)] if s is not None else [] for s in states])
    webapp.soup_to_selenium = mock.Mock(return_value="element")
    webapp.switch_to_iframe = mock.Mock()
    webapp.click = mock.Mock()
    return webapp


@mock.patch.object(webapp_internal, "logger", mock.Mock())
@mock.patch.object(webapp_internal.time, "sleep", lambda _: None)
class NewHomeSwitchTests(unittest.TestCase):
    def test_is_new_home_reads_aria_checked(self):
        self.assertTrue(build(["true"]).is_new_home())
        self.assertFalse(build(["false"]).is_new_home())
        self.assertIsNone(build([None]).is_new_home())

    def test_looks_in_the_po_ui_page(self):
        webapp = build(["true"])
        webapp.is_new_home()
        webapp.web_scrap.assert_called_once_with(
            term=".session-new-home-switch [role=switch]",
            scrap_type=webapp_internal.enum.ScrapType.CSS_SELECTOR, main_container="body", twebview=True)

    def test_without_po_ui_login_there_is_no_switch(self):
        webapp = build([], poui_login=False)
        self.assertIsNone(webapp.is_new_home())
        webapp.web_scrap.assert_not_called()

    def test_already_as_config_does_not_click(self):
        for state, new_home in (("true", True), ("false", False)):
            with self.subTest(state=state):
                webapp = build([state], new_home=new_home)
                webapp.set_new_home_switch()
                webapp.click.assert_not_called()

    def test_off_with_new_home_turns_it_on(self):
        webapp = build(["false", "false", "true"], new_home=True)
        webapp.set_new_home_switch()
        webapp.click.assert_called_once_with("element")
        webapp.switch_to_iframe.assert_called_once()

    def test_on_without_new_home_turns_it_off(self):
        webapp = build(["true", "true", "false"], new_home=False)
        webapp.set_new_home_switch()
        webapp.click.assert_called_once_with("element")

    def test_screen_without_switch_does_nothing(self):
        webapp = build([None], new_home=True)
        webapp.set_new_home_switch()
        webapp.click.assert_not_called()

    def test_switch_that_does_not_change_only_warns(self):
        clock = iter(range(0, 1000))
        webapp = build(["false"] * 20, new_home=True)
        with mock.patch.object(webapp_internal.time, "time", lambda: next(clock)):
            webapp.set_new_home_switch(timeout=3)
        webapp.click.assert_called_once()
        webapp_internal.logger().warning.assert_called()


if __name__ == "__main__":
    unittest.main()
