"""examples/ 의 기록을 실제 실행으로 만든다.

한 명령을 REPL 에 보낸 뒤, 기다림이 표시된 자리에서는 실제로 그 초만큼 기다린 다음 다음 명령을 보낸다.
그래서 만료가 「기다린 뒤」의 명령에서 실제로 일어난다.

실행: python3 tools/record_examples.py
"""

import io
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mini_redis.cli import PROMPT  # noqa: E402
from mini_redis.commands import Session  # noqa: E402


def run_steps(steps):
    """``steps`` 는 명령 줄(문자열) 또는 기다릴 초(숫자)다. 프롬프트와 응답을 모아 돌려준다."""
    session = Session()
    lines = []
    for step in steps:
        if not isinstance(step, str):
            time.sleep(step)
            continue
        reply = session.execute(step)
        lines.append(PROMPT + step)
        if reply is not None:
            lines.append(reply)
    return "\n".join(lines) + "\n"


def save(name, text):
    (ROOT / "examples" / name).write_text(text, encoding="utf-8")
    return text


def main():
    limit = save(
        "01_limit_and_oom.txt",
        run_steps(
            [
                "CONFIG SET maxmemory 50",
                "SET session:alice aaaaaaaa",
                "SET session:bob bbbbbbbb",
                "SET session:carol cccccccc",
                "INFO memory",
                "GET session:alice",
                "SET session:dave dddddddd",
                "INFO memory",
                "GET session:bob",
                "GET session:dave",
                "SET big x",
                "DEL big",
                "SET big " + "x" * 80,
                "GET big",
                "INFO memory",
            ]
        ),
    )
    expiry = save(
        "02_expiry.txt",
        run_steps(
            [
                "CONFIG SET maxmemory 0",
                "SET login:alice token-a",
                "EXPIRE login:alice 2",
                "TTL login:alice",
                "GET login:alice",
                2.3,
                "TTL login:alice",
                "GET login:alice",
                "SET login:bob token-b",
                "EXPIRE login:bob 100",
                "TTL login:bob",
                "SET login:bob token-c",
                "TTL login:bob",
                "SET temp v",
                "TTL temp",
                "TTL missing",
                "SET gone v",
                "EXPIRE gone 0",
                "TTL gone",
                "EXPIRE nothere 10",
                "DBSIZE",
                "INFO memory",
            ]
        ),
    )
    both = save(
        "04_evict_then_oom.txt",
        run_steps(
            [
                "CONFIG SET maxmemory 30",
                "SET user:alice aaaa",
                "SET user:bob bbbb",
                "INFO memory",
                "GET user:alice",
                "SET user:carol cccc",
                "INFO memory",
                "SET token abcdefghijklmnopqrstuvwxyz0123456789",
                "INFO memory",
                "GET user:bob",
            ]
        ),
    )
    sys.stdout.write(both.replace(PROMPT, ""))
    sys.stdout.write(limit.replace(PROMPT, ""))
    sys.stdout.write("\n=====\n")
    sys.stdout.write(expiry.replace(PROMPT, ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
