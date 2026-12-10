"""``ExpireStore`` 의 경계 규칙 — 과제 원문의 표를 하나씩 고정한다."""

import time
import unittest

from mini_redis.store import ExpireStore, OOM_MESSAGE, StoreError


def read(store, key):
    """CLI 가 하는 순서대로: 값을 받은 뒤 사용 순서를 올린다."""
    value = store.get(key)
    store.touch(key)
    return value


class MemoryLimitTest(unittest.TestCase):
    def test_used_memory_counts_utf8_bytes_of_key_and_value(self):
        store = ExpireStore()
        store.set("a", "1234")
        self.assertEqual(store.used_memory, 5)
        store.set("한", "글")  # 한글은 글자마다 3바이트
        self.assertEqual(store.used_memory, 5 + 6)

    def test_setting_a_lower_limit_evicts_at_once(self):
        store = ExpireStore()
        for i in range(5):
            store.set(f"k{i}", "value")
        store.set_maxmemory(12)
        self.assertLessEqual(store.used_memory, 12)
        # 한 쌍은 2 + 5 = 7바이트. 12바이트 에는 한 쌍만 들어가므로 4개가 지워진다.
        self.assertEqual(store.evicted_keys, 4)

    def test_zero_means_no_limit(self):
        store = ExpireStore()
        store.set_maxmemory(0)
        store.set("k", "v" * 10_000)
        self.assertEqual(store.used_memory, 10_001)

    def test_negative_limit_is_refused_and_keeps_the_old_one(self):
        store = ExpireStore()
        store.set_maxmemory(50)
        with self.assertRaises(StoreError):
            store.set_maxmemory(-1)
        self.assertEqual(store.maxmemory, 50)

    def test_oldest_unused_key_is_evicted_first(self):
        store = ExpireStore()
        store.set_maxmemory(12)
        store.set("a", "12345")
        store.set("b", "12345")
        read(store, "a")  # a 를 최근으로 올린다
        store.set("c", "12345")
        self.assertEqual(store.size(), 2)
        self.assertEqual(read(store, "a"), "12345")
        self.assertIsNone(read(store, "b"))
        self.assertEqual(read(store, "c"), "12345")
        self.assertEqual(store.evicted_keys, 1)

    def test_a_pair_larger_than_the_limit_is_oom_and_changes_nothing(self):
        store = ExpireStore()
        store.set_maxmemory(10)
        store.set("k", "v")
        with self.assertRaises(StoreError) as caught:
            store.set("k", "x" * 11)
        self.assertEqual(str(caught.exception), OOM_MESSAGE)
        self.assertEqual(read(store, "k"), "v")
        self.assertEqual(store.used_memory, 2)

    def test_a_failed_overwrite_keeps_the_expiry(self):
        store = ExpireStore()
        store.set_maxmemory(10)
        store.set("k", "v")
        store.expire("k", 100)
        with self.assertRaises(StoreError):
            store.set("k", "x" * 11)
        self.assertEqual(store.ttl("k"), 100)


class ExpiryTest(unittest.TestCase):
    def test_ttl_values(self):
        store = ExpireStore()
        self.assertEqual(store.ttl("missing"), -2)
        store.set("k", "v")
        self.assertEqual(store.ttl("k"), -1)
        store.expire("k", 10)
        self.assertEqual(store.ttl("k"), 10)

    def test_ttl_rounds_up(self):
        store = ExpireStore()
        store.set("k", "v")
        store.expire("k", 2)
        time.sleep(0.3)
        # 남은 시간은 1.7초. 올림하면 2, 버리면 1 이 된다.
        self.assertEqual(store.ttl("k"), 2)
        time.sleep(1.0)
        self.assertEqual(store.ttl("k"), 1)

    def test_expired_key_reads_as_missing(self):
        store = ExpireStore()
        store.set("k", "v")
        store.expire("k", 1)
        time.sleep(1.1)
        self.assertIsNone(read(store, "k"))
        self.assertEqual(store.ttl("k"), -2)
        self.assertEqual(store.size(), 0)
        self.assertEqual(store.used_memory, 0)

    def test_expiry_is_not_counted_as_eviction(self):
        store = ExpireStore()
        store.set("k", "v")
        store.expire("k", 0)
        self.assertEqual(store.evicted_keys, 0)

    def test_expire_zero_or_negative_removes_at_once(self):
        store = ExpireStore()
        store.set("k", "v")
        self.assertEqual(store.expire("k", 0), 1)
        self.assertEqual(store.size(), 0)

    def test_expire_missing_key_is_zero(self):
        store = ExpireStore()
        self.assertEqual(store.expire("nope", 5), 0)

    def test_overwriting_clears_the_expiry(self):
        store = ExpireStore()
        store.set("k", "v")
        store.expire("k", 10)
        store.set("k", "w")
        self.assertEqual(store.ttl("k"), -1)

    def test_setting_expiry_twice_keeps_the_latest(self):
        store = ExpireStore()
        store.set("k", "v")
        store.expire("k", 1)
        store.expire("k", 100)
        time.sleep(1.1)
        self.assertEqual(read(store, "k"), "v")
        self.assertEqual(store.ttl("k"), 99)

    def test_deleted_key_leaves_no_stale_expiry(self):
        store = ExpireStore()
        store.set("k", "v")
        store.expire("k", 1)
        store.delete("k")
        store.set("k", "w")  # 같은 이름으로 다시 넣는다
        time.sleep(1.1)
        self.assertEqual(read(store, "k"), "w")

    def test_expired_key_does_not_count_toward_eviction(self):
        store = ExpireStore()
        store.set_maxmemory(4)
        store.set("a", "12")
        store.expire("a", 1)
        time.sleep(1.1)
        store.set("b", "12")
        self.assertEqual(store.evicted_keys, 0)


class DeleteTest(unittest.TestCase):
    def test_delete_returns_one_then_zero(self):
        store = ExpireStore()
        store.set("k", "v")
        self.assertEqual(store.delete("k"), 1)
        self.assertEqual(store.delete("k"), 0)

    def test_delete_does_not_count_as_eviction(self):
        store = ExpireStore()
        store.set("k", "v")
        store.delete("k")
        self.assertEqual(store.evicted_keys, 0)


if __name__ == "__main__":
    unittest.main()
