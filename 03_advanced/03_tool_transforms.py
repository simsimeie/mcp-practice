"""
=============================================================
예제 11: Tool Transforms - 도구 변환과 필터링
=============================================================

이 예제에서 배우는 것:
  - Transform이란? (컴포넌트를 변환하는 레이어)
  - Namespace: 도구/리소스 이름에 접두사 추가
  - ToolTransform: 도구 이름, 파라미터, 설명 변환
  - ResourcesAsTools: 리소스를 도구로 노출
  - PromptsAsTools: 프롬프트를 도구로 노출
  - 커스텀 Transform 작성

Transform은 언제 사용하는가?
  - 레거시 서버의 도구 이름을 변경할 때 (하위 호환성 유지)
  - 서브서버를 마운트할 때 네임스페이스 충돌 방지
  - 특정 파라미터를 숨기거나 고정값으로 설정할 때
  - 리소스/프롬프트를 도구로 변환해서 더 쉽게 접근할 때
"""

from fastmcp import FastMCP
from fastmcp.server.transforms import (
    Namespace,
    ResourcesAsTools,
    PromptsAsTools,
    Transform,
)
from fastmcp.server.transforms.tool_transform import ToolTransform
from fastmcp.tools.tool_transform import ToolTransformConfig, ArgTransformConfig
from fastmcp.prompts import UserMessage

# ============================================================
# 1. Namespace Transform - 이름에 접두사 추가
# ============================================================

# 수학 계산 서버
math_server = FastMCP(name="Math Server")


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
    """base의 exponent 제곱을 계산합니다."""
    return base ** exponent


@math_server.resource("math://constants/pi")
def get_pi() -> dict:
    """원주율 π"""
    return {"name": "pi", "value": 3.141592653589793, "symbol": "π"}


@math_server.resource("math://constants/e")
def get_e() -> dict:
    """자연상수 e"""
    return {"name": "e", "value": 2.718281828459045, "symbol": "e"}


# 문자열 처리 서버
string_server = FastMCP(name="String Server")


@string_server.tool()
def reverse(text: str) -> str:
    """문자열을 뒤집습니다."""
    return text[::-1]


@string_server.tool()
def count_words(text: str) -> int:
    """단어 수를 셉니다."""
    return len(text.split())


# ============================================================
# 2. ResourcesAsTools Transform
#    리소스를 도구로 노출 → AI가 read_resource 대신 tool call로 접근 가능
# ============================================================

resource_server = FastMCP(name="Resource Server")


@resource_server.resource("data://config/database")
def db_config() -> dict:
    """데이터베이스 설정"""
    return {
        "host": "localhost",
        "port": 5432,
        "name": "mydb",
        "pool_size": 10,
    }


@resource_server.resource("data://config/cache")
def cache_config() -> dict:
    """캐시 설정"""
    return {
        "host": "localhost",
        "port": 6379,
        "ttl_seconds": 3600,
    }


@resource_server.resource("data://stats/uptime")
def uptime_stats() -> dict:
    """서버 가동 시간 통계"""
    import time
    return {
        "uptime_seconds": int(time.time() % 86400),
        "started_at": "2024-01-01T00:00:00Z",
    }


# ============================================================
# 3. PromptsAsTools Transform
#    프롬프트를 도구로 노출 → AI가 직접 호출할 수 있게
# ============================================================

prompt_server = FastMCP(name="Prompt Server")


@prompt_server.prompt()
def code_review(language: str, code: str) -> str:
    """코드 리뷰 프롬프트"""
    return f"다음 {language} 코드를 리뷰해주세요:\n\n```{language}\n{code}\n```"


@prompt_server.prompt()
def explain_concept(topic: str, level: str = "초급") -> list[UserMessage]:
    """개념 설명 프롬프트"""
    return [UserMessage(f"{topic}을(를) {level} 수준으로 설명해주세요.")]


# ============================================================
# 4. 커스텀 Transform - 도구 이름 번역 (영어 → 한국어)
# ============================================================

class KoreanNameTransform(Transform):
    """
    도구/리소스 이름을 영어에서 한국어로 번역하는 커스텀 Transform.

    커스텀 Transform 작성 방법:
    1. Transform을 상속
    2. list_tools, get_tool 등을 오버라이드
    3. list_* 는 컴포넌트 목록을 변환 (보여주기용)
    4. get_* 는 단일 컴포넌트 조회 (실제 실행용)
    """

    def __init__(self, name_map: dict[str, str]):
        """
        Args:
            name_map: {영어이름: 한국어이름} 매핑 딕셔너리
        """
        self._name_map = name_map
        self._reverse_map = {v: k for k, v in name_map.items()}

    async def list_tools(self, tools):
        """도구 목록에서 이름을 한국어로 변환"""
        result = []
        for tool in tools:
            if tool.name in self._name_map:
                ko_name = self._name_map[tool.name]
                result.append(tool.model_copy(update={"name": ko_name}))
            else:
                result.append(tool)
        return result

    async def get_tool(self, name, call_next, *, version=None):
        """한국어 이름으로 도구 조회"""
        # 한국어 이름 → 영어 이름으로 역변환
        original_name = self._reverse_map.get(name, name)
        tool = await call_next(original_name, version=version)
        if tool and original_name in self._name_map:
            return tool.model_copy(update={"name": name})
        return tool


# ============================================================
# 5. ToolTransform - 도구 세부 변환
#    이름 변경, 파라미터 이름 변경, 파라미터 숨기기
# ============================================================

legacy_server = FastMCP(name="Legacy Server")


@legacy_server.tool()
def calc_area(w: float, h: float) -> float:
    """직사각형 넓이 = w × h"""
    return w * h


@legacy_server.tool()
def calc_perimeter(w: float, h: float) -> float:
    """직사각형 둘레 = (w + h) × 2"""
    return (w + h) * 2


# ============================================================
# 메인 서버 - 모든 서버를 Transform과 함께 마운트
# ============================================================

main = FastMCP(name="Transform Demo Server")

# math_server를 "math_" 접두사로 마운트
# → math_server의 add → "math_add"
# → math_server의 리소스 → "math://math/constants/pi"
main.mount(math_server, prefix="math")

# string_server를 "str_" 접두사로 마운트
main.mount(string_server, prefix="str")

# resource_server의 리소스들을 도구로도 노출
# ResourcesAsTools를 사용하면 AI가 리소스를 도구처럼 호출 가능
main.import_server(resource_server)

# 직접 사용 예시: ResourcesAsTools Transform 추가
# (아래는 별도 서버에 ResourcesAsTools를 추가하는 예시)
resource_as_tool_server = FastMCP(name="Resources As Tools")

@resource_as_tool_server.resource("data://weather/seoul")
def seoul_weather() -> dict:
    """서울 날씨"""
    return {"city": "서울", "temp": 15, "condition": "맑음"}

@resource_as_tool_server.resource("data://weather/busan")
def busan_weather() -> dict:
    """부산 날씨"""
    return {"city": "부산", "temp": 18, "condition": "흐림"}

# ResourcesAsTools: 리소스를 도구처럼 호출 가능하게
resource_as_tool_server.add_transform(ResourcesAsTools())

main.import_server(resource_as_tool_server, prefix="weather")


# 메인 서버 자체 도구
@main.tool()
def list_available_namespaces() -> dict:
    """
    서버에서 사용 가능한 네임스페이스와 각 네임스페이스의 기능을 설명합니다.

    Returns:
        네임스페이스별 도구 목록과 설명
    """
    return {
        "namespaces": {
            "math_": {
                "description": "수학 계산 도구",
                "tools": ["math_add", "math_multiply", "math_power"],
            },
            "str_": {
                "description": "문자열 처리 도구",
                "tools": ["str_reverse", "str_count_words"],
            },
            "weather_": {
                "description": "날씨 정보 (리소스를 도구로 변환)",
                "tools": ["weather_read_data_weather_seoul", "weather_read_data_weather_busan"],
            },
        }
    }


if __name__ == "__main__":
    print("Transform Demo Server 시작")
    print("\n도구 Transform 예시:")
    print("  math_server.add      → math_add")
    print("  math_server.multiply → math_multiply")
    print("  string_server.reverse → str_reverse")
    print("\nResourcesAsTools 예시:")
    print("  data://weather/seoul 리소스 → 도구로 접근 가능")
    main.run()
