# 확인 기록 — 상한 유지와 만료·비우기 경계 규칙

모든 결과는 `python3 tools/record_examples.py` 와 이 문서의 명령을 **직접 실행**해 받은 표준 출력 원문이다.
원본 파일은 [`examples/`](../examples/) 에 있다.

## 준비물

저장소 폴더에서 명령을 실행한다. `python3` (3.10 이상) 만 있으면 된다.

## 따라 하기

1. `python3 tools/record_examples.py` 를 실행한다. `examples/01_limit_and_oom.txt` 와 `examples/02_expiry.txt` 가 다시 만들어진다.
2. 아래 각 절의 명령을 `python3 main.py` 에서 직접 쳐서 결과가 이 문서와 같은지 확인한다.

## 용어 사전

| 용어 | 뜻 |
|---|---|
| **LRU** | 가장 오래 쓰지 않은 키부터 지우는 비우기 방식 |
| **제거 수** (`evicted_keys`) | 상한을 넘어 지운 키의 누적 개수 |
| **게으른 정리** | 키를 읽으려 할 때 만료 여부를 확인하는 방식 |
| **최소 힙** | 만료 시각이 가장 이른 키가 맨 위에 오는 자료구조 |

## 1. 메모리 상한 유지 확인

`CONFIG SET maxmemory 40` 을 걸고 키와 값 한 쌍이 9바이트인 `k00`~`k11` 열두 개를 차례로 넣었다.

| 넣은 개수 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `used_memory` | 9 | 18 | 27 | 36 | 36 | 36 | 36 | 36 | 36 | 36 | 36 | 36 |

- **사용량이 상한 이하인가**: 네 개째까지 36 까지 오르고, 그 뒤로는 36 에 머문다. 상한 40 을 넘은 적이 없다.
- **제거 수가 실제 제거와 같은가**: 12개 중 남은 것은 `k08`·`k09`·`k10`·`k11` 네 개뿐이다. 지워진 것은 8개이고 `evicted_keys` 도 8이다.
- **무엇부터 지웠나**: 가장 오래 쓰지 않은 키부터다. 넣는 순서대로 `k00`부터 지워져 최근에 넣은 네 개가 남았다.

상한을 낮춰 바꾸면 그 순간 바로 비운다. 원문 결과 = [`examples/01_limit_and_oom.txt`](../examples/01_limit_and_oom.txt).

```text
CONFIG SET maxmemory 50
SET session:alice aaaaaaaa
SET session:bob bbbbbbbb
SET session:carol cccccccc
INFO memory
used_memory:40
maxmemory:50
evicted_keys:1
GET session:alice
(nil)
```

한 쌍(`session:alice` + `aaaaaaaa`)은 21바이트다. 세 쌍은 63바이트라 상한 50 을 넘으므로 가장 오래된 `session:alice` 가 지워졌다.

## 2. 키와 값 한 쌍이 상한보다 클 때

```text
SET big xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
(error) OOM command not allowed when used_memory > 'maxmemory'
GET big
(nil)
```

한 쌍이 상한보다 크면 아예 저장하지 않고 `OOM` 오류를 낸다. 기존 값을 갱신하다 실패하면 **원래 값은 그대로 남는다** (`tests/test_store.py` 의 `test_a_pair_larger_than_the_limit_is_oom_and_changes_nothing`).

## 3. 만료 시간의 세 가지 조회 결과

원문 결과 = [`examples/02_expiry.txt`](../examples/02_expiry.txt).

| 경우 | 명령 | 결과 |
|---|---|---|
| 남은 초 | `TTL login:alice` (만료 2초를 건 직후) | `(integer) 2` |
| 만료 없음 | `TTL temp` | `(integer) -1` |
| 없는 키 | `TTL missing` | `(integer) -2` |

남은 시간은 **올림**한다. 2초를 걸고 0.3초 뒤에는 2, 1.3초 뒤에는 1 이 나온다 (`test_ttl_rounds_up`).

## 4. 만료 시간이 지난 키

```text
EXPIRE login:alice 2
(integer) 1
GET login:alice
"token-a"
(2.3초 기다린 뒤)
TTL login:alice
(integer) -2
GET login:alice
(nil)
```

만료된 키는 없는 키와 똑같이 취급된다.

## 5. 값을 덮어쓰면 만료 시간이 풀린다

```text
SET login:bob token-b
EXPIRE login:bob 100
(integer) 1
TTL login:bob
(integer) 100
SET login:bob token-c
TTL login:bob
(integer) -1
```

## 6. `EXPIRE` 의 경계

| 경우 | 결과 | 원문 |
|---|---|---|
| 키가 있고 0 이하의 초를 줬다 | 키를 지우고 `(integer) 1` | `EXPIRE gone 0` → `(integer) 1`, 그 뒤 `TTL gone` → `(integer) -2` |
| 키가 없다 | `(integer) 0` | `EXPIRE nothere 10` → `(integer) 0` |
| 초가 정수가 아니다 | `(error) ERR value is not an integer or out of range` | `tests/test_cli.py` |

## 7. 만료된 키를 정리하는 방식과 그 이유

**방식** — 직접 만든 최소 힙에 「만료 시각, 키」를 넣는다. **모든 명령을 실행하기 전에** 힙 맨 위를 보고, 지나간 것이 있으면 그것부터 지운다(`ExpireStore.expire_first`).

**힙 맨 위 확인 위에 더한 규칙** — 힙에는 「(만료 시각, 키)」가 들어 있다. 키의 만료를 바꾸거나 지우면 그 키의 **옛 정보가 힙에 남을 수 있다**. 그래서 두 가지를 함께 한다.

1. **키를 덮어쓰거나 만료를 다시 걸 때는 옛 정보를 힙에서 바로 뺀다** (`ExpireStore._clear_expiry`). 항목이 자기 힙 노드를 가리키고 있으므로 `MinHeap.remove` 로 O(log n) 에 지울 수 있다.
2. **힙에서 꺼낼 때 그 정보가 아직 이 키의 것인지 확인한다.** 1번으로도 다 지워지지 않는 경우가 하나 있다. 바로 그 키의 만료 시각이 이미 지났어서 다음 명령 앞에 정리되어야 하는 경우다.

```python
entry = self._data.get(top.value)
if entry is None or entry.heap_node is not top:
    continue
```

**이 확인이 필요한 이유** — 옛 정보를 전부 제때 지우지 못하는 경우를 막는다. 예를 들어 `EXPIRE k 1` 뒤에 `EXPIRE k 100` 을 하면 1번 규칙으로 옛 정보는 지워진다. 그러나 확인이 없다면, 어딘가에 남은 옛 정보 때문에 아직 99초 남은 키를 잃는 버그를 알아채지 못한다 (`test_setting_expiry_twice_keeps_the_latest` 가 이것을 지킨다).

> **왜 명령마다 힙을 확인하는 방식을 골랐나** — 게으른 정리만 쓰면 아무도 읽지 않는 키가 메모리에 계속 남는다. 주기적 정리는 명령이 없을 때 돌아갈 것이 없어서 명령행 프로그램에는 맞지 않는다. 명령마다 힙 맨 위를 보면 지낸 것이 없을 때는 O(1) 이고, 어떤 명령이든 만료된 키를 만나기 전에 정리된다.

**선택한 정리 시점과 이유**

| 방법 | 어떻게 | 이 저장소의 선택 |
|---|---|---|
| 게으른 정리(lazy) | 그 키를 **읽으려 할 때** 만료 여부를 보고 지운다 | 혼자 쓰지 않았다. 아무도 읽지 않는 키는 메모리에 계속 남는다 |
| 주기적 정리 | 백그라운드가 정기적으로 훑는다 | 쓰지 않았다. 명령행 프로그램이라 명령이 없을 때는 돌아갈 것이 없다 |
| **명령마다 힙 확인** | **모든 명령 앞에 힙 맨 위를 보고 지나간 것을 지운다** | **이것을 골랐다.** 힙 맨 위만 보면 되므로 지낸 것이 없을 때는 O(1) 이다. 그리고 어떤 명령이든 만료된 키를 보기 전에 정리된다 |

## 8. 자료구조 모듈을 고쳤는가

고치지 않았다. B5-1 의 `HashMap`·`DoublyLinkedList`·`MinHeap` 을 그대로 썼다.
