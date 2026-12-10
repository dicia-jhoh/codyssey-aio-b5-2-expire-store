"""최소 힙(Min-Heap) — 만료 시각이 가장 빠른 키를 맨 위(0번 칸)에 둔다.

완전 이진 트리를 배열로 표현한다. i 번 칸의
    부모 = (i - 1) // 2,  왼쪽 자식 = 2i + 1,  오른쪽 자식 = 2i + 2.
규칙은 하나 — "부모의 우선순위 <= 자식의 우선순위". 그래서 가장 작은 값(가장 빨리 만료될 키)은
늘 0번 칸에 있고 ``peek`` 은 O(1), ``push``/``pop`` 은 트리 높이만큼만 자리를 바꾸는 O(log n) 이다.

저장소는 파이썬 list 를 **고정 길이 배열**처럼 쓴다(``[None] * capacity``, 칸 번호로만 접근).
꽉 차면 2배 크기의 새 배열을 만들어 옮겨 담는다 — append/pop 같은 list 의 자동 확장에 기대지 않는다.

각 원소는 ``HeapNode`` 로 감싸 돌려준다. 노드는 자기가 지금 몇 번 칸에 있는지(``index``)를
기억하므로, 바깥에서 노드를 들고 있으면 탐색 없이 ``remove``/``update`` 를 O(log n) 에 할 수 있다.
Mini Redis 는 이것으로 DEL·SET 덮어쓰기 때 TTL 엔트리를 힙에서 바로 빼낸다.
"""

INITIAL_CAPACITY = 8


class HeapNode:
    """힙 원소 하나. ``priority`` 가 작을수록 위로 올라간다.

    ``seq`` 는 넣은 순서 번호다. 우선순위가 같으면 먼저 넣은 쪽이 먼저 나오게 해서
    결과가 늘 같게(결정적으로) 만든다.
    """

    __slots__ = ("priority", "seq", "value", "index")

    def __init__(self, priority, seq, value):
        self.priority = priority
        self.seq = seq
        self.value = value
        self.index = -1  # 힙 밖이면 -1

    def __repr__(self):
        return "HeapNode(" + repr(self.priority) + ", " + repr(self.value) + ")"


class MinHeap:
    """배열 기반 최소 힙. push/pop O(log n), peek O(1)."""

    __slots__ = ("_items", "_size", "_seq")

    def __init__(self, capacity=INITIAL_CAPACITY):
        self._items = [None] * max(1, capacity)
        self._size = 0
        self._seq = 0

    # ---- 내부 도우미 -------------------------------------------------
    def _less(self, i, j):
        """i 번 칸이 j 번 칸보다 위에 있어야 하면 True."""
        a = self._items[i]
        b = self._items[j]
        if a.priority != b.priority:
            return a.priority < b.priority
        return a.seq < b.seq

    def _swap(self, i, j):
        items = self._items
        items[i], items[j] = items[j], items[i]
        items[i].index = i
        items[j].index = j

    def _grow(self):
        """배열이 꽉 찼을 때 2배 크기 배열로 옮긴다(동적 배열의 확장 원리)."""
        bigger = [None] * (len(self._items) * 2)
        for i in range(self._size):
            bigger[i] = self._items[i]
        self._items = bigger

    def _heapify_up(self, i):
        """i 번 칸을 부모보다 작으면 위로 올린다. 올라간 최종 칸 번호를 돌려준다."""
        while i > 0:
            parent = (i - 1) // 2
            if not self._less(i, parent):
                break
            self._swap(i, parent)
            i = parent
        return i

    def _heapify_down(self, i):
        """i 번 칸을 더 작은 자식과 바꾸며 아래로 내린다. 최종 칸 번호를 돌려준다."""
        n = self._size
        while True:
            left = 2 * i + 1
            right = left + 1
            smallest = i
            if left < n and self._less(left, smallest):
                smallest = left
            if right < n and self._less(right, smallest):
                smallest = right
            if smallest == i:
                return i
            self._swap(i, smallest)
            i = smallest

    def _remove_at(self, i):
        """i 번 칸 노드를 빼고 돌려준다. 마지막 칸을 그 자리에 채우고 위/아래로 정리한다."""
        last = self._size - 1
        node = self._items[i]
        if i != last:
            self._swap(i, last)
        self._items[last] = None
        self._size -= 1
        node.index = -1
        if i < self._size:
            # 옮겨 온 노드는 위로 가야 할 수도, 아래로 가야 할 수도 있다
            if self._heapify_up(i) == i:
                self._heapify_down(i)
        return node

    # ---- 과제 요구 메서드 ---------------------------------------------
    def push(self, priority, value):
        """``(priority, value)`` 를 넣고 만든 ``HeapNode`` 를 돌려준다. O(log n)."""
        if self._size == len(self._items):
            self._grow()
        node = HeapNode(priority, self._seq, value)
        self._seq += 1
        node.index = self._size
        self._items[self._size] = node
        self._size += 1
        self._heapify_up(node.index)
        return node

    def pop(self):
        """우선순위가 가장 작은 노드를 빼서 돌려준다. 비었으면 IndexError. O(log n)."""
        if self._size == 0:
            raise IndexError("pop from empty heap")
        return self._remove_at(0)

    def peek(self):
        """우선순위가 가장 작은 노드를 빼지 않고 돌려준다. 비었으면 None. O(1)."""
        return self._items[0] if self._size else None

    def size(self):
        """들어 있는 원소 수."""
        return self._size

    # ---- 추가 메서드(TTL 관리용) --------------------------------------
    def remove(self, node):
        """바깥에서 들고 있던 ``node`` 를 힙에서 뺀다. O(log n)."""
        i = node.index
        if i < 0 or i >= self._size or self._items[i] is not node:
            raise ValueError("node is not in this heap")
        self._remove_at(i)

    def update(self, node, priority):
        """``node`` 의 우선순위를 바꾸고 힙 규칙을 다시 맞춘다. O(log n)."""
        i = node.index
        if i < 0 or i >= self._size or self._items[i] is not node:
            raise ValueError("node is not in this heap")
        node.priority = priority
        if self._heapify_up(i) == i:
            self._heapify_down(i)

    def capacity(self):
        """현재 저장소 배열 길이(관찰용)."""
        return len(self._items)

    def __len__(self):
        return self._size
