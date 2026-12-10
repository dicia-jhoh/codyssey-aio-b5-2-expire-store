"""금지 자료형 검사기 — 과제 제약 「dict, set, collections 사용 금지」를 기계로 확인한다.

파이썬 소스를 실행하지 않고 AST(문법 트리)로만 훑는다. 그래서 문자열·주석 속 단어에는
걸리지 않고, 실제로 코드가 그 자료형을 만들거나 부르는 자리만 잡는다.

잡는 것
    * ``{}``·``{"a": 1}`` 사전 리터럴, ``{1, 2}`` 집합 리터럴, 사전·집합 컴프리헨션
    * 이름 ``dict``·``set``·``frozenset``·``defaultdict``·``OrderedDict``·``Counter``·``deque``·
      ``ChainMap`` 과 내장 ``hash``·``vars``·``globals``·``locals``
    * ``import collections``·``heapq``·``bisect`` (힙·정렬 삽입도 직접 구현했음을 보이려고 함께 막는다),
      ``builtins``(``builtins.dict``·별칭 import 우회 방지)
    * ``**kwargs`` 받기·``f(**d)`` 펼치기(둘 다 사전을 만든다), ``.__dict__``·``.environ`` 접근

사용법(저장소 루트에서)::

    python3 tools/check_no_builtin_collections.py          # 기본: mini_redis/ main.py tests/ tools/
    python3 tools/check_no_builtin_collections.py 파일.py   # 특정 파일만

위반이 0건이면 종료 코드 0, 하나라도 있으면 1, 없는 경로를 주면 2.

이름 검사는 일부러 **철자 기준**이다. ``hash = ...`` 처럼 내장을 가리는 변수 이름도 잡는다 —
내장 사용을 놓치는 것보다 변수 이름 하나를 바꾸는 쪽이 싸다.
"""

import ast
import os
import sys

FORBIDDEN_NAMES = (
    "dict",
    "set",
    "frozenset",
    "defaultdict",
    "OrderedDict",
    "Counter",
    "deque",
    "ChainMap",
    "hash",
    "vars",
    "globals",
    "locals",
    "__builtins__",
)
# builtins 를 import 하면 builtins.dict / from builtins import dict as d 로 이름 검사를 우회할 수 있어
# 모듈째 막는다(OCR 지적 재현 후 반영).
FORBIDDEN_MODULES = ("collections", "heapq", "bisect", "builtins")
FORBIDDEN_ATTRS = ("__dict__", "environ")
DEFAULT_TARGETS = ("mini_redis", "main.py", "tests", "tools")


def find_violations(source, filename="<string>"):
    """소스 문자열 → [(줄 번호, 설명), ...]. 빈 list 면 깨끗하다."""
    tree = ast.parse(source, filename=filename)
    found = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Dict):
            found.append((line, "dict 리터럴 {}"))
        elif isinstance(node, ast.Set):
            found.append((line, "set 리터럴 {a, b}"))
        elif isinstance(node, ast.DictComp):
            found.append((line, "dict 컴프리헨션"))
        elif isinstance(node, ast.SetComp):
            found.append((line, "set 컴프리헨션"))
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            found.append((line, "이름 " + node.id))
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            found.append((line, "속성 ." + node.attr))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_MODULES:
                    found.append((line, "import " + alias.name))
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in FORBIDDEN_MODULES:
                found.append((line, "from " + str(node.module) + " import"))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            if node.args.kwarg is not None:
                found.append((line, "**" + node.args.kwarg.arg + " 매개변수"))
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg is None:
                    found.append((line, "**펼치기 호출"))
    found.sort()
    return found


def iter_py_files(targets):
    for target in targets:
        if os.path.isfile(target):
            yield target
            continue
        for dirpath, dirnames, filenames in os.walk(target):
            dirnames[:] = sorted(d for d in dirnames if d not in ("__pycache__", ".venv"))
            for name in sorted(filenames):
                if name.endswith(".py"):
                    yield os.path.join(dirpath, name)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    targets = args if args else [t for t in DEFAULT_TARGETS if os.path.exists(t)]
    for target in targets:
        if not os.path.exists(target):  # 오타 난 경로가 "0개 검사, 위반 0건" 으로 통과하지 않게
            print("경로 없음: " + target)
            return 2
    total = 0
    files = 0
    for path in iter_py_files(targets):
        files += 1
        with open(path, encoding="utf-8") as fh:
            violations = find_violations(fh.read(), path)
        for line, what in violations:
            print(path + ":" + str(line) + ": " + what)
        total += len(violations)
    print("검사한 파일 " + str(files) + "개, 위반 " + str(total) + "건")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
