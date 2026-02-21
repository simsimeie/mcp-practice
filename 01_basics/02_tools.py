"""
=============================================================
예제 2: Tools (도구) - 다양한 도구 만들기
=============================================================

이 예제에서 배우는 것:
  - 다양한 타입의 파라미터 사용 (str, int, float, bool, list, Optional)
  - 도구에 메타데이터 추가 (tags, annotations)
  - 도구 설명을 상세하게 작성하는 방법
  - 비동기(async) 도구 만들기
  - 여러 값을 반환하는 도구

Tool은 AI가 직접 호출할 수 있는 함수입니다.
AI는 docstring을 보고 언제 어떤 도구를 써야 할지 결정합니다.
따라서 docstring을 명확하게 작성하는 것이 매우 중요합니다!
"""

import asyncio
import math
import random
from typing import Optional

from fastmcp import FastMCP

mcp = FastMCP(name="Tools Demo Server")


# -------------------------------------------------------
# 기본 타입 파라미터
# -------------------------------------------------------

@mcp.tool()
def calculate_bmi(weight_kg: float, height_m: float) -> dict:
    """
    BMI(체질량지수)를 계산하고 체중 상태를 분류합니다.

    Args:
        weight_kg: 체중 (킬로그램 단위, 예: 70.5)
        height_m: 키 (미터 단위, 예: 1.75)

    Returns:
        BMI 값과 체중 상태가 담긴 딕셔너리
    """
    if height_m <= 0 or weight_kg <= 0:
        raise ValueError("체중과 키는 양수여야 합니다.")

    bmi = weight_kg / (height_m ** 2)

    # BMI 분류 (WHO 기준)
    if bmi < 18.5:
        status = "저체중"
    elif bmi < 25.0:
        status = "정상"
    elif bmi < 30.0:
        status = "과체중"
    else:
        status = "비만"

    return {
        "bmi": round(bmi, 2),
        "status": status,
        "weight_kg": weight_kg,
        "height_m": height_m,
    }


# -------------------------------------------------------
# Optional 파라미터 (선택적 입력값)
# -------------------------------------------------------

@mcp.tool()
def format_price(
    amount: float,
    currency: str = "KRW",
    include_symbol: bool = True,
    decimal_places: Optional[int] = None,
) -> str:
    """
    금액을 형식에 맞게 포맷합니다.

    Args:
        amount: 금액 (숫자)
        currency: 통화 코드 (기본값: "KRW"). 예: "KRW", "USD", "EUR"
        include_symbol: 통화 기호를 포함할지 여부 (기본값: True)
        decimal_places: 소수점 자리수. None이면 통화별 기본값 사용

    Returns:
        포맷된 금액 문자열
    """
    # 통화별 기호와 기본 소수점 자리수
    currency_info = {
        "KRW": ("₩", 0),
        "USD": ("$", 2),
        "EUR": ("€", 2),
        "JPY": ("¥", 0),
    }

    symbol, default_decimals = currency_info.get(currency.upper(), ("", 2))
    places = decimal_places if decimal_places is not None else default_decimals

    formatted = f"{amount:,.{places}f}"

    if include_symbol and symbol:
        return f"{symbol}{formatted}"
    return f"{formatted} {currency.upper()}"


# -------------------------------------------------------
# List 파라미터
# -------------------------------------------------------

@mcp.tool()
def calculate_statistics(numbers: list[float]) -> dict:
    """
    숫자 목록의 기본 통계를 계산합니다.

    Args:
        numbers: 통계를 계산할 숫자들의 목록 (예: [1, 2, 3, 4, 5])

    Returns:
        평균, 최솟값, 최댓값, 합계, 표준편차가 담긴 딕셔너리
    """
    if not numbers:
        raise ValueError("숫자 목록이 비어있습니다.")

    n = len(numbers)
    total = sum(numbers)
    mean = total / n
    variance = sum((x - mean) ** 2 for x in numbers) / n
    std_dev = math.sqrt(variance)

    return {
        "count": n,
        "sum": total,
        "mean": round(mean, 4),
        "min": min(numbers),
        "max": max(numbers),
        "std_dev": round(std_dev, 4),
    }


# -------------------------------------------------------
# 비동기(async) 도구
# I/O 작업(API 호출, DB 쿼리 등)이 있을 때 async를 사용하면
# 서버가 다른 요청을 처리하는 동안 대기하지 않아도 됩니다.
# -------------------------------------------------------

@mcp.tool()
async def simulate_api_call(endpoint: str, delay_seconds: float = 0.5) -> dict:
    """
    외부 API 호출을 시뮬레이션합니다.
    (실제 환경에서는 httpx나 aiohttp로 실제 API를 호출합니다)

    Args:
        endpoint: 호출할 API 엔드포인트 경로 (예: "/users", "/products")
        delay_seconds: 응답 지연 시간 (초, 기본값: 0.5)

    Returns:
        시뮬레이션된 API 응답
    """
    # 비동기 I/O 시뮬레이션
    await asyncio.sleep(delay_seconds)

    # 랜덤 데이터 생성
    return {
        "endpoint": endpoint,
        "status": 200,
        "data": {
            "id": random.randint(1, 1000),
            "message": f"{endpoint} 엔드포인트 응답 성공",
            "timestamp": "2024-01-01T00:00:00Z",
        },
        "response_time_ms": int(delay_seconds * 1000),
    }


# -------------------------------------------------------
# @mcp.tool() 에 메타데이터 추가
# -------------------------------------------------------

@mcp.tool(
    name="text_analyzer",          # 도구 이름 (함수명 대신 사용)
    description="텍스트를 분석하여 단어 수, 문장 수, 평균 단어 길이 등의 통계를 반환합니다.",  # 명시적 설명
    tags={"text", "analysis"},     # 태그 (도구 분류에 사용)
)
def analyze_text(text: str, language: str = "ko") -> dict:
    """
    텍스트 분석 통계를 계산합니다.

    Args:
        text: 분석할 텍스트
        language: 텍스트 언어 코드 (기본값: "ko")

    Returns:
        텍스트 통계 딕셔너리
    """
    words = text.split()
    sentences = [s.strip() for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]
    chars_no_spaces = text.replace(" ", "")

    return {
        "char_count": len(text),
        "char_count_no_spaces": len(chars_no_spaces),
        "word_count": len(words),
        "sentence_count": len(sentences),
        "avg_word_length": round(sum(len(w) for w in words) / len(words), 2) if words else 0,
        "language": language,
    }


if __name__ == "__main__":
    mcp.run()
