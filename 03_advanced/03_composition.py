"""
================================================================================
FastMCP 고급 03: 서버 합성 (Server Composition)
================================================================================

목표: 여러 FastMCP 서버를 하나로 합성하는 방법을 배웁니다.

서버 합성(Composition)은 여러 개의 작은 MCP 서버를 하나의 큰 서버로
결합하는 패턴입니다.

합성 방법:
  1. mount(): 서버를 prefix와 함께 다른 서버에 포함
  2. import_server(): 다른 서버의 도구/리소스를 직접 가져오기

서버 합성의 장점:
  - 관심사 분리: 각 서버가 특정 도메인만 담당
  - 재사용성: 공통 서버를 여러 프로젝트에서 활용
  - 팀 협업: 팀별로 독립적인 서버 개발
  - 테스트 용이: 각 서버를 독립적으로 테스트

구조 예시:
  main_server
  ├── math_server (prefix="math")  → math_add, math_divide 등
  ├── text_server (prefix="text")  → text_analyze, text_translate 등
  └── system_server (prefix="sys") → sys_status, sys_info 등

================================================================================
"""

from fastmcp import FastMCP


# ============================================================
# 1. 수학 관련 서버 (독립적으로 실행 가능)
# ============================================================
math_server = FastMCP(
    name="수학 서버",
    instructions="수학적 계산을 제공하는 서버입니다."
)

@math_server.tool()
def add(a: float, b: float) -> float:
    """두 수를 더합니다."""
    return a + b

@math_server.tool()
def multiply(a: float, b: float) -> float:
    """두 수를 곱합니다."""
    return a * b

@math_server.tool()
def power(base: float, exponent: float) -> float:
    """base의 exponent 거듭제곱을 계산합니다."""
    return base ** exponent

@math_server.tool()
def factorial(n: int) -> int:
    """
    n의 팩토리얼을 계산합니다 (n!).

    Args:
        n: 팩토리얼을 계산할 양의 정수 (0-20)
    """
    if n < 0:
        raise ValueError("음수의 팩토리얼은 정의되지 않습니다")
    if n > 20:
        raise ValueError("너무 큰 수입니다 (최대 20)")
    result = 1
    for i in range(1, n + 1):
        result *= i
    return result

@math_server.resource("math://constants")
def get_math_constants() -> dict:
    """수학 상수들을 반환합니다."""
    import math
    return {
        "pi": math.pi,
        "e": math.e,
        "tau": math.tau,
        "inf": float("inf"),
        "golden_ratio": (1 + 5 ** 0.5) / 2
    }


# ============================================================
# 2. 텍스트 처리 서버 (독립적으로 실행 가능)
# ============================================================
text_server = FastMCP(
    name="텍스트 서버",
    instructions="텍스트 처리와 분석을 제공하는 서버입니다."
)

@text_server.tool()
def count_words(text: str) -> dict:
    """텍스트의 단어 수와 기본 통계를 반환합니다."""
    words = text.split()
    return {
        "단어수": len(words),
        "문자수": len(text),
        "줄수": len(text.splitlines()),
        "고유단어수": len(set(w.lower() for w in words))
    }

@text_server.tool()
def reverse_text(text: str) -> str:
    """텍스트를 뒤집습니다."""
    return text[::-1]

@text_server.tool()
def extract_numbers(text: str) -> list[float]:
    """
    텍스트에서 숫자를 추출합니다.

    Args:
        text: 숫자를 추출할 텍스트

    Returns:
        추출된 숫자 리스트
    """
    import re
    # 정수와 소수 모두 추출
    numbers = re.findall(r'-?\d+\.?\d*', text)
    return [float(n) for n in numbers]

@text_server.tool()
def summarize_text(text: str, max_sentences: int = 3) -> str:
    """
    텍스트를 간단히 요약합니다 (첫 N개 문장 추출).

    Args:
        text: 요약할 텍스트
        max_sentences: 최대 문장 수 (기본값: 3)
    """
    import re
    sentences = re.split(r'[.!?]+', text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]
    selected = sentences[:max_sentences]
    return ". ".join(selected) + ("." if selected else "")

@text_server.resource("text://examples")
def get_text_examples() -> dict:
    """텍스트 처리 예제를 반환합니다."""
    return {
        "예제1": "안녕하세요! 오늘 날씨가 좋네요. 산책 가고 싶어요.",
        "예제2": "FastMCP는 MCP 서버를 쉽게 만들 수 있게 해줍니다.",
        "예제3": "가격은 1500원이고 수량은 3개입니다. 총 4500원입니다."
    }


# ============================================================
# 3. 시스템 정보 서버
# ============================================================
system_server = FastMCP(
    name="시스템 서버",
    instructions="시스템 정보와 유틸리티를 제공하는 서버입니다."
)

@system_server.tool()
def get_datetime_info() -> dict:
    """현재 날짜와 시간 정보를 반환합니다."""
    import datetime
    now = datetime.datetime.now()
    return {
        "날짜": now.strftime("%Y-%m-%d"),
        "시간": now.strftime("%H:%M:%S"),
        "요일": ["월", "화", "수", "목", "금", "토", "일"][now.weekday()] + "요일",
        "주차": now.isocalendar()[1],
        "연도": now.year
    }

@system_server.tool()
def generate_id(prefix: str = "id", length: int = 8) -> str:
    """
    고유 ID를 생성합니다.

    Args:
        prefix: ID 앞에 붙을 접두사 (기본값: "id")
        length: 랜덤 부분의 길이 (기본값: 8)
    """
    import uuid
    random_part = str(uuid.uuid4()).replace("-", "")[:length]
    return f"{prefix}_{random_part}"

@system_server.resource("system://version")
def get_version_info() -> dict:
    """시스템 버전 정보를 반환합니다."""
    import sys
    return {
        "python_version": sys.version,
        "platform": sys.platform,
        "app_version": "1.0.0"
    }


# ============================================================
# 4. 서버 합성 - 모든 서버를 하나로 조합
# ============================================================
# mount()를 사용하여 서브 서버를 메인 서버에 포함시킵니다.
# prefix를 지정하면 도구 이름에 prefix가 붙어 충돌을 방지합니다.

main_server = FastMCP(
    name="통합 서버 (합성 예제)",
    instructions="""
    이 서버는 여러 전문 서버를 합성한 통합 서버입니다.
    - 수학 계산 (prefix: math)
    - 텍스트 처리 (prefix: text)
    - 시스템 정보 (prefix: system)
    """
)

# 메인 서버에 자체 도구 추가 가능
@main_server.tool()
def get_server_info() -> dict:
    """이 통합 서버에 대한 정보를 반환합니다."""
    return {
        "서버명": "통합 서버",
        "포함된_서버": ["수학 서버", "텍스트 서버", "시스템 서버"],
        "설명": "여러 전문 서버를 합성한 예제입니다"
    }

# mount()로 서버 합성
# prefix="math" → 수학 서버의 도구들이 "math_add", "math_multiply" 등으로 등록됨
main_server.mount(math_server, prefix="math")

# prefix="text" → 텍스트 서버의 도구들이 "text_count_words" 등으로 등록됨
main_server.mount(text_server, prefix="text")

# prefix="system" → 시스템 서버의 도구들이 "system_get_datetime_info" 등으로 등록됨
main_server.mount(system_server, prefix="system")


# ============================================================
# 5. prefix 없이 합성 (이름 충돌 주의!)
# ============================================================
# prefix 없이 import_server()를 사용하면 도구 이름이 그대로 사용됩니다.
# 이름이 겹치면 나중에 등록된 것이 덮어씁니다.

flat_server = FastMCP("Flat 합성 서버")

# 단순히 다른 서버의 도구들을 현재 서버에 포함
# (prefix 없이 - 이름 충돌 가능성 있음)
# flat_server.import_server(math_server)  # 주석 처리: 이름 충돌 예시


# ============================================================
# 실행 예시 선택
# ============================================================
if __name__ == "__main__":
    print("서버 합성 예제를 시작합니다...")
    print()
    print("사용 가능한 서버:")
    print("  1. main_server (통합 서버) - math, text, system 모두 포함")
    print("  2. math_server (수학 서버만)")
    print("  3. text_server (텍스트 서버만)")
    print("  4. system_server (시스템 서버만)")
    print()
    print("통합 서버에서 제공하는 도구 (예시):")
    print("  math_add, math_multiply, math_power, math_factorial")
    print("  text_count_words, text_reverse_text, text_extract_numbers")
    print("  system_get_datetime_info, system_generate_id")
    print()
    print("통합 서버를 실행합니다...")

    # 통합 서버 실행
    main_server.run()
