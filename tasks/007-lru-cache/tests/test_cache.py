from cache import LRUCache


def test_get_existing():
    cache = LRUCache(2)
    cache.put(1, 100)
    assert cache.get(1) == 100


def test_get_missing():
    cache = LRUCache(2)
    assert cache.get(42) == -1


def test_eviction():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(2, 20)
    cache.put(3, 30)  # should evict key 1
    assert cache.get(1) == -1
    assert cache.get(2) == 20
    assert cache.get(3) == 30


def test_update_existing():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(1, 99)
    assert cache.get(1) == 99


def test_lru_order():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(2, 20)
    cache.get(1)       # access 1, making 2 the LRU
    cache.put(3, 30)   # evicts 2, not 1
    assert cache.get(1) == 10
    assert cache.get(2) == -1
    assert cache.get(3) == 30
