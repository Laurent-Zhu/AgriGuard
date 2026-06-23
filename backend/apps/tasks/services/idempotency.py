"""
幂等服务层 — Idempotency-Key 管理。

- Redis 优先（支持 TTL + 分布式并发安全）
- 内存 dict 回退（线程安全）
- TTL 为 24 小时，过期后相同 key 不再被识别为重复
- 并发安全：Redis SETNX 原子操作 / 内存 Lock + 双重检查
"""

import json
import logging
import threading
import time
from typing import Any, Dict, Optional

from django.conf import settings

logger = logging.getLogger(__name__)

IDEMPOTENCY_KEY_TTL_SECONDS = 86400  # 24 小时

_redis_client = None
_redis_available = False
_redis_checked = False

# 内存回退缓存：{ key: { value: str, expires_at: float } }
_in_memory_cache: Dict[str, Dict[str, Any]] = {}
_in_memory_lock = threading.Lock()


class IdempotencyKeyService:
    """幂等键服务 — 类级别静态方法，与 LogService 风格一致。"""

    @staticmethod
    def check(key: str) -> Optional[Dict[str, Any]]:
        """检查幂等键是否已存在。

        并发安全：
          - Redis：SETNX 原子操作，先到先得
          - 内存：Lock + 双重检查

        Returns:
            None — 首次请求，调用方应正常处理并随后调用 store
            dict — 重复请求，直接返回缓存的 {task_id, status_code, body}
        """
        if not key:
            return None

        redis = _get_redis()
        if redis is not None:
            return IdempotencyKeyService._check_redis(redis, key)
        return IdempotencyKeyService._check_memory(key)

    @staticmethod
    def store(key: str, result: Dict[str, Any]) -> None:
        """存储幂等结果，将锁占位符替换为实际结果。

        result 预期结构：
            {
                'task_id': int,
                'status_code': int,
                'body': dict,   # 响应体 code / message / data
            }
        """
        if not key:
            return

        redis = _get_redis()
        if redis is not None:
            IdempotencyKeyService._store_redis(redis, key, result)
        else:
            IdempotencyKeyService._store_memory(key, result)

    # --- Redis 路径 ---

    @staticmethod
    def _check_redis(redis, key: str) -> Optional[Dict[str, Any]]:
        redis_key = _build_redis_key(key)
        acquired = redis.set(
            redis_key, '__LOCKED__',
            nx=True, ex=IDEMPOTENCY_KEY_TTL_SECONDS,
        )
        if acquired:
            return None  # 首次请求

        stored = redis.get(redis_key)
        if stored is None or stored == '__LOCKED__':
            for _ in range(3):
                time.sleep(0.1)
                stored = redis.get(redis_key)
                if stored and stored != '__LOCKED__':
                    break
            if stored is None or stored == '__LOCKED__':
                return {'__duplicate__': True}

        try:
            return json.loads(stored)
        except (json.JSONDecodeError, TypeError):
            return {'__duplicate__': True}

    @staticmethod
    def _store_redis(redis, key: str, result: Dict[str, Any]) -> None:
        redis_key = _build_redis_key(key)
        redis.set(
            redis_key,
            json.dumps(result, default=str),
            ex=IDEMPOTENCY_KEY_TTL_SECONDS,
        )

    # --- 内存回退路径 ---

    @staticmethod
    def _check_memory(key: str) -> Optional[Dict[str, Any]]:
        with _in_memory_lock:
            now = time.monotonic()
            entry = _in_memory_cache.get(key)
            if entry is not None:
                if entry['expires_at'] > now:
                    value = entry['value']
                    if value == '__LOCKED__':
                        return {'__duplicate__': True}
                    return json.loads(value) if isinstance(value, str) else value
                del _in_memory_cache[key]
            _in_memory_cache[key] = {
                'value': '__LOCKED__',
                'expires_at': now + IDEMPOTENCY_KEY_TTL_SECONDS,
            }
        return None

    @staticmethod
    def _store_memory(key: str, result: Dict[str, Any]) -> None:
        with _in_memory_lock:
            _cleanup_expired()
            now = time.monotonic()
            _in_memory_cache[key] = {
                'value': json.dumps(result, default=str),
                'expires_at': now + IDEMPOTENCY_KEY_TTL_SECONDS,
            }


# ---- 模块级辅助 ----

def _get_redis():
    """延迟初始化 Redis 连接，失败则标记不可用。"""
    global _redis_client, _redis_available, _redis_checked

    if _redis_checked:
        return _redis_client if _redis_available else None

    try:
        import redis

        redis_url = getattr(settings, 'REDIS_URL', 'redis://127.0.0.1:6379/0')
        _redis_client = redis.Redis.from_url(
            redis_url,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )
        _redis_client.ping()
        _redis_available = True
        logger.info('IdempotencyKeyService: Redis connected (%s)', redis_url)
    except Exception:
        _redis_client = None
        _redis_available = False
        logger.warning(
            'IdempotencyKeyService: Redis unavailable, falling back to in-memory cache'
        )
    finally:
        _redis_checked = True

    return _redis_client if _redis_available else None


def _build_redis_key(idempotency_key: str) -> str:
    return f'idempotency:task:{idempotency_key}'


def _cleanup_expired() -> None:
    """清理过期的内存缓存条目（在锁内调用）。"""
    now = time.monotonic()
    expired = [
        k for k, v in _in_memory_cache.items() if v['expires_at'] <= now
    ]
    for k in expired:
        del _in_memory_cache[k]
