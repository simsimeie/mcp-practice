"""
================================================================================
FastMCP 고급 04: 미들웨어 패턴
================================================================================

목표: 도구 호출을 감싸는 미들웨어 패턴을 배웁니다.

미들웨어(Middleware)는 도구가 실행되기 전/후에 공통 로직을 처리합니다.

미들웨어 활용 사례:
  - 인증/인가: API 키 검증, 권한 확인
  - 로깅: 모든 도구 호출 기록
  - 속도 제한(Rate Limiting): 과도한 요청 차단
  - 응답 변환: 결과 형식 변환
  - 오류 처리: 공통 오류 처리 로직

FastMCP에서 미들웨어 구현 방법:
  1. 래퍼 함수: 도구를 감싸는 함수
  2. 데코레이터 패턴: 재사용 가능한 미들웨어
  3. Lifespan + Context: 상태 기반 미들웨어

================================================================================
"""

import time
import asyncio
import functools
from typing import Callable, Any
from contextlib import asynccontextmanager
from fastmcp import FastMCP, Context


# ============================================================
# 1. 함수형 미들웨어 (데코레이터 패턴)
# ============================================================
# 도구 함수를 감싸는 데코레이터로 공통 로직을 추가합니다.

def log_calls(func: Callable) -> Callable:
    """
    도구 호출을 로깅하는 데코레이터 (동기 버전)

    사용법:
        @mcp.tool()
        @log_calls
        def my_tool(...):
            ...
    """
    @functools.wraps(func)  # 원래 함수의 이름과 docstring 유지
    def wrapper(*args, **kwargs):
        func_name = func.__name__
        print(f"[LOG] 도구 호출: {func_name}, 인자: args={args}, kwargs={kwargs}")
        start = time.time()
        try:
            result = func(*args, **kwargs)
            elapsed = time.time() - start
            print(f"[LOG] 도구 완료: {func_name}, 소요: {elapsed:.3f}초")
            return result
        except Exception as e:
            elapsed = time.time() - start
            print(f"[LOG] 도구 오류: {func_name}, 오류: {e}, 소요: {elapsed:.3f}초")
            raise
    return wrapper


def validate_positive(param_name: str):
    """
    특정 파라미터가 양수인지 검증하는 데코레이터 팩토리

    사용법:
        @mcp.tool()
        @validate_positive("amount")
        def withdraw(amount: float, ...):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            value = kwargs.get(param_name)
            if value is not None and value <= 0:
                raise ValueError(f"'{param_name}'은 양수여야 합니다. 입력값: {value}")
            return func(*args, **kwargs)
        return wrapper
    return decorator


# 데코레이터를 사용한 도구 정의
mcp = FastMCP("미들웨어 예제 서버")

@mcp.tool()
@log_calls
def calculate_area(width: float, height: float) -> float:
    """
    직사각형의 넓이를 계산합니다.
    @log_calls 데코레이터로 호출이 자동으로 로깅됩니다.

    Args:
        width: 가로 길이
        height: 세로 길이
    """
    return width * height


@mcp.tool()
@validate_positive("amount")
@log_calls
def process_payment(amount: float, currency: str = "KRW") -> dict:
    """
    결제를 처리합니다.
    amount는 양수여야 하며 (validate_positive), 호출이 로깅됩니다 (log_calls).

    Args:
        amount: 결제 금액 (양수여야 함)
        currency: 통화 코드 (기본값: KRW)
    """
    return {
        "success": True,
        "amount": amount,
        "currency": currency,
        "transaction_id": f"txn_{int(time.time())}"
    }


# ============================================================
# 2. 속도 제한(Rate Limiting) 미들웨어
# ============================================================

class RateLimiter:
    """
    도구 호출 속도를 제한하는 클래스

    일정 시간 내에 최대 N번만 호출할 수 있게 제한합니다.
    """

    def __init__(self, max_calls: int, period_seconds: float):
        self.max_calls = max_calls        # 최대 호출 횟수
        self.period = period_seconds      # 시간 창(초)
        self._calls: dict[str, list[float]] = {}  # {도구이름: [호출시간들]}

    def is_allowed(self, tool_name: str) -> tuple[bool, dict]:
        """
        호출이 허용되는지 확인합니다.

        Returns:
            (허용여부, 제한정보 딕셔너리)
        """
        now = time.time()

        # 이 도구의 호출 기록 가져오기
        if tool_name not in self._calls:
            self._calls[tool_name] = []

        # 시간 창 이전의 오래된 기록 제거
        self._calls[tool_name] = [
            t for t in self._calls[tool_name]
            if now - t < self.period
        ]

        current_count = len(self._calls[tool_name])

        if current_count >= self.max_calls:
            # 다음 허용까지 남은 시간 계산
            oldest_call = self._calls[tool_name][0]
            wait_time = self.period - (now - oldest_call)
            return False, {
                "허용": False,
                "이유": f"{self.period}초 내 최대 {self.max_calls}번 호출 가능",
                "현재_호출수": current_count,
                "재시도_가능_시간": f"{wait_time:.1f}초 후"
            }

        # 호출 기록 추가
        self._calls[tool_name].append(now)
        remaining = self.max_calls - current_count - 1

        return True, {
            "허용": True,
            "남은_호출수": remaining,
            "초기화까지": f"{self.period}초"
        }


@asynccontextmanager
async def middleware_lifespan(server: FastMCP):
    """미들웨어 서비스들을 초기화하는 Lifespan"""
    rate_limiter = RateLimiter(max_calls=5, period_seconds=60)  # 분당 5회

    yield {
        "rate_limiter": rate_limiter,
        "request_count": {"total": 0, "success": 0, "blocked": 0}
    }


# rate limiting이 적용된 새 서버 (같은 mcp 인스턴스 사용)
mcp_with_rl = FastMCP(
    name="속도제한 예제 서버",
    lifespan=middleware_lifespan
)


@mcp_with_rl.tool()
async def rate_limited_search(query: str, ctx: Context) -> dict:
    """
    속도 제한이 적용된 검색 도구입니다.
    60초 내에 최대 5번만 호출할 수 있습니다.

    Args:
        query: 검색 쿼리
        ctx: MCP Context
    """
    rate_limiter: RateLimiter = ctx.lifespan_context["rate_limiter"]
    counters: dict = ctx.lifespan_context["request_count"]

    counters["total"] += 1

    # 속도 제한 확인
    allowed, info = rate_limiter.is_allowed("rate_limited_search")

    if not allowed:
        counters["blocked"] += 1
        await ctx.warning(f"속도 제한으로 차단됨: {info}")
        return {"success": False, **info}

    counters["success"] += 1
    await ctx.info(f"검색 실행: '{query}' (남은 호출: {info['남은_호출수']})")

    # 실제 검색 로직 (시뮬레이션)
    await asyncio.sleep(0.1)

    return {
        "success": True,
        "query": query,
        "results": [f"결과_{i}: {query}에 관한 항목 {i}" for i in range(1, 4)],
        "rate_limit_info": info
    }


@mcp_with_rl.tool()
async def get_request_stats(ctx: Context) -> dict:
    """
    요청 통계를 반환합니다.

    Args:
        ctx: MCP Context
    """
    counters: dict = ctx.lifespan_context["request_count"]
    return {"요청_통계": counters}


# ============================================================
# 3. 인증 미들웨어 패턴
# ============================================================
# 실제 환경에서 API 키나 토큰을 검증하는 패턴

# 유효한 API 키 목록 (실제로는 DB나 환경변수에서 로드)
VALID_API_KEYS = {"sk-test-1234", "sk-prod-5678", "sk-dev-9999"}

def require_api_key(func: Callable) -> Callable:
    """
    API 키 인증을 요구하는 데코레이터

    실제 MCP에서는 클라이언트가 API 키를 도구 인자로 전달하거나
    환경변수를 통해 전달합니다.
    """
    @functools.wraps(func)
    def wrapper(*args, api_key: str = "", **kwargs):
        if not api_key:
            raise ValueError("API 키가 필요합니다. api_key 인자를 제공해주세요.")

        if api_key not in VALID_API_KEYS:
            raise PermissionError(f"유효하지 않은 API 키입니다: '{api_key}'")

        # 인증 성공 시 api_key 인자 없이 원래 함수 호출
        return func(*args, **kwargs)
    return wrapper


@mcp.tool()
@require_api_key
def protected_operation(data: str, api_key: str) -> dict:
    """
    인증이 필요한 보호된 작업입니다.

    유효한 API 키 (테스트용): sk-test-1234, sk-prod-5678, sk-dev-9999

    Args:
        data: 처리할 데이터
        api_key: 인증용 API 키
    """
    return {
        "success": True,
        "processed": data.upper(),
        "message": "인증된 작업이 완료되었습니다"
    }


# ============================================================
# 4. 응답 변환 미들웨어
# ============================================================

def add_metadata(func: Callable) -> Callable:
    """
    모든 응답에 메타데이터를 추가하는 데코레이터
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)

        # 결과가 딕셔너리인 경우 메타데이터 추가
        if isinstance(result, dict):
            result["_metadata"] = {
                "tool": func.__name__,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "version": "1.0.0"
            }
        return result
    return wrapper


@mcp.tool()
@add_metadata
@log_calls
def get_product_info(product_id: str) -> dict:
    """
    상품 정보를 반환합니다.
    @add_metadata로 메타데이터가 자동으로 추가되고,
    @log_calls로 호출이 로깅됩니다.

    Args:
        product_id: 상품 ID (예: "p001", "p002")
    """
    products = {
        "p001": {"이름": "노트북", "가격": 1200000},
        "p002": {"이름": "마우스", "가격": 35000},
    }

    product = products.get(product_id)
    if not product:
        raise ValueError(f"상품 '{product_id}'를 찾을 수 없습니다")

    return {"상품ID": product_id, **product}


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    import sys

    print("미들웨어 예제 서버")
    print()
    print("제공하는 서버:")
    print("  1. mcp (기본 서버): 데코레이터 미들웨어 예시")
    print("  2. mcp_with_rl (속도제한 서버): Rate Limiting 예시")
    print()

    # 어떤 서버를 실행할지 선택 (기본: 기본 서버)
    server_choice = sys.argv[1] if len(sys.argv) > 1 else "basic"

    if server_choice == "rl":
        print("속도제한 서버를 실행합니다...")
        mcp_with_rl.run()
    else:
        print("기본 서버를 실행합니다...")
        print()
        print("제공하는 도구:")
        print("  calculate_area    - 로깅 데코레이터")
        print("  process_payment   - 로깅 + 양수 검증")
        print("  protected_op      - API 키 인증")
        print("  get_product_info  - 로깅 + 메타데이터 추가")
        mcp.run()
