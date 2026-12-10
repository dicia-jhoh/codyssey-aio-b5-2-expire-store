"""명령 한 줄과 응답 글자 — 과제 원문에 적힌 형식 그대로인지 본다."""

import io
import unittest

from mini_redis.cli import repl
from mini_redis.commands import Session


def run(lines):
    out = io.StringIO()
    repl(Session(), io.StringIO(lines), out, echo=True)
    return out.getvalue()


class ReplyFormatTest(unittest.TestCase):
    def test_replies_match_the_assignment_wording(self):
        out = run(
            "CONFIG SET maxmemory 0\n"
            "SET k v\n"
            "GET k\n"
            "GET missing\n"
            "EXPIRE k 10\n"
            "TTL k\n"
            "DEL k\n"
            "exit\n"
        )
        for reply in ("OK", '"v"', "(nil)", "(integer) 1", "(integer) 10"):
            self.assertIn(f"\n{reply}\n", out)

    def test_ttl_without_expiry_and_for_a_missing_key(self):
        out = run("SET k v\nTTL k\nTTL missing\nexit\n")
        self.assertIn("\n(integer) -1\n", out)
        self.assertIn("\n(integer) -2\n", out)

    def test_bad_maxmemory_is_the_assignment_error(self):
        out = run("CONFIG SET maxmemory x\nCONFIG SET maxmemory -5\nexit\n")
        self.assertEqual(out.count("(error) ERR value is not an integer or out of range"), 2)

    def test_bad_expire_seconds_is_the_assignment_error(self):
        out = run("SET k v\nEXPIRE k x\nexit\n")
        self.assertIn("(error) ERR value is not an integer or out of range", out)

    def test_oom_message_and_the_old_value_survives(self):
        out = run("CONFIG SET maxmemory 4\nSET k v\nSET k toolong\nGET k\nexit\n")
        self.assertIn("(error) OOM command not allowed when used_memory > 'maxmemory'", out)
        self.assertIn('\n"v"\n', out)

    def test_info_memory_lists_the_three_fields(self):
        out = run("SET a 12345\nSET b 12345\nINFO memory\nexit\n")
        self.assertIn("used_memory:12", out)
        self.assertIn("maxmemory:0", out)
        self.assertIn("evicted_keys:0", out)

    def test_an_unknown_command_is_an_error(self):
        out = run("PUSH a b\nexit\n")
        self.assertIn("(error) ERR unknown command 'push'", out)


if __name__ == "__main__":
    unittest.main()
