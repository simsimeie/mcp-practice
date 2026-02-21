"""
================================================================================
FastMCP 고급 02: 서버 생명주기 관리 (Lifespan)
================================================================================

목표: 서버 시작/종료 시 초기화 및 정리 작업을 수행하는 방법을 배웁니다.

Lifespan은 서버의 생명주기를 관리합니다:
  ┌─────────────────────────────────────┐
  │  서버 시작                           │
  │    ↓                                │
  │  lifespan 함수 실행 (yield 이전)     │
  │    ↓                                │
  │  yield (서버가 요청 처리 시작)        │
  │    ↓                                │
  │  서버 종료 신호 수신                  │
  │    ↓                                │
  │  lifespan 함수 재개 (yield 이후)     │
  │    ↓                                │
  │  서버 종료 완료                       │
  └─────────────────────────────────────┘

활용 사례:
  - 데이터베이스 연결 풀 초기화/정리
  - 캐시 워밍업 (미리 데이터 로드)
  - 외부 서비스 연결 설정
  - 백그라운드 작업 시작/중지
  - 임시 파일 생성/삭제

================================================================================
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Optional, Any
from fastmcp import FastMCP, Context


# ============================================================
# 1. 백그라운드 작업 클래스
# ============================================================
# Lifespan에서 백그라운드 태스크를 관리하는 방법을 보여줍니다.

class MetricsCollector:
    """
    서버 메트릭을 수집하는 백그라운드 서비스

    서버가 실행되는 동안 주기적으로 메트릭을 수집합니다.
    """

    def __init__(self):
        self._metrics: dict[str, int] = {
            "tool_calls": 0,
            "resource_reads": 0,
            "errors": 0,
        }
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """백그라운드 수집 시작"""
        self._running = True
        # 백그라운드에서 주기적으로 실행될 태스크 생성
        self._task = asyncio.create_task(self._collect_loop())
        print("[MetricsCollector] 메트릭 수집 시작")

    async def stop(self) -> None:
        """백그라운드 수집 중지"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        print("[MetricsCollector] 메트릭 수집 중지")

    async def _collect_loop(self) -> None:
        """주기적으로 메트릭을 수집하는 루프"""
        while self._running:
            # 실제로는 CPU, 메모리 사용량 등을 수집
            await asyncio.sleep(60)  # 60초마다 수집

    def increment(self, metric: str) -> None:
        """메트릭 값 증가"""
        if metric in self._metrics:
            self._metrics[metric] += 1

    def get_metrics(self) -> dict:
        """현재 메트릭 반환"""
        return dict(self._metrics)


class ApplicationCache:
    """
    워밍업이 필요한 캐시 (시뮬레이션)

    서버 시작 시 자주 사용되는 데이터를 미리 로드합니다.
    """

    def __init__(self):
        self._cache: dict[str, Any] = {}
        self._warmed_up = False

    async def warm_up(self) -> None:
        """캐시 워밍업 - 자주 쓰이는 데이터 미리 로드"""
        print("[Cache] 캐시 워밍업 시작...")

        # 시뮬레이션: 실제로는 DB에서 데이터 조회
        await asyncio.sleep(0.1)  # 데이터 로드 시뮬레이션

        self._cache["hot_data_1"] = {"type": "설정", "value": "production"}
        self._cache["hot_data_2"] = {"type": "사용자", "value": {"count": 1000}}
        self._cache["hot_data_3"] = {"type": "통계", "value": {"daily_active": 500}}

        self._warmed_up = True
        print(f"[Cache] 캐시 워밍업 완료! {len(self._cache)}개 항목 로드됨")

    async def clear(self) -> None:
        """캐시 정리"""
        self._cache.clear()
        self._warmed_up = False
        print("[Cache] 캐시 정리 완료")

    def get(self, key: str) -> Optional[Any]:
        return self._cache.get(key)

    def is_warmed_up(self) -> bool:
        return self._warmed_up


# ============================================================
# 2. 복잡한 Lifespan 함수
# ============================================================

@asynccontextmanager
async def app_lifespan(server: FastMCP):
    """
    애플리케이션 생명주기 관리

    여러 서비스의 초기화 및 정리를 순서대로 처리합니다.
    """
    print("=" * 50)
    print("서버 시작 시퀀스 시작")
    print("=" * 50)

    # 1단계: 서비스 객체 생성
    metrics = MetricsCollector()
    cache = ApplicationCache()

    try:
        # 2단계: 서비스 초기화 (순서 중요!)
        print("\n[1/3] 메트릭 수집기 시작...")
        await metrics.start()

        print("[2/3] 캐시 워밍업...")
        await cache.warm_up()

        print("[3/3] 초기화 완료!\n")

        # 3단계: yield - 서버가 실행되는 동안 이 상태 유지
        # yield로 반환된 값은 ctx.lifespan_context로 접근 가능
        yield {
            "metrics": metrics,
            "cache": cache,
            "startup_time": asyncio.get_event_loop().time()
        }

    except Exception as e:
        # 초기화 중 오류 발생 시 처리
        print(f"서버 초기화 실패: {e}")
        raise

    finally:
        # 4단계: 종료 시 정리 (finally 블록으로 항상 실행됨)
        print("\n" + "=" * 50)
        print("서버 종료 시퀀스 시작")
        print("=" * 50)

        print("\n[1/2] 백그라운드 작업 중지...")
        await metrics.stop()

        print("[2/2] 캐시 정리...")
        await cache.clear()

        print("\n서버가 안전하게 종료되었습니다.")
        print("=" * 50)


# ============================================================
# 3. Lifespan을 활용하는 서버
# ============================================================
mcp = FastMCP(
    name="Lifespan 예제 서버",
    lifespan=app_lifespan
)


@mcp.tool()
async def get_server_status(ctx: Context) -> dict:
    """
    서버의 현재 상태와 메트릭을 반환합니다.

    Args:
        ctx: MCP Context
    """
    metrics: MetricsCollector = ctx.lifespan_context["metrics"]
    cache: ApplicationCache = ctx.lifespan_context["cache"]
    startup_time: float = ctx.lifespan_context["startup_time"]

    # 이 도구 호출을 메트릭에 기록
    metrics.increment("tool_calls")

    current_time = asyncio.get_event_loop().time()
    uptime_seconds = current_time - startup_time

    return {
        "상태": "실행중",
        "가동시간": f"{uptime_seconds:.1f}초",
        "메트릭": metrics.get_metrics(),
        "캐시_워밍업_완료": cache.is_warmed_up()
    }


@mcp.tool()
async def get_cached_data(key: str, ctx: Context) -> dict:
    """
    워밍업된 캐시에서 데이터를 조회합니다.

    사용 가능한 키: hot_data_1, hot_data_2, hot_data_3

    Args:
        key: 조회할 캐시 키
        ctx: MCP Context
    """
    cache: ApplicationCache = ctx.lifespan_context["cache"]
    metrics: MetricsCollector = ctx.lifespan_context["metrics"]

    metrics.increment("resource_reads")

    data = cache.get(key)

    if data is None:
        metrics.increment("errors")
        return {
            "found": False,
            "error": f"캐시 키 '{key}'를 찾을 수 없습니다",
            "available_keys": ["hot_data_1", "hot_data_2", "hot_data_3"]
        }

    return {
        "found": True,
        "key": key,
        "data": data
    }


@mcp.tool()
async def simulate_error(ctx: Context) -> dict:
    """
    오류 상황을 시뮬레이션합니다. (메트릭 테스트용)

    Args:
        ctx: MCP Context
    """
    metrics: MetricsCollector = ctx.lifespan_context["metrics"]
    metrics.increment("errors")
    metrics.increment("tool_calls")

    return {"결과": "오류 메트릭이 증가했습니다", "현재_메트릭": metrics.get_metrics()}


# ============================================================
# 4. 간단한 Lifespan 예제 (참고용)
# ============================================================
# 더 간단한 형태의 lifespan (단일 서비스용)

@asynccontextmanager
async def simple_lifespan(server: FastMCP):
    """가장 간단한 형태의 Lifespan"""
    print("시작!")
    # 간단한 설정만 yield
    yield {"debug_mode": True, "version": "1.0.0"}
    print("종료!")


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("Lifespan 예제 서버를 시작합니다...")
    print("서버 시작 시 메트릭 수집기와 캐시가 초기화됩니다.")
    print()
    mcp.run()
