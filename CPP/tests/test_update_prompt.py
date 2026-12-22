"""RunTeam asks before applying a newer build: Enter = yes, n = skip."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from CPP.manager import cli  # noqa: E402


class UpdatePrompt(unittest.TestCase):
    def run_offer(self, answer, tty=True):
        calls, asked = [], []
        def fake_input(p=""):
            asked.append(p)
            return answer
        with mock.patch("manager.cli.newer_build_available", lambda h: (Path("/x/pkg"), "2.0.0", "1.0.0")), \
                mock.patch("manager.cli._loc", lambda h: "en"), mock.patch("builtins.input", fake_input), \
                mock.patch("sys.stdin.isatty", lambda: tty), mock.patch("manager.cli.main", lambda argv: calls.append(argv) or 0):
            cli._offer_update(Path("/h"))
        return calls, asked

    def test_enter_means_yes(self):
        calls, asked = self.run_offer("")
        self.assertEqual(len(asked), 1)
        self.assertIn("[Y/n]", asked[0])
        self.assertEqual(calls[0][:2], ["update", "dev-factory"])

    def test_yes_updates_and_no_skips(self):
        self.assertEqual(len(self.run_offer("y")[0]), 1)
        self.assertEqual(self.run_offer("n")[0], [])

    def test_without_a_terminal_it_updates_without_asking(self):
        calls, asked = self.run_offer("n", tty=False)
        self.assertEqual(asked, [])
        self.assertEqual(len(calls), 1)


class LanguageFirst(unittest.TestCase):
    def pick(self, answer, cur="vi", tty=True):
        saved, asked = [], []
        def fake_input(p=""):
            asked.append(p)
            return answer
        with mock.patch("manager.cli._loc", lambda h: cur), mock.patch("builtins.input", fake_input), \
                mock.patch("sys.stdin.isatty", lambda: tty), mock.patch("manager.cli.set_locale", lambda h, c: saved.append(c) or True), \
                mock.patch("manager.cli.t", lambda h, k, **kw: k):
            cli._pick_language_for_run(Path("/h"))
        return saved, asked

    def test_enter_keeps_and_a_number_switches(self):
        self.assertEqual(self.pick("")[0], [])
        self.assertEqual(self.pick("3")[0], ["ja"])
        self.assertEqual(self.pick("1")[0], [])          # already vi

    def test_no_terminal_asks_nothing(self):
        self.assertEqual(self.pick("3", tty=False), ([], []))

    def test_run_asks_language_before_the_update(self):
        order = []
        with mock.patch("manager.cli._home", lambda: Path("/h")), mock.patch("manager.cli.check_install_target", lambda h: None), \
                mock.patch("manager.cli.choose_workspace", lambda h: None), \
                mock.patch("manager.cli._pick_language_for_run", lambda h: order.append("lang")), \
                mock.patch("manager.cli._offer_update", lambda h: order.append("update")):
            cli.main(["run", "dev-factory"])        # the start step is cancelled at the folder question: nothing is launched
        self.assertEqual(order[:2], ["lang", "update"])


if __name__ == "__main__":
    unittest.main()
