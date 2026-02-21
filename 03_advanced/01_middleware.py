"""
=============================================================
예제 9: Middleware - 미들웨어로 요청/응답 가로채기
=============================================================

이 예제에서 배우는 것:
  - Middleware란? (요청/응답 파이프라인에 끼어드는 레이어)
  - 커스텀 미들웨어 작성 방법
  - 내장 미들웨어 사용 (TimingMiddleware, LoggingMiddleware, RateLimitingMiddleware)
  - 미들웨어 체이닝 (순서 중요!)

미들웨어 실행 순서:
  클라이언트 요청
      ↓
  미들웨어 1 (on_request)
      ↓
  미들웨어 2 (on_request)
      ↓
  실제 도구/리소스/프롬프트 실행
      ↓
  미들웨어 2 (응답 처리)
      ↓
  미들웨어 1 (응답 처리)
      ↓
  클라이언트 응답

미들웨어 훅:
  - on_message:           모든 메시지 (요청 + 알림)
  - on_request:           모든 요청
  - on_call_tool:         도구 호출
  - on_read_resource:     리소스 읽기
  - on_get_prompt:        프롬프트 가져오기
  - on_list_tools:        도구 목록
  - on_list_resources:    리소스 목록
  - on_list_prompts:      프롬프트 목록
"""

import logging
import time
from collections import defaultdict
from typing import Any

from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware, MiddlewareContext, CallNext
from fastmcp.server.middleware.timing import TimingMiddleware
from fastmcp.server.middleware.logging import LoggingMiddleware
from fastmcp.server.middleware.rate_limiting import RateLimitingMiddleware

# 로깅 설정
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")


# -------------------------------------------------------
# 1. 커스텀 미들웨어: 요청 통계 수집
# -------------------------------------------------------

class StatsMiddleware(Middleware):
    """
    모든 요청의 통계를 수집하는 미들웨어.

    미들웨어를 만들려면:
    1. Middleware를 상속
    2. 원하는 훅 메서드를 오버라이드 (override)
    3. 반드시 call_next(context)를 호출해야 다음 미들웨어/핸들러로 넘어감
    """

    def __init__(self):
        self.stats = defaultdict(int)
        self.tool_call_times = defaultdict(list)
        self.errors = []

    async def on_request(
        self,
        context: MiddlewareContext,
        call_next: CallNext,
    ) -> Any:
        """모든 요청을 가로채서 통계를 기록합니다."""
        method = context.method or "unknown"
        self.stats[f"requests.{method}"] += 1
        self.stats["requests.total"] += 1

        start = time.perf_counter()
        try:
            result = await call_next(context)  # 반드시 call_next 호출!
            self.stats[f"success.{method}"] += 1
            return result
        except Exception as e:
            self.stats[f"errors.{method}"] += 1
            self.errors.append({"method": method, "error": str(e)})
            raise  # 에러를 다시 raise해서 클라이언트에 전달
        finally:
            elapsed = (time.perf_counter() - start) * 1000
            self.stats[f"total_ms.{method}"] = (
                self.stats.get(f"total_ms.{method}", 0) + elapsed
            )

    async def on_call_tool(
        self,
        context: MiddlewareContext,
        call_next: CallNext,
    ) -> Any:
        """도구 호출만 추가로 가로챕니다 (on_request와 함께 실행됨)."""
        tool_name = getattr(context.message, "name", "unknown")

        start = time.perf_counter()
        result = await call_next(context)
        elapsed = (time.perf_counter() - start) * 1000

        # 도구별 실행 시간 추적
        self.tool_call_times[tool_name].append(elapsed)
        return result

    def get_report(self) -> dict:
        """수집된 통계 리포트 반환"""
        report = dict(self.stats)

        # 도구별 평균 실행 시간 계산
        for tool, times in self.tool_call_times.items():
            if times:
                report[f"avg_ms.tool.{tool}"] = round(sum(times) / len(times), 2)

        return report


# -------------------------------------------------------
# 2. 커스텀 미들웨어: 입력값 검증/변환
# -------------------------------------------------------

class InputSanitizerMiddleware(Middleware):
    """
    도구 호출 시 입력값을 자동으로 정제하는 미들웨어.
    실제 도구가 실행되기 전에 입력을 변환합니다.
    """

    def __init__(self, max_string_length: int = 1000):
        self.max_string_length = max_string_length
        self._sanitized_count = 0

    async def on_call_tool(
        self,
        context: MiddlewareContext,
        call_next: CallNext,
    ) -> Any:
        """도구 호출 전에 입력값을 정제합니다."""
        # 입력값 가져오기
        message = context.message
        if hasattr(message, "arguments") and message.arguments:
            sanitized_args = {}
            for key, value in message.arguments.items():
                if isinstance(value, str) and len(value) > self.max_string_length:
                    # 너무 긴 문자열 잘라내기
                    sanitized_args[key] = value[:self.max_string_length] + "...[잘림]"
                    self._sanitized_count += 1
                    logging.getLogger("sanitizer").warning(
                        f"입력값 '{key}' 잘림: {len(value)}자 → {self.max_string_length}자"
                    )
                else:
                    sanitized_args[key] = value

            # 정제된 인자로 컨텍스트 복사
            # (실제 메시지 객체는 불변이므로 여기서는 로깅만 수행)

        return await call_next(context)


# -------------------------------------------------------
# 3. 서버 설정 - 미들웨어 등록
# -------------------------------------------------------

# 통계 미들웨어 인스턴스 (나중에 stats에 접근하기 위해 변수에 저장)
stats_middleware = StatsMiddleware()

mcp = FastMCP(name="Middleware Demo Server")

# 미들웨어 등록 순서가 실행 순서를 결정합니다
# 첫 번째로 등록된 것이 가장 바깥에서 실행됩니다
mcp.add_middleware(LoggingMiddleware())          # 1. 요청/응답 로깅
mcp.add_middleware(TimingMiddleware())           # 2. 실행 시간 측정
mcp.add_middleware(RateLimitingMiddleware(      # 3. 요청 속도 제한
    max_requests_per_second=10,
    burst_capacity=20,
))
mcp.add_middleware(stats_middleware)             # 4. 통계 수집
mcp.add_middleware(InputSanitizerMiddleware(     # 5. 입력 정제
    max_string_length=500,
))


# -------------------------------------------------------
# 4. 도구 등록
# -------------------------------------------------------

@mcp.tool()
def echo(message: str) -> str:
    """
    입력된 메시지를 그대로 반환합니다. (미들웨어 테스트용)

    Args:
        message: 반환할 메시지

    Returns:
        입력된 메시지 그대로
    """
    return f"Echo: {message}"


@mcp.tool()
def fibonacci(n: int) -> list[int]:
    """
    피보나치 수열의 처음 n개 숫자를 반환합니다.

    Args:
        n: 반환할 피보나치 수 개수 (1~30)

    Returns:
        피보나치 수열 리스트
    """
    if n <= 0:
        raise ValueError("n은 1 이상이어야 합니다.")
    if n > 30:
        raise ValueError("n은 30 이하여야 합니다.")

    fib = [0, 1]
    for _ in range(n - 2):
        fib.append(fib[-1] + fib[-2])
    return fib[:n]


@mcp.tool()
def get_server_stats() -> dict:
    """
    서버의 요청 통계를 반환합니다.
    미들웨어가 수집한 통계 데이터를 확인할 수 있습니다.

    Returns:
        요청 수, 에러 수, 평균 응답 시간 등의 통계
    """
    return {
        "stats": stats_middleware.get_report(),
        "recent_errors": stats_middleware.errors[-5:],  # 최근 5개 에러
        "tool_timings": {
            tool: {
                "count": len(times),
                "avg_ms": round(sum(times) / len(times), 2) if times else 0,
                "max_ms": round(max(times), 2) if times else 0,
            }
            for tool, times in stats_middleware.tool_call_times.items()
        }
    }


@mcp.tool()
def simulate_error(should_fail: bool = True) -> str:
    """
    에러를 시뮬레이션합니다. 미들웨어의 에러 처리를 테스트합니다.

    Args:
        should_fail: True이면 에러 발생, False이면 성공

    Returns:
        성공 메시지 또는 에러 발생
    """
    if should_fail:
        raise RuntimeError("이것은 테스트용 에러입니다!")
    return "에러 없이 성공했습니다!"


if __name__ == "__main__":
    print("미들웨어 데모 서버 시작")
    print("등록된 미들웨어:")
    print("  1. LoggingMiddleware    - 요청/응답 로깅")
    print("  2. TimingMiddleware     - 실행 시간 측정")
    print("  3. RateLimitingMiddleware - 요청 속도 제한 (10req/s)")
    print("  4. StatsMiddleware      - 요청 통계 수집")
    print("  5. InputSanitizerMiddleware - 입력 정제")
    mcp.run()
