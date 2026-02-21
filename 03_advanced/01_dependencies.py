"""
================================================================================
FastMCP 고급 01: 의존성 주입 (Dependencies)
================================================================================

목표: 의존성 주입 패턴을 사용하여 서비스 레이어를 구성하는 방법을 배웁니다.

의존성 주입(Dependency Injection)이란?
  - 객체가 필요한 의존성을 직접 생성하지 않고 외부에서 주입받는 패턴
  - 테스트가 쉬워지고 코드 재사용성이 높아짐
  - FastMCP에서는 서비스 객체를 여러 도구에서 공유할 때 유용

이 파일에서 보여주는 패턴:
  1. 서비스 클래스 정의
  2. 서버 상태(state)를 통한 서비스 공유
  3. Lifespan과 연계한 의존성 관리

================================================================================
"""

from contextlib import asynccontextmanager
from typing import Any
from fastmcp import FastMCP, Context


# ============================================================
# 1. 서비스 클래스 정의
# ============================================================
# 도구들이 공통으로 사용할 서비스를 클래스로 정의합니다.
# 이 서비스들은 한 번만 생성되고 여러 도구에서 재사용됩니다.

class DatabaseService:
    """
    데이터베이스 서비스 클래스 (시뮬레이션)

    실제 환경에서는 asyncpg, SQLAlchemy 등을 사용합니다.
    여기서는 딕셔너리로 간단히 시뮬레이션합니다.
    """

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self._data: dict[str, Any] = {}  # 인메모리 저장소 (시뮬레이션)
        self._connected = False

    async def connect(self) -> None:
        """데이터베이스 연결"""
        # 실제로는: self._pool = await asyncpg.create_pool(self.connection_string)
        self._connected = True
        print(f"[DB] 연결됨: {self.connection_string}")

    async def disconnect(self) -> None:
        """데이터베이스 연결 해제"""
        self._connected = False
        print("[DB] 연결 해제됨")

    async def get(self, key: str) -> Any:
        """데이터 조회"""
        if not self._connected:
            raise RuntimeError("데이터베이스에 연결되지 않았습니다")
        return self._data.get(key)

    async def set(self, key: str, value: Any) -> None:
        """데이터 저장"""
        if not self._connected:
            raise RuntimeError("데이터베이스에 연결되지 않았습니다")
        self._data[key] = value

    async def list_all(self) -> dict:
        """모든 데이터 조회"""
        return dict(self._data)


class CacheService:
    """
    캐시 서비스 클래스 (시뮬레이션)

    실제 환경에서는 Redis, Memcached 등을 사용합니다.
    """

    def __init__(self, ttl_seconds: int = 300):
        self._cache: dict[str, Any] = {}
        self._ttl = ttl_seconds
        self._hits = 0
        self._misses = 0

    def get(self, key: str) -> Any:
        """캐시에서 값 조회"""
        value = self._cache.get(key)
        if value is not None:
            self._hits += 1
        else:
            self._misses += 1
        return value

    def set(self, key: str, value: Any) -> None:
        """캐시에 값 저장"""
        self._cache[key] = value

    def invalidate(self, key: str) -> bool:
        """캐시에서 항목 삭제"""
        if key in self._cache:
            del self._cache[key]
            return True
        return False

    def get_stats(self) -> dict:
        """캐시 통계"""
        total = self._hits + self._misses
        return {
            "적중": self._hits,
            "미적중": self._misses,
            "적중률": f"{self._hits / total * 100:.1f}%" if total > 0 else "0%",
            "캐시_크기": len(self._cache)
        }


# ============================================================
# 2. Lifespan으로 서비스 초기화
# ============================================================
# Lifespan 컨텍스트 매니저에서 서비스를 초기화하고
# yield로 도구들이 접근할 수 있게 합니다.

@asynccontextmanager
async def lifespan(server: FastMCP):
    """
    서버 생명주기 관리:
    - 시작 시: 서비스 초기화 및 연결
    - 종료 시: 연결 해제 및 정리
    """
    print("서버 시작 중...")

    # 서비스 인스턴스 생성
    db = DatabaseService("postgresql://localhost/myapp")
    cache = CacheService(ttl_seconds=300)

    # 데이터베이스 연결
    await db.connect()

    # 초기 데이터 설정 (씨드 데이터)
    await db.set("user:1", {"이름": "김철수", "이메일": "kim@example.com"})
    await db.set("user:2", {"이름": "이영희", "이메일": "lee@example.com"})
    await db.set("product:1", {"이름": "노트북", "가격": 1200000})

    print("서비스 초기화 완료!")

    # yield: 서버가 실행되는 동안 이 상태를 유지
    # yield로 반환된 딕셔너리는 Context.lifespan_context로 접근 가능
    yield {
        "db": db,
        "cache": cache,
        "config": {
            "app_name": "FastMCP 의존성 예제",
            "version": "1.0.0"
        }
    }

    # 서버 종료 시 정리
    print("서버 종료 중...")
    await db.disconnect()
    print("정리 완료!")


# ============================================================
# 3. Lifespan을 사용하는 FastMCP 서버
# ============================================================
mcp = FastMCP(
    name="의존성 주입 예제 서버",
    lifespan=lifespan  # lifespan 함수 등록
)


# ============================================================
# 4. lifespan_context에서 서비스 사용하기
# ============================================================
# ctx.lifespan_context에서 lifespan이 yield한 값에 접근합니다.

@mcp.tool()
async def get_user(user_id: str, ctx: Context) -> dict:
    """
    데이터베이스에서 사용자를 조회합니다.
    캐시가 있으면 캐시에서, 없으면 DB에서 조회합니다.

    Args:
        user_id: 조회할 사용자 ID (예: "1", "2")
        ctx: MCP Context (lifespan_context 포함)
    """
    # lifespan_context에서 서비스 가져오기
    db: DatabaseService = ctx.lifespan_context["db"]
    cache: CacheService = ctx.lifespan_context["cache"]

    cache_key = f"user:{user_id}"

    # 1. 캐시 먼저 확인
    cached = cache.get(cache_key)
    if cached:
        await ctx.debug(f"캐시 적중: {cache_key}")
        return {"source": "cache", "data": cached}

    # 2. 캐시 미적중 → DB 조회
    await ctx.debug(f"캐시 미적중, DB 조회: {cache_key}")
    data = await db.get(cache_key)

    if not data:
        return {"error": f"사용자 ID '{user_id}'를 찾을 수 없습니다"}

    # 3. 결과를 캐시에 저장
    cache.set(cache_key, data)
    await ctx.info(f"사용자 조회 성공: {cache_key}")

    return {"source": "database", "data": data}


@mcp.tool()
async def save_user(user_id: str, name: str, email: str, ctx: Context) -> dict:
    """
    새 사용자를 데이터베이스에 저장합니다.

    Args:
        user_id: 사용자 ID
        name: 사용자 이름
        email: 이메일 주소
        ctx: MCP Context
    """
    db: DatabaseService = ctx.lifespan_context["db"]
    cache: CacheService = ctx.lifespan_context["cache"]

    user_data = {"이름": name, "이메일": email}
    cache_key = f"user:{user_id}"

    # DB에 저장
    await db.set(cache_key, user_data)

    # 기존 캐시 무효화 (데이터가 변경되었으므로)
    cache.invalidate(cache_key)

    await ctx.info(f"사용자 저장 완료: {cache_key}")

    return {
        "성공": True,
        "사용자ID": user_id,
        "저장된_데이터": user_data
    }


@mcp.tool()
async def get_cache_stats(ctx: Context) -> dict:
    """
    캐시 사용 통계를 반환합니다.

    Args:
        ctx: MCP Context
    """
    cache: CacheService = ctx.lifespan_context["cache"]
    return {
        "캐시_통계": cache.get_stats()
    }


@mcp.tool()
async def list_all_data(ctx: Context) -> dict:
    """
    데이터베이스의 모든 데이터를 조회합니다.

    Args:
        ctx: MCP Context
    """
    db: DatabaseService = ctx.lifespan_context["db"]
    config = ctx.lifespan_context["config"]

    all_data = await db.list_all()

    return {
        "앱_정보": config,
        "데이터": all_data,
        "총_항목수": len(all_data)
    }


@mcp.resource("app://config")
async def get_config(ctx: Context) -> dict:
    """
    앱 설정을 반환합니다.
    리소스에서도 lifespan_context를 활용할 수 있습니다.
    """
    config = ctx.lifespan_context["config"]
    return config


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("의존성 주입 예제 서버를 시작합니다...")
    print()
    print("이 서버는 시작 시 DatabaseService와 CacheService를 초기화합니다.")
    print()
    print("제공하는 도구:")
    print("  get_user        - 사용자 조회 (캐시 + DB 패턴)")
    print("  save_user       - 사용자 저장 (캐시 무효화 패턴)")
    print("  get_cache_stats - 캐시 통계")
    print("  list_all_data   - 전체 데이터 조회")
    print()
    print("제공하는 리소스:")
    print("  app://config    - 앱 설정")
    mcp.run()
