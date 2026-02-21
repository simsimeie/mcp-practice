"""
=============================================================
예제 8: Error Handling - 에러 처리
=============================================================

이 예제에서 배우는 것:
  - FastMCP에서 에러를 올바르게 처리하는 방법
  - 표준 Python 예외 vs FastMCP 커스텀 예외
  - 에러 메시지를 AI에게 유용하게 전달하기
  - 예외 종류별 처리 전략

FastMCP 에러 처리 규칙:
  1. 일반 Python 예외(ValueError, TypeError 등)를 raise하면
     AI는 에러 메시지를 받고 이를 사용자에게 설명합니다.
  2. 에러 메시지는 AI와 사용자 모두에게 도움이 되도록 구체적으로 작성하세요.
  3. 복구 불가능한 에러는 빠르게 실패(fail fast)하세요.
"""

import re
from datetime import date, datetime
from typing import Any, Optional

from fastmcp import FastMCP, Context
from fastmcp.exceptions import ToolError

mcp = FastMCP(name="Error Handling Demo")


# -------------------------------------------------------
# 1. 입력 유효성 검사 에러
#    잘못된 입력에 대해 구체적인 에러 메시지 제공
# -------------------------------------------------------

@mcp.tool()
def parse_date(date_str: str) -> dict:
    """
    날짜 문자열을 파싱합니다.
    다양한 형식을 지원하며, 잘못된 형식이면 명확한 에러를 반환합니다.

    지원 형식:
      - "2024-01-15" (YYYY-MM-DD)
      - "15/01/2024" (DD/MM/YYYY)
      - "20240115" (YYYYMMDD)

    Args:
        date_str: 파싱할 날짜 문자열

    Returns:
        파싱된 날짜 정보 딕셔너리
    """
    date_str = date_str.strip()

    # 빈 문자열 체크
    if not date_str:
        raise ValueError(
            "날짜 문자열이 비어있습니다. "
            "올바른 형식: '2024-01-15', '15/01/2024', '20240115'"
        )

    # 형식별 파싱 시도
    formats = [
        ("%Y-%m-%d", "YYYY-MM-DD"),
        ("%d/%m/%Y", "DD/MM/YYYY"),
        ("%Y%m%d", "YYYYMMDD"),
    ]

    parsed = None
    for fmt, fmt_name in formats:
        try:
            parsed = datetime.strptime(date_str, fmt).date()
            used_format = fmt_name
            break
        except ValueError:
            continue

    if parsed is None:
        raise ValueError(
            f"날짜 형식을 인식할 수 없습니다: '{date_str}'\n"
            f"지원하는 형식:\n"
            f"  - YYYY-MM-DD (예: 2024-01-15)\n"
            f"  - DD/MM/YYYY (예: 15/01/2024)\n"
            f"  - YYYYMMDD   (예: 20240115)"
        )

    today = date.today()
    return {
        "original": date_str,
        "year": parsed.year,
        "month": parsed.month,
        "day": parsed.day,
        "day_of_week": ["월", "화", "수", "목", "금", "토", "일"][parsed.weekday()],
        "is_past": parsed < today,
        "is_today": parsed == today,
        "is_future": parsed > today,
        "detected_format": used_format,
    }


# -------------------------------------------------------
# 2. 비즈니스 로직 에러
#    도메인 규칙 위반에 대한 명확한 에러
# -------------------------------------------------------

# 간단한 계좌 시뮬레이션
_accounts: dict[str, dict] = {
    "ACC001": {"owner": "김철수", "balance": 500000, "type": "savings"},
    "ACC002": {"owner": "이영희", "balance": 1200000, "type": "checking"},
    "ACC003": {"owner": "박민준", "balance": 150000, "type": "savings", "frozen": True},
}


@mcp.tool()
def transfer_money(
    from_account: str,
    to_account: str,
    amount: float,
) -> dict:
    """
    계좌 간 송금을 처리합니다.
    다양한 비즈니스 규칙 검증 후 송금을 실행합니다.

    Args:
        from_account: 출금 계좌 번호
        to_account: 입금 계좌 번호
        amount: 송금 금액 (원)

    Returns:
        송금 처리 결과
    """
    # 1. 기본 유효성 검사
    if amount <= 0:
        raise ValueError(f"송금 금액은 0보다 커야 합니다. 입력된 금액: {amount:,.0f}원")

    if amount < 100:
        raise ValueError(f"최소 송금 금액은 100원입니다. 입력된 금액: {amount:,.0f}원")

    if from_account == to_account:
        raise ValueError("출금 계좌와 입금 계좌가 동일합니다. 다른 계좌로 송금하세요.")

    # 2. 계좌 존재 확인
    if from_account not in _accounts:
        raise ValueError(
            f"출금 계좌를 찾을 수 없습니다: '{from_account}'\n"
            f"등록된 계좌: {', '.join(_accounts.keys())}"
        )

    if to_account not in _accounts:
        raise ValueError(
            f"입금 계좌를 찾을 수 없습니다: '{to_account}'\n"
            f"등록된 계좌: {', '.join(_accounts.keys())}"
        )

    sender = _accounts[from_account]
    receiver = _accounts[to_account]

    # 3. 계좌 상태 확인
    if sender.get("frozen"):
        raise PermissionError(
            f"출금 계좌({from_account})가 동결되어 있습니다. "
            f"고객센터에 문의하세요."
        )

    if receiver.get("frozen"):
        raise PermissionError(
            f"입금 계좌({to_account})가 동결되어 있습니다. "
            f"수취인에게 계좌 상태를 확인하도록 알려주세요."
        )

    # 4. 잔액 확인
    if sender["balance"] < amount:
        raise ValueError(
            f"잔액이 부족합니다.\n"
            f"  현재 잔액: {sender['balance']:,.0f}원\n"
            f"  요청 금액: {amount:,.0f}원\n"
            f"  부족 금액: {amount - sender['balance']:,.0f}원"
        )

    # 5. 일일 한도 확인 (savings 계좌: 100만원 한도)
    if sender["type"] == "savings" and amount > 1_000_000:
        raise ValueError(
            f"적금 계좌의 일일 이체 한도를 초과했습니다.\n"
            f"  한도: 1,000,000원\n"
            f"  요청: {amount:,.0f}원"
        )

    # 6. 송금 실행
    sender["balance"] -= amount
    receiver["balance"] += amount

    return {
        "success": True,
        "transaction_id": f"TXN{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "from_account": from_account,
        "to_account": to_account,
        "amount": amount,
        "from_balance_after": sender["balance"],
        "to_balance_after": receiver["balance"],
        "timestamp": datetime.now().isoformat(),
    }


# -------------------------------------------------------
# 3. 외부 서비스 에러 처리
#    API 호출 실패, 타임아웃 등
# -------------------------------------------------------

@mcp.tool()
async def fetch_weather(city: str, ctx: Context) -> dict:
    """
    도시의 날씨 정보를 가져옵니다.
    (외부 API 에러를 처리하는 예시)

    Args:
        city: 날씨를 조회할 도시 이름

    Returns:
        날씨 정보
    """
    import asyncio

    if not city or not city.strip():
        raise ValueError("도시 이름을 입력해 주세요.")

    city = city.strip()

    # 지원 도시 목록 (실제 환경에서는 API에서 확인)
    supported_cities = {
        "서울": {"temp": 15, "humidity": 65, "condition": "맑음"},
        "부산": {"temp": 18, "humidity": 70, "condition": "흐림"},
        "제주": {"temp": 20, "humidity": 80, "condition": "비"},
        "인천": {"temp": 14, "humidity": 68, "condition": "맑음"},
    }

    await ctx.info(f"{city} 날씨 정보 조회 중...")

    # API 호출 시뮬레이션
    await asyncio.sleep(0.1)

    if city not in supported_cities:
        # 비슷한 도시 이름 제안
        suggestions = [c for c in supported_cities if city[0] in c]
        suggestion_str = f"\n혹시 이 도시를 찾으셨나요? {', '.join(suggestions)}" if suggestions else ""

        raise ValueError(
            f"'{city}'의 날씨 정보를 찾을 수 없습니다.\n"
            f"지원 도시: {', '.join(supported_cities.keys())}"
            + suggestion_str
        )

    weather = supported_cities[city]
    await ctx.info(f"{city} 날씨 조회 완료")

    return {
        "city": city,
        "temperature": weather["temp"],
        "humidity": weather["humidity"],
        "condition": weather["condition"],
        "unit": "섭씨",
    }


# -------------------------------------------------------
# 4. ToolError - FastMCP 전용 에러 (is_error 플래그 제어)
#    ToolError를 사용하면 에러를 더 세밀하게 제어할 수 있습니다.
# -------------------------------------------------------

@mcp.tool()
def safe_divide(dividend: float, divisor: float) -> dict:
    """
    나눗셈을 수행합니다. ToolError로 에러를 명시적으로 처리합니다.

    Args:
        dividend: 나뉨수 (분자)
        divisor: 나눗수 (분모)

    Returns:
        나눗셈 결과
    """
    if divisor == 0:
        # ToolError를 사용하면 AI에게 구조화된 에러 정보를 전달할 수 있습니다
        raise ToolError(
            "0으로 나눌 수 없습니다. 나눗수에 0이 아닌 값을 사용하세요."
        )

    result = dividend / divisor

    return {
        "dividend": dividend,
        "divisor": divisor,
        "result": result,
        "remainder": dividend % divisor if divisor != 0 else None,
    }


# -------------------------------------------------------
# 5. 입력 정제 (Sanitization) 패턴
#    에러를 발생시키는 대신 입력을 안전하게 변환
# -------------------------------------------------------

@mcp.tool()
def process_username(username: str) -> dict:
    """
    사용자명을 정제하고 유효성을 검사합니다.
    일부 문제는 자동 수정하고, 심각한 문제는 에러로 처리합니다.

    Args:
        username: 처리할 사용자명

    Returns:
        정제된 사용자명과 적용된 변환 목록
    """
    original = username
    transformations = []

    # 앞뒤 공백 제거
    username = username.strip()
    if username != original:
        transformations.append("앞뒤 공백 제거")

    # 빈 문자열 체크 (수정 불가)
    if not username:
        raise ValueError("사용자명이 비어있습니다.")

    # 소문자 변환
    if username != username.lower():
        username = username.lower()
        transformations.append("소문자 변환")

    # 허용되지 않는 문자 제거 (영문, 숫자, _, - 만 허용)
    cleaned = re.sub(r"[^a-z0-9_\-]", "", username)
    if cleaned != username:
        removed_chars = set(username) - set(cleaned)
        transformations.append(f"특수문자 제거: {', '.join(removed_chars)}")
        username = cleaned

    # 길이 검사
    if len(username) < 3:
        raise ValueError(
            f"사용자명이 너무 짧습니다: '{username}' ({len(username)}자)\n"
            f"최소 3자 이상이어야 합니다."
        )

    if len(username) > 20:
        username = username[:20]
        transformations.append(f"20자로 잘림")

    return {
        "original": original,
        "processed": username,
        "is_valid": True,
        "transformations_applied": transformations,
        "length": len(username),
    }


if __name__ == "__main__":
    mcp.run()
