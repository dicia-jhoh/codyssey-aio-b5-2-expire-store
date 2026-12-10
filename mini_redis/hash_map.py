"""체이닝(chaining) 방식 해시맵 — 파이썬 dict 를 쓰지 않고 직접 만든 키-값 사물함.

구조
    ``_buckets`` 는 길이가 고정된 list(= 배열)다. 칸 하나가 버킷이고, 각 버킷은
    ``DoublyLinkedList`` 다. 키를 해시 함수에 넣어 나온 숫자로 칸 번호를 정하고, 같은 칸에
    떨어진 키(충돌)는 그 칸의 연결 리스트에 줄줄이 매단다.

해시 함수
    FNV-1a 32비트를 키의 UTF-8 바이트에 직접 돌린다(파이썬 내장 ``hash()`` 를 쓰지 않는다).
    바이트 하나마다 ``XOR`` 로 섞고 FNV 소수를 곱해 비트를 퍼뜨린다. 실행할 때마다 값이 같아서
    (내장 hash 의 문자열 랜덤화와 달리) 충돌·버킷 분포를 테스트로 재현할 수 있다.

크기 조정
    원소 수 / 버킷 수(로드 팩터)가 0.75 를 넘으면 버킷 배열을 2배로 늘리고 모든 엔트리를
    새 칸 번호로 다시 넣는다(rehash). 버킷 수를 늘 2의 거듭제곱으로 유지하므로 칸 번호는
    ``hash & (capacity - 1)`` 로 나머지 연산 없이 구한다.
"""

from mini_redis.doubly_linked_list import DoublyLinkedList

FNV_OFFSET_BASIS_32 = 0x811C9DC5  # 2166136261
FNV_PRIME_32 = 0x01000193  # 16777619
MASK_32 = 0xFFFFFFFF

INITIAL_CAPACITY = 8
MAX_LOAD_FACTOR = 0.75


def fnv1a_32(key):
    """문자열 ``key`` 의 UTF-8 바이트로 FNV-1a 32비트 해시값(0 ~ 2³²-1)을 만든다."""
    h = FNV_OFFSET_BASIS_32
    for byte in key.encode("utf-8"):
        h ^= byte
        h = (h * FNV_PRIME_32) & MASK_32
    return h


class _Entry:
    """버킷 연결 리스트에 매달리는 (키, 값) 한 쌍."""

    __slots__ = ("key", "value")

    def __init__(self, key, value):
        self.key = key
        self.value = value


class HashMap:
    """문자열 키 → 임의 값. put/get/remove/contains 평균 O(1), keys O(n).

    ``hash_func`` 를 바꿔 끼울 수 있다 — 테스트에서 일부러 모든 키를 한 칸에 몰아
    체이닝이 제대로 동작하는지 확인할 때 쓴다.
    """

    __slots__ = ("_buckets", "_capacity", "_size", "_hash")

    def __init__(self, capacity=INITIAL_CAPACITY, hash_func=fnv1a_32):
        cap = 1
        while cap < capacity:  # 2의 거듭제곱으로 올림
            cap *= 2
        self._capacity = cap
        self._buckets = [None] * cap  # 고정 길이 배열. 버킷은 처음 쓸 때 만든다
        self._size = 0
        self._hash = hash_func

    # ---- 내부 도우미 -------------------------------------------------
    def _index(self, key):
        if not isinstance(key, str):
            raise TypeError("HashMap key must be str, got " + type(key).__name__)
        return self._hash(key) & (self._capacity - 1)

    def _find_node(self, key):
        """키가 든 버킷 노드를 찾는다. 없으면 None. 비용 = 그 버킷의 길이."""
        bucket = self._buckets[self._index(key)]
        if bucket is None:
            return None
        for node in bucket.iter_nodes():
            if node.data.key == key:
                return node
        return None

    def _resize(self, new_capacity):
        """버킷 배열을 ``new_capacity`` 칸으로 새로 만들고 엔트리를 전부 다시 넣는다."""
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * new_capacity
        for bucket in old_buckets:
            if bucket is None:
                continue
            for entry in bucket:
                idx = self._hash(entry.key) & (new_capacity - 1)
                if self._buckets[idx] is None:
                    self._buckets[idx] = DoublyLinkedList()
                self._buckets[idx].insert_back(entry)

    # ---- 과제 요구 메서드 ---------------------------------------------
    def put(self, key, value):
        """``key`` 에 ``value`` 를 저장한다. 이미 있으면 값을 덮어쓴다."""
        idx = self._index(key)
        bucket = self._buckets[idx]
        if bucket is None:
            bucket = DoublyLinkedList()
            self._buckets[idx] = bucket
        else:
            for entry in bucket:
                if entry.key == key:
                    entry.value = value
                    return
        bucket.insert_back(_Entry(key, value))
        self._size += 1
        if self._size / self._capacity > MAX_LOAD_FACTOR:
            self._resize(self._capacity * 2)

    def get(self, key, default=None):
        """``key`` 의 값을 돌려준다. 없으면 ``default``."""
        node = self._find_node(key)
        return default if node is None else node.data.value

    def remove(self, key):
        """``key`` 를 지운다. 지웠으면 True, 원래 없었으면 False."""
        idx = self._index(key)
        bucket = self._buckets[idx]
        if bucket is None:
            return False
        for node in bucket.iter_nodes():
            if node.data.key == key:
                bucket.remove_node(node)
                if bucket.size() == 0:
                    self._buckets[idx] = None  # 빈 버킷은 치워 메모리를 돌려준다
                self._size -= 1
                return True
        return False

    def contains(self, key):
        """``key`` 가 있으면 True."""
        return self._find_node(key) is not None

    def keys(self):
        """저장된 키 전부를 list 로 돌려준다(순서 보장 없음)."""
        out = []
        for bucket in self._buckets:
            if bucket is None:
                continue
            for entry in bucket:
                out.append(entry.key)
        return out

    def size(self):
        """저장된 키 개수. O(1)."""
        return self._size

    # ---- 관찰용(테스트·README 설명) ------------------------------------
    def capacity(self):
        """현재 버킷 수."""
        return self._capacity

    def load_factor(self):
        """원소 수 / 버킷 수."""
        return self._size / self._capacity

    def bucket_lengths(self):
        """칸마다 매달린 엔트리 수 list — 충돌 분포를 눈으로 볼 때 쓴다."""
        out = []
        for bucket in self._buckets:
            out.append(0 if bucket is None else bucket.size())
        return out

    def __len__(self):
        return self._size

    def __contains__(self, key):
        return self.contains(key)
