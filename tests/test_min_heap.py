"""최소 힙 단위 테스트."""

import random
import unittest

from mini_redis.min_heap import MinHeap


def _assert_heap_property(test, heap):
    """모든 칸에서 부모 <= 자식, 그리고 노드의 index 가 실제 칸 번호와 같은지 확인한다."""
    items = heap._items
    for i in range(heap.size()):
        test.assertEqual(items[i].index, i)
        for child in (2 * i + 1, 2 * i + 2):
            if child < heap.size():
                test.assertLessEqual(items[i].priority, items[child].priority)


class MinHeapTest(unittest.TestCase):
    def test_empty(self):
        h = MinHeap()
        self.assertEqual(h.size(), 0)
        self.assertIsNone(h.peek())
        with self.assertRaises(IndexError):
            h.pop()

    def test_push_peek_pop_in_order(self):
        h = MinHeap()
        for p in (5, 3, 8, 1, 9, 2):
            h.push(p, "v" + str(p))
        self.assertEqual(h.peek().priority, 1)
        out = []
        while h.size():
            out.append(h.pop().priority)
        self.assertEqual(out, [1, 2, 3, 5, 8, 9])

    def test_ties_pop_in_insertion_order(self):
        h = MinHeap()
        h.push(1, "first")
        h.push(1, "second")
        h.push(0, "zero")
        self.assertEqual([h.pop().value, h.pop().value, h.pop().value], ["zero", "first", "second"])

    def test_storage_grows_by_doubling(self):
        h = MinHeap(capacity=2)
        for i in range(5):
            h.push(i, i)
        self.assertEqual(h.capacity(), 8)  # 2 → 4 → 8
        self.assertEqual(h.size(), 5)

    def test_random_against_sorted(self):
        rng = random.Random(185008)
        h = MinHeap()
        values = [rng.randint(0, 1000) for _ in range(500)]
        for v in values:
            h.push(v, None)
        _assert_heap_property(self, h)
        out = [h.pop().priority for _ in range(len(values))]
        self.assertEqual(out, sorted(values))

    def test_remove_arbitrary_node(self):
        h = MinHeap()
        nodes = [h.push(p, p) for p in (7, 3, 9, 1, 4, 8, 2)]
        h.remove(nodes[1])  # priority 3
        _assert_heap_property(self, h)
        self.assertEqual(nodes[1].index, -1)
        with self.assertRaises(ValueError):
            h.remove(nodes[1])
        out = [h.pop().priority for _ in range(h.size())]
        self.assertEqual(out, [1, 2, 4, 7, 8, 9])

    def test_update_moves_node_up_and_down(self):
        h = MinHeap()
        nodes = [h.push(p, p) for p in (10, 20, 30, 40)]
        h.update(nodes[3], 5)  # 40 → 5: 맨 위로
        self.assertIs(h.peek(), nodes[3])
        h.update(nodes[3], 50)  # 5 → 50: 맨 아래로
        _assert_heap_property(self, h)
        self.assertEqual([h.pop().priority for _ in range(4)], [10, 20, 30, 50])

    def test_random_remove_and_update_keep_invariant(self):
        rng = random.Random(7)
        h = MinHeap()
        live = []
        for step in range(2000):
            op = rng.random()
            if op < 0.5 or not live:
                live.append(h.push(rng.random(), step))
            elif op < 0.75:
                node = live.pop(rng.randrange(len(live)))
                h.remove(node)
            else:
                h.update(live[rng.randrange(len(live))], rng.random())
        _assert_heap_property(self, h)
        self.assertEqual(h.size(), len(live))
        expected = sorted(n.priority for n in live)
        self.assertEqual([h.pop().priority for _ in range(len(live))], expected)


if __name__ == "__main__":
    unittest.main()
