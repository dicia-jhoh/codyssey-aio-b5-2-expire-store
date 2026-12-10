"""명령 해석 — 한 줄을 받아 ``ExpireStore`` 명령으로 바꾸고 응답 글자를 만든다.

응답 형식 (과제 원문):
    * 값       ``(nil)`` 또는 따옴표로 싼 값
    * 정수     ``(integer) 1``
    * 성공     ``OK``
    * 오류     ``(error) <message>``
"""

from .store import ExpireStore, StoreError

NOT_INTEGER = "ERR value is not an integer or out of range"


def _quoted(value):
    return '"' + value + '"'


def _parse_int(text):
    """십진 정수만 받는다. 그 밖에는 ``None``."""
    stripped = text.strip()
    if stripped == "" or not stripped.lstrip("+-").isdigit():
        return None
    return int(stripped)


class Session:
    def __init__(self, store=None):
        self.store = store if store is not None else ExpireStore()

    def execute(self, line):
        words = line.strip().split()
        if not words:
            return None
        name = words[0].upper()
        args = words[1:]
        try:
            return self._run(name, args)
        except (StoreError, AttributeError) as error:
            return f"(error) {error}"

    def _run(self, name, args):
        store = self.store
        if name == "CONFIG" and len(args) == 3 and args[0].upper() == "SET" and args[1].lower() == "maxmemory":
            value = _parse_int(args[2])
            if value is None:
                return f"(error) {NOT_INTEGER}"
            return store.set_maxmemory(value)
        if name == "INFO" and len(args) == 1 and args[0].lower() == "memory":
            return (
                "# Memory\r\n"
                f"used_memory:{store.used_memory}\r\n"
                f"maxmemory:{store.maxmemory}\r\n"
                f"evicted_keys:{store.evicted_keys}"
            )
        if name == "SET" and len(args) == 2:
            return store.set(args[0], args[1])
        if name == "GET" and len(args) == 1:
            # 값 반환 뒤에 사용 순서를 갱신한다 (과제 경계 규칙표의 순서).
            value = store.get(args[0])
            reply = "(nil)" if value is None else _quoted(value)
            store.touch(args[0])
            return reply
        if name == "DEL" and len(args) >= 1:
            removed = 0
            for key in args:
                removed += store.delete(key)
            return f"(integer) {removed}"
        if name == "EXPIRE" and len(args) == 2:
            seconds = _parse_int(args[1])
            if seconds is None:
                return f"(error) {NOT_INTEGER}"
            return f"(integer) {store.expire(args[0], seconds)}"
        if name == "TTL" and len(args) == 1:
            return f"(integer) {store.ttl(args[0])}"
        if name == "DBSIZE":
            store.expire_first()
            return f"(integer) {store.size()}"
        return f"(error) ERR unknown command '{name.lower()}'"
