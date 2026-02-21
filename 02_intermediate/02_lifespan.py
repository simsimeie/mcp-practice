"""
=============================================================
예제 6: Lifespan - 서버 생애주기 관리
=============================================================

이 예제에서 배우는 것:
  - Lifespan이란? (서버 시작/종료 시 실행할 코드)
  - @lifespan 데코레이터로 리소스 초기화/정리
  - lifespan context로 도구에 공유 데이터 전달
  - 여러 lifespan을 | 연산자로 합성하기

Lifespan은 언제 필요한가?
  - 서버 시작 시: DB 연결, 캐시 초기화, ML 모델 로드
  - 서버 종료 시: 연결 닫기, 임시 파일 삭제, 로그 플러시
  - 여러 도구가 공유해야 하는 상태(DB 연결, 설정 등) 관리

구조:
  @lifespan
  async def my_lifespan(server):
      # --- 서버 시작 시 실행 ---
      resource = await initialize()
      yield {"resource": resource}   # 이후 ctx.lifespan_context["resource"]로 접근
      # --- 서버 종료 시 실행 ---
      await resource.close()
"""

import asyncio
import time
from typing import Any

from fastmcp import FastMCP, Context
from fastmcp.server.lifespan import lifespan

# -------------------------------------------------------
# 가상의 DB 연결 클래스 (실제 환경에서는 asyncpg, aiomysql 등)
# -------------------------------------------------------
class FakeDatabase:
    """실제 DB 연결을 시뮬레이션하는 클래스"""

    def __init__(self, url: str):
        self.url = url
        self.connected = False
        self._data: dict[str, Any] = {}
        self._query_count = 0

    async def connect(self):
        print(f"[DB] '{self.url}'에 연결 중...")
        await asyncio.sleep(0.1)  # 연결 지연 시뮬레이션
        self.connected = True
        # 초기 데이터
        self._data = {
            "users": [
                {"id": 1, "name": "김철수", "score": 85},
                {"id": 2, "name": "이영희", "score": 92},
                {"id": 3, "name": "박민준", "score": 78},
            ]
        }
        print(f"[DB] 연결 성공!")

    async def disconnect(self):
        print(f"[DB] 연결 종료 중...")
        await asyncio.sleep(0.05)
        self.connected = False
        print(f"[DB] 연결 종료 완료 (총 {self._query_count}개 쿼리 실행됨)")

    async def query(self, table: str) -> list[dict]:
        if not self.connected:
            raise RuntimeError("데이터베이스에 연결되지 않았습니다.")
        await asyncio.sleep(0.01)  # 쿼리 지연
        self._query_count += 1
        return self._data.get(table, [])


# -------------------------------------------------------
# 가상의 캐시 클래스 (실제 환경에서는 aioredis 등)
# -------------------------------------------------------
class FakeCache:
    """Redis 같은 캐시를 시뮬레이션하는 클래스"""

    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}  # (value, expires_at)
        self._hits = 0
        self._misses = 0

    async def connect(self):
        print("[Cache] 캐시 연결 중...")
        await asyncio.sleep(0.05)
        print("[Cache] 캐시 연결 성공!")

    async def disconnect(self):
        print(f"[Cache] 캐시 연결 종료 (히트: {self._hits}, 미스: {self._misses})")

    async def get(self, key: str) -> Any | None:
        if key in self._store:
            value, expires_at = self._store[key]
            if expires_at == 0 or time.time() < expires_at:
                self._hits += 1
                return value
            else:
                del self._store[key]
        self._misses += 1
        return None

    async def set(self, key: str, value: Any, ttl_seconds: int = 60):
        expires_at = time.time() + ttl_seconds if ttl_seconds > 0 else 0
        self._store[key] = (value, expires_at)

    @property
    def stats(self) -> dict:
        total = self._hits + self._misses
        hit_rate = self._hits / total if total > 0 else 0
        return {
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": f"{hit_rate:.1%}",
            "cached_keys": len(self._store),
        }


# -------------------------------------------------------
# 1. Lifespan 정의
#    @lifespan 데코레이터로 서버 시작/종료 코드 작성
# -------------------------------------------------------

@lifespan
async def database_lifespan(server: FastMCP):
    """
    데이터베이스 연결 생애주기 관리

    yield 이전: 서버 시작 시 실행 (DB 연결)
    yield 이후: 서버 종료 시 실행 (DB 연결 해제)
    yield로 전달한 딕셔너리 → ctx.lifespan_context에서 접근 가능
    """
    # 서버 시작 시
    db = FakeDatabase(url="postgresql://localhost:5432/mydb")
    await db.connect()

    # yield로 공유 데이터 전달
    yield {"db": db}

    # 서버 종료 시 (yield 이후 코드)
    await db.disconnect()


@lifespan
async def cache_lifespan(server: FastMCP):
    """
    캐시 연결 생애주기 관리
    """
    # 서버 시작 시
    cache = FakeCache()
    await cache.connect()

    yield {"cache": cache}

    # 서버 종료 시
    await cache.disconnect()


# -------------------------------------------------------
# 2. 여러 Lifespan 합성
#    | 연산자로 두 lifespan을 하나로 합칩니다.
#    두 lifespan의 yield 딕셔너리가 합쳐져서 ctx.lifespan_context에 제공됩니다.
# -------------------------------------------------------
mcp = FastMCP(
    name="Lifespan Demo Server",
    lifespan=database_lifespan | cache_lifespan,   # DB + 캐시 lifespan 합성
)


# -------------------------------------------------------
# 3. lifespan_context로 공유 리소스 사용
#    ctx.lifespan_context["db"], ctx.lifespan_context["cache"]로 접근
# -------------------------------------------------------

@mcp.tool()
async def get_users(ctx: Context) -> list[dict]:
    """
    데이터베이스에서 모든 사용자를 조회합니다.
    (lifespan에서 초기화한 DB 연결을 사용)

    Returns:
        사용자 목록
    """
    # lifespan에서 만든 DB 연결 가져오기
    db: FakeDatabase = ctx.lifespan_context["db"]
    cache: FakeCache = ctx.lifespan_context["cache"]

    # 캐시 확인
    cached = await cache.get("users:all")
    if cached is not None:
        await ctx.info("캐시에서 사용자 목록 반환")
        return cached

    # DB 쿼리
    await ctx.info("DB에서 사용자 목록 조회 중...")
    users = await db.query("users")

    # 캐시 저장 (60초 TTL)
    await cache.set("users:all", users, ttl_seconds=60)
    await ctx.info(f"{len(users)}명의 사용자 조회 완료")

    return users


@mcp.tool()
async def get_cache_stats(ctx: Context) -> dict:
    """
    캐시 통계 정보를 반환합니다.

    Returns:
        캐시 히트율, 캐시 미스 수, 저장된 키 수 등
    """
    cache: FakeCache = ctx.lifespan_context["cache"]
    db: FakeDatabase = ctx.lifespan_context["db"]

    return {
        "cache": cache.stats,
        "database": {
            "connected": db.connected,
            "query_count": db._query_count,
        }
    }


@mcp.tool()
async def compute_with_cache(value: str, ctx: Context) -> dict:
    """
    값을 계산하고 결과를 캐시에 저장합니다.
    다음 호출 시 캐시에서 즉시 반환합니다.

    Args:
        value: 계산할 값

    Returns:
        계산 결과와 캐시 상태
    """
    cache: FakeCache = ctx.lifespan_context["cache"]
    cache_key = f"computed:{value}"

    # 캐시 확인
    cached_result = await cache.get(cache_key)
    if cached_result is not None:
        await ctx.info(f"캐시 히트! '{value}' 결과를 캐시에서 반환")
        return {**cached_result, "from_cache": True}

    # "무거운" 계산 시뮬레이션
    await ctx.info(f"'{value}' 계산 중 (캐시 미스)...")
    await asyncio.sleep(0.2)

    result = {
        "input": value,
        "length": len(value),
        "uppercase": value.upper(),
        "reversed": value[::-1],
        "word_count": len(value.split()),
        "from_cache": False,
    }

    # 결과 캐시 저장
    await cache.set(cache_key, result, ttl_seconds=30)
    await ctx.info(f"계산 완료, 캐시에 저장됨 (TTL: 30초)")

    return result


if __name__ == "__main__":
    print("Lifespan 예제 서버 시작...")
    print("서버 시작 시 DB와 캐시가 초기화됩니다.")
    mcp.run()
