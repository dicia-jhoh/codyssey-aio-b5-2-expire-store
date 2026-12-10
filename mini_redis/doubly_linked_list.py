"""이중 연결 리스트(Doubly Linked List).

Mini Redis 에서 두 군데에 쓰인다.

1. LRU 추적 — 맨 앞(front) = 가장 최근에 쓴 키, 맨 뒤(back) = 가장 오래 안 쓴 키.
2. 해시맵의 버킷(체이닝) — 같은 칸에 떨어진 엔트리들을 줄줄이 매단다.

양 끝에 실제 데이터가 없는 보초(sentinel) 노드 head/tail 을 둔다. 그래서 "맨 앞인가?",
"리스트가 비었나?" 같은 특수 경우 분기 없이 모든 삽입·삭제·이동이 포인터 4개만 바꾸는
O(1) 연산이 된다.
"""


class Node:
    """리스트의 한 칸. 앞(prev)·뒤(next) 칸을 가리키는 포인터와 실제 값(data)을 가진다.

    ``__slots__`` 로 필드를 고정해 인스턴스마다 숨은 속성 사전(__dict__)을 만들지 않는다.
    ``owner`` 는 이 노드가 지금 매달린 리스트(없으면 None)다. 다른 리스트의 노드를 넘겨받아
    엉뚱한 리스트를 망가뜨리는 일을 O(1) 로 막는다.
    """

    __slots__ = ("prev", "next", "data", "owner")

    def __init__(self, data=None):
        self.prev = None
        self.next = None
        self.data = data
        self.owner = None

    def __repr__(self):
        return "Node(" + repr(self.data) + ")"


class DoublyLinkedList:
    """보초 노드 두 개(head, tail)를 가진 이중 연결 리스트.

    삽입 메서드는 만든 노드를 돌려준다. 호출한 쪽이 그 노드를 들고 있으면 나중에
    ``remove_node`` / ``move_to_front`` 를 탐색 없이 O(1) 로 부를 수 있다 — LRU 의 핵심.
    """

    __slots__ = ("_head", "_tail", "_size")

    def __init__(self):
        self._head = Node()
        self._tail = Node()
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    # ---- 내부 도우미 -------------------------------------------------
    def _link_after(self, anchor, node):
        """``anchor`` 바로 뒤에 ``node`` 를 끼운다. O(1)."""
        node.prev = anchor
        node.next = anchor.next
        anchor.next.prev = node
        anchor.next = node
        node.owner = self
        self._size += 1

    def _check_owned(self, node):
        """``node`` 가 이 리스트에 매달린 실제 노드인지 확인한다(보초는 owner 가 None)."""
        if node is None or node.owner is not self:
            raise ValueError("node is not linked in this list")

    def _unlink(self, node):
        """``node`` 를 앞뒤 연결에서 떼어 낸다. O(1)."""
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        node.owner = None
        self._size -= 1

    # ---- 과제 요구 메서드 ---------------------------------------------
    def insert_front(self, data):
        """맨 앞에 ``data`` 를 넣고 새 노드를 돌려준다. O(1)."""
        node = Node(data)
        self._link_after(self._head, node)
        return node

    def insert_back(self, data):
        """맨 뒤에 ``data`` 를 넣고 새 노드를 돌려준다. O(1)."""
        node = Node(data)
        self._link_after(self._tail.prev, node)
        return node

    def remove_front(self):
        """맨 앞 노드를 빼고 그 ``data`` 를 돌려준다. 비었으면 IndexError. O(1)."""
        if self._size == 0:
            raise IndexError("remove_front from empty list")
        node = self._head.next
        self._unlink(node)
        return node.data

    def remove_back(self):
        """맨 뒤 노드를 빼고 그 ``data`` 를 돌려준다. 비었으면 IndexError. O(1)."""
        if self._size == 0:
            raise IndexError("remove_back from empty list")
        node = self._tail.prev
        self._unlink(node)
        return node.data

    def remove_node(self, node):
        """이미 알고 있는 ``node`` 를 리스트에서 뺀다(탐색 없음). O(1).

        이 리스트에 속하지 않은 노드(다른 리스트의 노드·이미 빠진 노드·보초 포함)는 ValueError.
        """
        self._check_owned(node)
        self._unlink(node)
        return node.data

    def move_to_front(self, node):
        """``node`` 를 맨 앞으로 옮긴다(= 방금 사용함). O(1)."""
        self._check_owned(node)
        if node.prev is self._head:
            return
        self._unlink(node)
        self._link_after(self._head, node)

    # ---- 조회 ---------------------------------------------------------
    def peek_front(self):
        """맨 앞 노드(없으면 None). 빼지 않고 보기만 한다."""
        return self._head.next if self._size else None

    def peek_back(self):
        """맨 뒤 노드(없으면 None). LRU 에서 '다음에 쫓겨날 키'."""
        return self._tail.prev if self._size else None

    def size(self):
        """들어 있는 노드 수. O(1) — 셀 때마다 세지 않고 카운터를 유지한다."""
        return self._size

    def __len__(self):
        return self._size

    def __iter__(self):
        """앞에서 뒤로 노드의 ``data`` 를 하나씩 내준다."""
        node = self._head.next
        while node is not self._tail:
            nxt = node.next  # 순회 중 현재 노드가 빠져도 다음 칸을 잃지 않게 미리 잡는다
            yield node.data
            node = nxt

    def iter_nodes(self):
        """앞에서 뒤로 노드 자체를 내준다(해시맵 버킷 탐색용)."""
        node = self._head.next
        while node is not self._tail:
            nxt = node.next
            yield node
            node = nxt

    def to_list(self):
        """디버깅·테스트용: 앞에서 뒤 순서의 data 목록."""
        out = []
        for data in self:
            out.append(data)
        return out
