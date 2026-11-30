from collections import OrderedDict
from concurrent.futures import Future
from threading import Lock
from time import monotonic

class TTLCache:
    def __init__(self, ttl=60, capacity=128):
        self.ttl, self.capacity = ttl, capacity
        self.values = OrderedDict()
        self.pending = {}
        self.lock = Lock()

    def get(self, key, factory):
        with self.lock:
            entry = self.values.get(key)
            if entry and entry[0] > monotonic():
                self.values.move_to_end(key)
                return entry[1]
            future = self.pending.get(key)
            owner = future is None
            if owner:
                future = Future()
                self.pending[key] = future
        if not owner:
            return future.result(timeout=120)
        try:
            result = factory()
            with self.lock:
                if result is not None:
                    self.values[key] = (monotonic() + self.ttl, result)
                    self.values.move_to_end(key)
                while len(self.values) > self.capacity:
                    self.values.popitem(last=False)
            future.set_result(result)
            return result
        except BaseException as error:
            future.set_exception(error)
            raise
        finally:
            with self.lock:
                self.pending.pop(key, None)


def cached():
    from main.config import get_setting
    ttl, capacity = get_setting("parser_cache_ttl"), get_setting("parser_cache_capacity")
    from functools import wraps
    cache = TTLCache(ttl, capacity)
    def decorate(function):
        @wraps(function)
        def wrapper(*args):
            return cache.get(args, lambda:function(*args))
        return wrapper
    return decorate
