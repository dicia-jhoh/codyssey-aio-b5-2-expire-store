"""이중 연결 리스트 단위 테스트."""

import unittest

from mini_redis.doubly_linked_list import DoublyLinkedList, Node


class NodeTest(unittest.TestCase):
    def test_node_has_prev_next_data(self):
        node = Node("a")
        self.assertIsNone(node.prev)
        self.assertIsNone(node.next)
        self.assertEqual(node.data, "a")

    def test_node_has_no_instance_dict(self):
        # __slots__ 로 필드를 고정했으니 숨은 속성 사전이 없어야 한다
        self.assertFalse(hasattr(Node("a"), "__dict__"))


class DoublyLinkedListTest(unittest.TestCase):
    def setUp(self):
        self.dll = DoublyLinkedList()

    def test_empty(self):
        self.assertEqual(self.dll.size(), 0)
        self.assertEqual(self.dll.to_list(), [])
        self.assertIsNone(self.dll.peek_front())
        self.assertIsNone(self.dll.peek_back())

    def test_insert_front_and_back(self):
        self.dll.insert_back("b")
        self.dll.insert_front("a")
        self.dll.insert_back("c")
        self.assertEqual(self.dll.to_list(), ["a", "b", "c"])
        self.assertEqual(self.dll.size(), 3)
        self.assertEqual(len(self.dll), 3)

    def test_remove_front_and_back(self):
        for x in ("a", "b", "c"):
            self.dll.insert_back(x)
        self.assertEqual(self.dll.remove_front(), "a")
        self.assertEqual(self.dll.remove_back(), "c")
        self.assertEqual(self.dll.to_list(), ["b"])
        self.assertEqual(self.dll.remove_back(), "b")
        self.assertEqual(self.dll.size(), 0)

    def test_remove_from_empty_raises(self):
        with self.assertRaises(IndexError):
            self.dll.remove_front()
        with self.assertRaises(IndexError):
            self.dll.remove_back()

    def test_remove_node_middle(self):
        self.dll.insert_back("a")
        mid = self.dll.insert_back("b")
        self.dll.insert_back("c")
        self.assertEqual(self.dll.remove_node(mid), "b")
        self.assertEqual(self.dll.to_list(), ["a", "c"])
        # 같은 노드를 두 번 빼면 크기가 망가지지 않게 거부한다
        with self.assertRaises(ValueError):
            self.dll.remove_node(mid)
        self.assertEqual(self.dll.size(), 2)

    def test_foreign_node_rejected(self):
        # OCR 지적 재현: 다른 리스트의 노드를 넘기면 그 리스트가 망가지고 이쪽 크기만 줄었다
        other = DoublyLinkedList()
        self.dll.insert_back("mine")
        foreign = other.insert_back("theirs")
        with self.assertRaises(ValueError):
            self.dll.remove_node(foreign)
        with self.assertRaises(ValueError):
            self.dll.move_to_front(foreign)
        self.assertEqual(self.dll.to_list(), ["mine"])
        self.assertEqual(self.dll.size(), 1)
        self.assertEqual(other.to_list(), ["theirs"])
        self.assertEqual(other.size(), 1)

    def test_move_to_front(self):
        a = self.dll.insert_back("a")
        self.dll.insert_back("b")
        c = self.dll.insert_back("c")
        self.dll.move_to_front(c)
        self.assertEqual(self.dll.to_list(), ["c", "a", "b"])
        self.dll.move_to_front(c)  # 이미 맨 앞이면 그대로
        self.assertEqual(self.dll.to_list(), ["c", "a", "b"])
        self.dll.move_to_front(a)
        self.assertEqual(self.dll.to_list(), ["a", "c", "b"])
        self.assertEqual(self.dll.size(), 3)
        self.assertEqual(self.dll.peek_back().data, "b")

    def test_links_are_consistent_both_directions(self):
        for x in range(5):
            self.dll.insert_back(x)
        forward = []
        node = self.dll.peek_front()
        while node is not None and node.data is not None:
            forward.append(node.data)
            node = node.next
        backward = []
        node = self.dll.peek_back()
        while node is not None and node.data is not None:
            backward.append(node.data)
            node = node.prev
        self.assertEqual(forward, [0, 1, 2, 3, 4])
        self.assertEqual(backward, [4, 3, 2, 1, 0])


if __name__ == "__main__":
    unittest.main()
