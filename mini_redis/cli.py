"""REPL(Read-Eval-Print Loop) — ``mini-redis>`` 프롬프트를 띄우고 한 줄씩 읽어 실행한다.

* ``exit`` 또는 ``quit``(대소문자 무관), ``Ctrl+D``(입력 끝), ``Ctrl+C`` 로 끝난다.
* 키보드가 아니라 파일·파이프로 명령을 넣으면(``python3 main.py < 명령.txt``) 화면에 친 글자가
  보이지 않으므로, 프롬프트 뒤에 읽은 줄을 대신 찍어 준다. 그래서 출력이 손으로 친 화면과 같아진다.
"""

import sys

from mini_redis.commands import Session

PROMPT = "mini-redis> "
EXIT_WORDS = ("exit", "quit")


def _is_tty(stream):
    try:
        return stream.isatty()
    except (AttributeError, ValueError):
        return False


def repl(session, stdin, stdout, echo):
    """``stdin`` 이 끝나거나 exit/quit 이 올 때까지 명령을 실행한다. 종료 코드 0 을 돌려준다."""
    while True:
        stdout.write(PROMPT)
        stdout.flush()
        line = stdin.readline()
        if line == "":  # EOF(Ctrl+D 또는 파일 끝)
            stdout.write("\n")
            return 0
        line = line.rstrip("\r\n")
        if echo:
            stdout.write(line + "\n")
        if line.strip().lower() in EXIT_WORDS:
            return 0
        reply = session.execute(line)
        if reply is not None:
            stdout.write(reply + "\n")


def _interactive_repl(session):
    """터미널에서 직접 칠 때: ``input()`` 으로 읽어 방향키·히스토리가 되게 한다."""
    try:
        import readline  # noqa: F401  (있으면 ↑↓ 히스토리. Windows 에는 없어도 된다)
    except ImportError:
        pass
    while True:
        try:
            line = input(PROMPT)
        except EOFError:
            print()
            return 0
        if line.strip().lower() in EXIT_WORDS:
            return 0
        reply = session.execute(line)
        if reply is not None:
            print(reply)


def main():
    """프로그램 진입점. 종료 코드를 돌려준다(``sys.exit`` 는 부르는 쪽이 한다)."""
    session = Session()
    try:
        if _is_tty(sys.stdin) and _is_tty(sys.stdout):
            return _interactive_repl(session)
        return repl(session, sys.stdin, sys.stdout, echo=not _is_tty(sys.stdin))
    except KeyboardInterrupt:
        print()
        return 0
