import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from security.login_limit import LoginLimit, login_host


class LoginTests(unittest.TestCase):
    def test_sources(self):
        cf = "104.16.0.1"
        user = "192.0.2.1"
        self.assertEqual(login_host(cf, [user], True), user)
        self.assertEqual(login_host(cf, [user], False), cf)
        self.assertEqual(login_host(user, [cf], True), user)
        self.assertEqual(login_host("2606:4700::1", ["2001:db8::01"], True), "2001:db8::1")
        for values in ([], ["invalid"], [user, user]):
            self.assertEqual(login_host(cf, values, True), cf)

    @patch("security.login_limit.monotonic", return_value=0)
    def test_window(self, clock):
        limit = LoginLimit()
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(limit.reserve, ["a"] * 20))
        self.assertEqual(replies.count((None, 300)), 15)
        self.assertEqual(limit.reserve("b")[1], 0)
        limit.release("a", next(t for t, _ in replies if t))
        self.assertEqual(limit.reserve("a")[1], 0)
        clock.return_value = 299.5
        self.assertEqual(limit.reserve("a")[1], 1)
        clock.return_value = 300
        self.assertEqual(limit.reserve("a")[1], 0)
