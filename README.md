# 만료 시간과 메모리 상한을 가진 키·값 저장소

B5-1 에서 만든 Mini Redis 의 자료구조(해시맵·이중 연결 리스트·최소 힙)에 두 기능을 더한다.

- **메모리 상한**: `CONFIG SET maxmemory` 로 상한을 정하고, 넘으면 가장 오래 쓰지 않은 키부터 지운다.
- **만료 시간**: `EXPIRE`·`TTL` 로 키마다 유효 기간을 둔다. 직접 만든 최소 힙이 만료 시각을 관리한다.

실행: `python3 main.py`

## 준비물

| 필요한 것 | 확인하는 법 | 없으면 |
|---|---|---|
| Python 3.10 이상 | `python3 --version` | python.org 에서 설치한다 |
| 터미널 | 이 문서의 명령을 그대로 칠 수 있다 | — |

설치할 패키지는 없다. 표준 라이브러리만 쓴다. 이 저장소 폴더에서 명령을 실행한다.

## 따라 하기

저장소 폴더에서 `python3 main.py` 를 치면 `mini-redis> ` 프롬프트가 뜬다. 아래 순서로 쳐 본다. 출력은 그대로 적은 실제 결과다.

1. **상한을 건다.**

   ```text
   mini-redis> CONFIG SET maxmemory 30
   OK
   ```


2. **키 두 개를 넣고 사용량을 본다.** 키와 값을 합쳐 한 쌍이 13바이트다.

   ```text
   mini-redis> SET user:alice aaaa
   OK
   mini-redis> SET user:bob bbbb
   OK
   mini-redis> INFO memory
   # Memory
   used_memory:26
   maxmemory:30
   evicted_keys:0
   ```


3. **alice 를 읽는다.** 읽은 키는 가장 최근에 쓴 것이 된다.

   ```text
   mini-redis> GET user:alice
   "aaaa"
   ```


4. **세 번째 키를 넣는다.** 세 쌍은 39바이트라 상한 30 을 넘는다. 가장 오래 쓰지 않은 `user:bob` 이 지워진다.

   ```text
   mini-redis> SET user:carol cccc
   OK
   mini-redis> INFO memory
   # Memory
   used_memory:28
   maxmemory:30
   evicted_keys:1
   mini-redis> GET user:alice
   "aaaa"
   mini-redis> GET user:carol
   "cccc"
   ```


5. **상한보다 큰 한 쌍은 거절된다.**

   ```text
   mini-redis> SET token abcdefghijklmnopqrstuvwxyz0123456789
   (error) OOM command not allowed when used_memory > 'maxmemory'
   ```


6. **만료 시간을 걸었다가 덮어쓴다.** 덮어쓰면 만료 시간이 풀린다.

   ```text
   mini-redis> EXPIRE user:carol 60
   (integer) 1
   mini-redis> TTL user:carol
   (integer) 60
   mini-redis> SET user:carol dddd
   OK
   mini-redis> TTL user:carol
   (integer) -1
   ```


7. **끝낸다.** `exit` 를 친다.

## 만든 것과 그 결과

| 과제 요구 | 어디에 | 실제 결과 |
|---|---|---|
| 상한·사용량·제거 수 조회 | `INFO memory` | [`examples/01_limit_and_oom.txt`](examples/01_limit_and_oom.txt) |
| 상한 초과 시 제거된 키와 유지된 키 | LRU 비우기 | 같은 파일. `session:alice` 가 지워지고 나머지가 남는다 |
| 제거 수 증가와 OOM 을 한 기록에서 | [`examples/04_evict_then_oom.txt`](examples/04_evict_then_oom.txt) | `evicted_keys` 가 0→1 로 늘고 바로 뒤에 `OOM` 이 나온다 |
| 한 쌍이 상한보다 클 때의 `OOM` | `ExpireStore._fit` | 같은 파일 |
| `TTL` 의 세 가지 값 | `ExpireStore.ttl` | [`examples/02_expiry.txt`](examples/02_expiry.txt) |
| 상한 유지 확인 기록 | [`docs/verification.md`](docs/verification.md) §1 | 12개를 넣는 동안 사용량 36 이하, 제거 8개와 `evicted_keys` 8 이 일치 |
| 만료·비우기 경계 규칙 확인 기록 | [`docs/verification.md`](docs/verification.md) §3~§7 | |
| 상한을 절반으로 낮췄을 때 | [`docs/verification.md`](docs/verification.md) §8 | 상한 40→20 에서 `k1`·`k2` 가 지워지고 최근에 쓴 `k0`·`k3` 이 남는다 |
| 상한을 올리고 내리는 장단 | [`docs/verification.md`](docs/verification.md) §9 | |
| 자료구조의 메모리까지 포함한 비교 | [`docs/verification.md`](docs/verification.md) §10 · [`examples/03_overhead.txt`](examples/03_overhead.txt) | 실제 메모리는 `used_memory` 의 약 25배 |

## 명령

| 명령 | 하는 일 | 응답 |
|---|---|---|
| `CONFIG SET maxmemory <bytes>` | 메모리 상한. `0` 은 무제한 | `OK` |
| `INFO memory` | 사용량·상한·제거 수 | `used_memory`·`maxmemory`·`evicted_keys` |
| `SET key value` | 저장. 있던 키면 덮어쓰고 **만료 시간을 지운다** | `OK` |
| `GET key` | 읽고 사용 순서를 최근으로 올린다 | 값, 또는 `(nil)` |

`GET` 은 과제의 경계 규칙표대로 「만료 확인 → 값 반환 → 사용 순서 갱신」 순서로 동작한다. 값을 읽는 일(`ExpireStore.get`)과 순서를 올리는 일(`ExpireStore.touch`)이 나눠져 있고, 명령 해석기가 값을 만든 뒤에 순서를 올린다.
| `DEL key [key ...]` | 지운다 | `(integer) <지운 개수>` |
| `EXPIRE key seconds` | 만료 시간을 건다. `0` 이하이면 바로 지운다 | `(integer) 1` 또는 `(integer) 0` |
| `TTL key` | 남은 초(올림) | 초, `-1`(만료 없음), `-2`(없는 키) |
| `DBSIZE` | 저장된 키 수 | `(integer) <개수>` |

## 어떻게 동작하나

### 1. 메모리 사용량

키와 값을 UTF-8 로 인코딩한 바이트 수를 더한다. 자료구조 자체의 메모리는 세지 않는다.

```python
def encoded_size(key, value):
    return len(key.encode("utf-8")) + len(value.encode("utf-8"))
```

### 2. 사용 순서 갱신을 O(1) 으로

해시맵이 키에서 항목을 찾고, 항목이 이중 연결 리스트의 노드를 가리킨다. 그래서 어떤 키든 리스트를 훑지 않고 맨 앞으로 옮긴다.

```text
HashMap            Entry                DoublyLinkedList
"k" ───────▶ key, value, lru_node ──▶  [노드 k] ◀──▶ [노드 a] ◀──▶ ...
                    │
                    └── heap_node ──▶  MinHeap (만료 시각이 이른 순서)
```

| 하는 일 | 해시맵 | 리스트 | 힙 |
|---|---|---|---|
| `SET` 새 키 | 넣기 O(1) | 맨 앞에 넣기 O(1) | — |
| `SET` 덮어쓰기 | 찾기 O(1) | 맨 앞으로 O(1) | 옛 만료 정보 지우기 O(log n) |
| `GET` | 찾기 O(1) | 맨 앞으로 O(1). 값 반환 **뒤에** 올린다 | — |
| 상한 초과로 지우기 | 지우기 O(1) | 맨 뒤 지우기 O(1) | — |
| 만료 정리 | 지우기 O(1) | 노드 지우기 O(1) | 맨 위 꺼내기 O(log n) |

### 3. 상한을 넘었을 때

1. `SET` 이 새 값을 넣기 전에 **한 쌍이 상한보다 큰지** 본다. 크면 `OOM` 오류를 내고 아무 것도 바꾸지 않는다.
2. 넣은 뒤 사용량이 상한보다 크면, 리스트의 **맨 뒤**(가장 오래 쓰지 않은 키)부터 지운다. 상한 이하가 될 때까지 반복한다.
3. 이렇게 지운 개수를 `evicted_keys` 에 더한다. 만료나 `DEL` 로 지운 것은 세지 않는다.

### 4. 만료 시간

- `EXPIRE` 는 `time.monotonic() + seconds` 를 만료 시각으로 힙에 넣는다.
- **모든 명령 앞에** 힙 맨 위를 보고, 지나간 것이 있으면 지운다.
- 옛 만료 정보로 다른 키를 잘못 지우지 않게 힙에서 꺼낼 때 그 정보가 아직 이 키의 것인지 확인한다. 자세한 까닭은 [`docs/verification.md`](docs/verification.md) §7 이다.

### 5. 명령어별 경계 규칙

| 상황 | 사용 순서를 최근으로 올리나 | 결과 |
|---|---|---|
| `GET` 키가 있음 | 올린다. **값을 돌려준 뒤에** 올린다 | 값 |
| `GET` 만료·없음 | — | `(nil)` |
| `SET` 새 키 | 맨 앞에 넣는다 | `OK` |
| `SET` 덮어쓰기 | 올린다. 만료 시간을 지운다 | `OK` |
| `SET` 한 쌍이 상한보다 큼 | 올리지 않는다 | `(error) OOM …`. 원래 값은 그대로 |
| `EXPIRE` 키가 있음 | 올리지 않는다 | `(integer) 1` |
| `EXPIRE` 키가 없음 | — | `(integer) 0` |
| `EXPIRE` 0 이하 | 키를 지운다 | `(integer) 1` |
| `TTL` | 올리지 않는다 | 초, `-1`, `-2` |
| `DEL` | 지운다 | `(integer) 1` 또는 `(integer) 0` |

## 제약

- Python 3.10 이상, 표준 라이브러리만 쓴다.
- `dict`·`set`·`collections`·내장 `hash()` 를 쓰지 않는다. `python3 tools/check_no_builtin_collections.py` 가 지킨다.
- 새 진입점은 만들지 않았다. `main.py` 하나다.

## 테스트

```bash
python3 -m unittest discover -s tests      # 자료구조·저장소·명령
python3 tools/check_no_builtin_collections.py
python3 tools/record_examples.py           # examples/ 의 기록을 다시 만든다
python3 tools/measure_overhead.py          # 자료구조의 메모리 비교를 다시 잰다
```

> **왜 해시맵과 이중 연결 리스트를 함께 쓰나** — 사용 순서를 「가장 오래 쓰지 않은 것부터 지우기」에 쓰려면 두 일이 모두 빨라야 한다. 어떤 키든 바로 찾는 일과, 그 키를 목록의 맨 앞으로 옮기는 일이다. 해시맵만 쓰면 순서를 알 수 없고, 연결 리스트만 쓰면 키를 찾는 데 목록을 훑어야 한다. 항목이 리스트의 노드를 가리키게 하면 두 일이 모두 O(1) 이 된다.

> **왜 만료 시간에 최소 힙인가** — 다음에 지나갈 키는 만료 시각이 가장 이른 키다. 최소 힙은 그 키를 맨 위에 둔다. 그래서 매번 전체를 훑지 않고 맨 위만 보면 된다. 지난 것이 없을 때의 비용은 O(1) 이다.

## 용어 사전

| 용어 | 뜻 |
|---|---|
| **메모리 상한** (`maxmemory`) | 저장소가 쓸 수 있는 최대 바이트 수. `0` 은 제한이 없다 |
| **사용량** (`used_memory`) | 지금 저장된 키와 값을 UTF-8 로 인코딩했을 때의 바이트 수의 합 |
| **제거 수** (`evicted_keys`) | 상한을 넘어서 지운 키의 누적 개수. 만료나 `DEL` 로 지운 것은 세지 않는다 |
| **LRU** (Least Recently Used) | 가장 오래 쓰지 않은 것부터 지우는 방식. 이 저장소의 비우기 규칙이다 |
| **해시맵** | 키로 값을 O(1) 에 찾는 자료구조 |
| **이중 연결 리스트** | 앞뒤로 이어진 목록. 노드를 알면 그 노드를 O(1) 에 빼거나 옮긴다 |
| **최소 힙** | 가장 작은 값이 맨 위에 오는 나무. 넣기와 꺼내기가 O(log n) 이다 |
| **만료 시간** (`TTL`) | 키가 살아 있는 초 수. 시간이 지나면 키는 없는 것이 된다 |
| **올림** (`ceil`) | 남은 시간이 1.2초이면 2 로 세는 방식. 과제가 요구한 계산법이다 |
| **OOM** (Out Of Memory) | 한 쌍이 상한보다 커서 저장할 수 없을 때 나는 오류 |

## 파일 구성

```text
main.py                      진입점 (python3 main.py)
mini_redis/
  cli.py                     REPL
  commands.py                명령 해석과 응답 형식
  store.py                   만료 시간과 메모리 상한을 가진 저장소
  hash_map.py                B5-1 의 해시맵
  doubly_linked_list.py      B5-1 의 이중 연결 리스트
  min_heap.py                B5-1 의 최소 힙
tests/                       unittest
tools/                       금지 자료형 검사, 기록 도구
examples/                    실행 결과 원문
docs/verification.md         상한 유지와 경계 규칙 확인 기록
```
