"""만료 시간과 메모리 상한을 가진 키·값 저장소.

B5-1 에서 직접 만든 자료구조를 그대로 쓴다.

    * ``HashMap``           키 → 항목
    * ``DoublyLinkedList``  사용 순서 (맨 앞 = 가장 최근에 씀, 맨 뒤 = 가장 오래전에 씀)
    * ``MinHeap``           만료 시각이 이른 순서

경계 규칙 (과제 원문):
    * 만료된 키는 없는 키와 같다.
    * 기존 키의 값을 덮어쓰면 만료 시간이 풀린다.
    * 키와 값 한 쌍이 상한보다 크면 OOM 오류. 갱신에 실패하면 원래 값은 그대로 남는다.
    * 만료로 지운 키는 evicted_keys 에 세지 않는다.
"""

import math
import time

from .doubly_linked_list import DoublyLinkedList
from .hash_map import HashMap
from .min_heap import MinHeap

INITIAL_HEAP_CAPACITY = 64
OOM_MESSAGE = "OOM command not allowed when used_memory > 'maxmemory'"


class StoreError(Exception):
    """명령 한 건이 실패했다. ``message`` 는 그대로 클라이언트에게 나간다."""


class Entry:
    """키 하나의 기록. 사용 순서 노드와 힙 노드를 함께 가리킨다."""

    __slots__ = ("key", "value", "lru_node", "heap_node")

    def __init__(self, key, value, lru_node):
        self.key = key
        self.value = value
        self.lru_node = lru_node
        self.heap_node = None


def encoded_size(key, value):
    """키와 값을 UTF-8 로 인코딩했을 때의 바이트 수."""
    return len(key.encode("utf-8")) + len(value.encode("utf-8"))


class ExpireStore:
    def __init__(self):
        self._data = HashMap()
        self._lru = DoublyLinkedList()
        self._expires = MinHeap(capacity=INITIAL_HEAP_CAPACITY)
        self._maxmemory = 0
        self._used_memory = 0
        self._evicted_keys = 0

    @property
    def maxmemory(self):
        return self._maxmemory

    @property
    def used_memory(self):
        return self._used_memory

    @property
    def evicted_keys(self):
        return self._evicted_keys

    def size(self):
        return len(self._data)

    # ── 내부 ────────────────────────────────────────────────────
    def _remove(self, entry, expired):
        """표·사용 순서·힙에서 한 항목을 함께 지운다."""
        self._data.remove(entry.key)
        self._lru.remove_node(entry.lru_node)
        if entry.heap_node is not None:
            self._expires.remove(entry.heap_node)
        self._used_memory -= encoded_size(entry.key, entry.value)
        if not expired:
            self._evicted_keys += 1

    def _clear_expiry(self, entry):
        """덮어쓰기·재설정 때: 힙에 남은 옛 만료 정보를 지운다."""
        if entry.heap_node is not None:
            self._expires.remove(entry.heap_node)
            entry.heap_node = None

    def expire_first(self):
        """힙 맨 위가 지났으면 지운다. 모든 명령 앞에 부른다."""
        while True:
            top = self._expires.peek()
            if top is None or top.priority > time.monotonic():
                return
            self._expires.pop()
            entry = self._data.get(top.value)
            if entry is None or entry.heap_node is not top:
                continue
            # The node is already out of the heap, so _remove must not try again.
            entry.heap_node = None
            self._remove(entry, expired=True)

    def _evict_if_needed(self):
        """상한을 넘으면 가장 오래 쓰지 않은 키부터 지운다."""
        while self._maxmemory > 0 and self._used_memory > self._maxmemory:
            victim = self._lru.peek_back()
            if victim is None:
                return
            self._remove(self._data.get(victim.data), expired=False)

    def _fit(self, size):
        """한 쌍이 상한보다 크면 거절한다."""
        if self._maxmemory > 0 and size > self._maxmemory:
            raise StoreError(OOM_MESSAGE)

    # ── 명령 ────────────────────────────────────────────────────
    def set_maxmemory(self, value):
        if value < 0:
            raise StoreError("ERR value is not an integer or out of range")
        self._maxmemory = value
        self._evict_if_needed()
        return "OK"

    def set(self, key, value):
        self.expire_first()
        size = encoded_size(key, value)
        self._fit(size)
        entry = self._data.get(key)
        if entry is None:
            node = self._lru.insert_front(key)
            entry = Entry(key, value, node)
            self._data.put(key, entry)
        else:
            self._used_memory -= encoded_size(entry.key, entry.value)
            self._lru.move_to_front(entry.lru_node)
            entry.value = value
            self._clear_expiry(entry)
        self._used_memory += size
        self._evict_if_needed()
        return "OK"

    def get(self, key):
        """값을 돌려준다. 사용 순서는 ``touch`` 로 나중에 올린다.

        과제의 경계 규칙표는 GET 을 「만료 확인 → 값 반환 → 사용 순서 갱신」 순서로 적었다.
        그래서 값을 읽는 일과 순서를 올리는 일을 나눴다. 호출자가 값을 받은 뒤에
        ``touch`` 를 부른다.
        """
        self.expire_first()
        entry = self._data.get(key)
        return None if entry is None else entry.value

    def touch(self, key):
        """키의 사용 순서를 가장 최근으로 올린다. 키가 없으면 아무 일도 하지 않는다."""
        entry = self._data.get(key)
        if entry is not None:
            self._lru.move_to_front(entry.lru_node)

    def delete(self, key):
        self.expire_first()
        entry = self._data.get(key)
        if entry is None:
            return 0
        self._remove(entry, expired=True)
        return 1

    def expire(self, key, seconds):
        self.expire_first()
        entry = self._data.get(key)
        if entry is None:
            return 0
        if seconds <= 0:
            self._remove(entry, expired=True)
            return 1
        self._clear_expiry(entry)
        entry.heap_node = self._expires.push(time.monotonic() + seconds, key)
        return 1

    def ttl(self, key):
        self.expire_first()
        entry = self._data.get(key)
        if entry is None:
            return -2
        if entry.heap_node is None:
            return -1
        return math.ceil(entry.heap_node.priority - time.monotonic())
