"""해시맵 단위 테스트 — 해시 함수·체이닝 충돌·로드 팩터 확장."""

import unittest

from mini_redis.hash_map import HashMap, fnv1a_32


def _always_zero(_key):
    """모든 키를 0번 칸으로 보내는 최악의 해시 — 체이닝 검증용."""
    return 0


class Fnv1aTest(unittest.TestCase):
    def test_known_vectors(self):
        # FNV-1a 32비트 공개 테스트 벡터
        self.assertEqual(fnv1a_32(""), 0x811C9DC5)
        self.assertEqual(fnv1a_32("a"), 0xE40C292C)
        self.assertEqual(fnv1a_32("foobar"), 0xBF9CF968)

    def test_utf8_bytes_used(self):
        # 한글은 UTF-8 로 3바이트 — 같은 문자열이면 늘 같은 값, 32비트 범위
        h = fnv1a_32("사과")
        self.assertEqual(h, fnv1a_32("사과"))
        self.assertTrue(0 <= h <= 0xFFFFFFFF)
        self.assertNotEqual(fnv1a_32("user:1"), fnv1a_32("user:2"))


class HashMapTest(unittest.TestCase):
    def test_put_get_overwrite(self):
        m = HashMap()
        m.put("user:1", "Alice")
        self.assertEqual(m.get("user:1"), "Alice")
        m.put("user:1", "Alicia")
        self.assertEqual(m.get("user:1"), "Alicia")
        self.assertEqual(m.size(), 1)

    def test_get_missing_returns_default(self):
        m = HashMap()
        self.assertIsNone(m.get("nope"))
        self.assertEqual(m.get("nope", "fallback"), "fallback")

    def test_contains_remove(self):
        m = HashMap()
        m.put("a", 1)
        self.assertTrue(m.contains("a"))
        self.assertTrue("a" in m)
        self.assertTrue(m.remove("a"))
        self.assertFalse(m.contains("a"))
        self.assertFalse(m.remove("a"))
        self.assertEqual(m.size(), 0)

    def test_keys(self):
        m = HashMap()
        for k in ("x", "y", "z"):
            m.put(k, k.upper())
        self.assertEqual(sorted(m.keys()), ["x", "y", "z"])

    def test_chaining_with_full_collision(self):
        m = HashMap(hash_func=_always_zero)
        for i in range(50):
            m.put("k" + str(i), i)
        self.assertEqual(m.size(), 50)
        lengths = m.bucket_lengths()
        self.assertEqual(lengths[0], 50)  # 전부 0번 칸 한 줄에 매달렸다
        self.assertEqual(sum(lengths), 50)
        for i in range(50):
            self.assertEqual(m.get("k" + str(i)), i)
        self.assertTrue(m.remove("k25"))
        self.assertIsNone(m.get("k25"))
        self.assertEqual(m.get("k26"), 26)

    def test_resize_when_load_factor_exceeds_075(self):
        m = HashMap(capacity=8)
        for i in range(6):  # 6 / 8 = 0.75 — 아직 "초과"가 아니다
            m.put("k" + str(i), i)
        self.assertEqual(m.capacity(), 8)
        m.put("k6", 6)  # 7 / 8 = 0.875 > 0.75 → 2배
        self.assertEqual(m.capacity(), 16)
        self.assertLessEqual(m.load_factor(), 0.75)
        for i in range(7):
            self.assertEqual(m.get("k" + str(i)), i)

    def test_many_keys_survive_multiple_resizes(self):
        m = HashMap()
        for i in range(1000):
            m.put("key-" + str(i), i)
        self.assertEqual(m.size(), 1000)
        self.assertEqual(m.capacity(), 2048)
        for i in range(1000):
            self.assertEqual(m.get("key-" + str(i)), i)

    def test_non_str_key_rejected(self):
        m = HashMap()
        with self.assertRaises(TypeError):
            m.put(1, "x")


if __name__ == "__main__":
    unittest.main()
