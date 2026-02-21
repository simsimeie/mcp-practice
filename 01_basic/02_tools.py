"""
================================================================================
FastMCP 기초 02: 도구(Tools) 심화
================================================================================

목표: 다양한 타입의 인자를 받는 도구를 만드는 법을 배웁니다.

MCP 도구(Tool)는 AI가 실행할 수 있는 함수입니다.
- 계산, 검색, 파일 조작, API 호출 등 다양한 작업을 수행
- 타입 힌트가 자동으로 JSON Schema로 변환됨
- docstring이 AI에게 설명으로 전달됨

================================================================================
"""

from typing import Optional  # 선택적 인자를 위한 Optional 타입
from fastmcp import FastMCP

mcp = FastMCP("도구 심화 예제 서버")


# ============================================================
# 1. 기본 타입 인자들
# ============================================================

@mcp.tool()
def calculate(
    operation: str,  # 문자열 타입
    a: float,        # 실수 타입
    b: float         # 실수 타입
) -> float:
    """
    기본 사칙연산을 수행합니다.

    Args:
        operation: 연산 종류 ("add", "subtract", "multiply", "divide")
        a: 첫 번째 숫자
        b: 두 번째 숫자

    Returns:
        연산 결과

    Raises:
        ValueError: 지원하지 않는 연산이거나 0으로 나누는 경우
    """
    # 각 연산에 맞게 처리
    if operation == "add":
        return a + b
    elif operation == "subtract":
        return a - b
    elif operation == "multiply":
        return a * b
    elif operation == "divide":
        if b == 0:
            raise ValueError("0으로 나눌 수 없습니다!")
        return a / b
    else:
        raise ValueError(f"지원하지 않는 연산: {operation}. add/subtract/multiply/divide 중 하나를 사용하세요.")


# ============================================================
# 2. bool 타입 인자
# ============================================================

@mcp.tool()
def format_text(
    text: str,
    uppercase: bool = False,  # 기본값이 있는 인자
    add_prefix: bool = True   # 기본값이 있는 인자
) -> str:
    """
    텍스트를 원하는 형식으로 변환합니다.

    Args:
        text: 변환할 원본 텍스트
        uppercase: True이면 대문자로 변환 (기본값: False)
        add_prefix: True이면 [변환됨] 접두사 추가 (기본값: True)

    Returns:
        변환된 텍스트
    """
    result = text.upper() if uppercase else text
    if add_prefix:
        result = f"[변환됨] {result}"
    return result


# ============================================================
# 3. 리스트 타입 인자
# ============================================================

@mcp.tool()
def process_numbers(numbers: list[int]) -> dict:
    """
    숫자 리스트를 분석하여 통계를 반환합니다.

    Args:
        numbers: 분석할 정수 리스트 (예: [1, 2, 3, 4, 5])

    Returns:
        합계, 평균, 최소값, 최대값을 담은 딕셔너리
    """
    if not numbers:
        return {"error": "빈 리스트입니다"}

    return {
        "합계": sum(numbers),
        "평균": sum(numbers) / len(numbers),
        "최소값": min(numbers),
        "최대값": max(numbers),
        "개수": len(numbers)
    }


# ============================================================
# 4. Optional 타입 (선택적 인자)
# ============================================================
# Optional[str]은 str이거나 None일 수 있다는 의미입니다.
# AI가 이 인자를 반드시 제공하지 않아도 됩니다.

@mcp.tool()
def create_greeting(
    name: str,
    title: Optional[str] = None,    # 선택적: 제공하지 않으면 None
    language: Optional[str] = "ko"  # 선택적: 기본값은 한국어
) -> str:
    """
    다국어 인사말을 생성합니다.

    Args:
        name: 인사를 건넬 사람 이름
        title: 호칭 (선택사항, 예: "박사", "교수", "선생님")
        language: 언어 코드 (기본값: "ko" 한국어, "en" 영어, "jp" 일본어)

    Returns:
        완성된 인사말
    """
    # 호칭이 있으면 이름 앞에 붙이기
    full_name = f"{title} {name}" if title else name

    # 언어별 인사말
    greetings = {
        "ko": f"안녕하세요, {full_name}님!",
        "en": f"Hello, {full_name}!",
        "jp": f"こんにちは、{full_name}さん！",
    }

    return greetings.get(language, f"Hello, {full_name}!")  # 지원하지 않는 언어는 영어로


# ============================================================
# 5. 도구에 메타데이터 추가하기
# ============================================================
# @mcp.tool()에 인자를 추가하여 도구에 메타데이터를 붙일 수 있습니다.
# 태그를 사용하면 도구를 분류하고 필터링할 수 있습니다.

@mcp.tool(
    name="convert_temperature",      # 도구 이름 (기본값은 함수 이름)
    description="온도 단위를 변환합니다 (섭씨 ↔ 화씨 ↔ 켈빈)",  # 추가 설명
    tags={"unit-conversion", "math"}  # 태그: 도구 분류용
)
def temp_converter(value: float, from_unit: str, to_unit: str) -> float:
    """
    온도를 다른 단위로 변환합니다.

    Args:
        value: 변환할 온도 값
        from_unit: 원래 단위 ("celsius", "fahrenheit", "kelvin")
        to_unit: 변환할 단위 ("celsius", "fahrenheit", "kelvin")

    Returns:
        변환된 온도 값
    """
    # 먼저 섭씨로 변환
    if from_unit == "celsius":
        celsius = value
    elif from_unit == "fahrenheit":
        celsius = (value - 32) * 5 / 9
    elif from_unit == "kelvin":
        celsius = value - 273.15
    else:
        raise ValueError(f"알 수 없는 단위: {from_unit}")

    # 섭씨에서 목표 단위로 변환
    if to_unit == "celsius":
        return round(celsius, 2)
    elif to_unit == "fahrenheit":
        return round(celsius * 9 / 5 + 32, 2)
    elif to_unit == "kelvin":
        return round(celsius + 273.15, 2)
    else:
        raise ValueError(f"알 수 없는 단위: {to_unit}")


# ============================================================
# 6. 반환값이 없는 도구 (작업 수행용)
# ============================================================

# 작업 수행의 로그를 저장할 리스트 (실제 서버에서는 DB 등을 사용)
task_log: list[str] = []

@mcp.tool()
def log_task(task_name: str, status: str) -> str:
    """
    작업 상태를 로그에 기록합니다.

    Args:
        task_name: 작업 이름
        status: 작업 상태 ("시작", "완료", "실패")

    Returns:
        로그 기록 완료 메시지
    """
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {task_name}: {status}"
    task_log.append(log_entry)
    return f"로그 기록 완료: {log_entry}"


@mcp.tool()
def get_task_log() -> list[str]:
    """
    지금까지 기록된 모든 작업 로그를 반환합니다.

    Returns:
        작업 로그 목록
    """
    if not task_log:
        return ["아직 기록된 작업이 없습니다."]
    return task_log


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("도구 심화 예제 서버를 시작합니다...")
    print("제공하는 도구:")
    print("  - calculate: 사칙연산")
    print("  - format_text: 텍스트 변환")
    print("  - process_numbers: 숫자 통계")
    print("  - create_greeting: 다국어 인사말")
    print("  - convert_temperature: 온도 변환")
    print("  - log_task / get_task_log: 작업 로그")
    mcp.run()
