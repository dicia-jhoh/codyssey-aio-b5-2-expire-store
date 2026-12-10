"""자료구조 자체의 메모리를 포함하면 사용량이 얼마나 달라지는지 잰다.

``used_memory`` 는 키와 값의 UTF-8 바이트 수만 센다(과제 규칙). 이 도구는 저장소가 실제로
차지하는 크기를 ``sys.getsizeof`` 로 근사하여 더해 본다. 객체 그래프를 따라가 한 번만 센다.

실행: python3 tools/measure_overhead.py → examples/03_overhead.txt
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mini_redis.store import ExpireStore  # noqa: E402


def footprint(obj, seen, depth=0):
    """객체와 그것이 가리키는 것들의 getsizeof 합. 순환과 깊이는 끊는다."""
    if obj is None or isinstance(obj, (int, float, bool, type(None), type)):
        return 0
    if isinstance(obj, str):
        return sys.getsizeof(obj)
    marker = id(obj)
    if marker in seen or depth > 8:
        return 0
    seen.append(marker)
    total = sys.getsizeof(obj)
    slots = getattr(type(obj), "__slots__", None)
    if slots:
        for name in slots:
            total += footprint(getattr(obj, name, None), seen, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            total += footprint(item, seen, depth + 1)
    return total


def measure(count):
    store = ExpireStore()
    for i in range(count):
        store.set(f"k{i:03d}", "v" * 20)
    seen = []
    total = 0
    for name in ("_data", "_lru", "_expires"):
        total += footprint(getattr(store, name), seen)
    # 키·값 문자열은 자료구조 안에서도 세어지므로 한 번만 남긴다.
    return store.used_memory, total


def main():
    lines = ["키 개수   used_memory   자료구조 포함   배수", "-" * 44]
    for count in (10, 100, 1000):
        used, total = measure(count)
        lines.append(f"{count:>6}   {used:>10}   {total:>12}   {total / used:>4.1f}")
    text = "\n".join(lines) + "\n"
    (ROOT / "examples" / "03_overhead.txt").write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
