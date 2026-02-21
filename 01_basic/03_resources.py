"""
================================================================================
FastMCP 기초 03: 리소스(Resources)
================================================================================

목표: MCP 리소스를 정의하고 사용하는 방법을 배웁니다.

리소스(Resource)는 AI가 읽을 수 있는 데이터를 제공합니다.
- URI 형식으로 접근: "scheme://path"
- 읽기 전용 (부작용 없음)
- 파일, 설정, 실시간 데이터 등에 적합

URI 형식 예시:
    config://settings        - 설정 데이터
    data://users/list        - 사용자 목록
    file:///path/to/file     - 실제 파일
    memo://notes/today       - 메모 데이터

도구 vs 리소스:
    도구: 계산/실행 → 부작용 있을 수 있음
    리소스: 데이터 읽기 → 부작용 없음 (읽기 전용)

================================================================================
"""

from fastmcp import FastMCP
from fastmcp.resources import Resource  # Resource 타입 임포트 (필요시)

mcp = FastMCP("리소스 예제 서버")


# ============================================================
# 1. 정적 리소스 - 변하지 않는 데이터
# ============================================================
# @mcp.resource("URI") 데코레이터로 리소스를 등록합니다.
# URI는 이 리소스의 주소입니다.

@mcp.resource("config://app-settings")
def get_app_settings() -> dict:
    """
    앱 설정을 반환합니다.

    이 리소스는 애플리케이션의 현재 설정을 나타냅니다.
    AI는 이 리소스를 읽어 현재 설정 상태를 파악할 수 있습니다.
    """
    return {
        "앱이름": "FastMCP 학습 앱",
        "버전": "1.0.0",
        "언어": "ko",
        "최대_연결수": 100,
        "디버그_모드": False,
        "지원_기능": ["도구", "리소스", "프롬프트"]
    }


# ============================================================
# 2. 동적 리소스 - 실행 시마다 다른 데이터 반환
# ============================================================

@mcp.resource("data://current-time")
def get_current_time() -> dict:
    """
    현재 날짜와 시간을 반환합니다.

    이 리소스는 호출될 때마다 현재 시간을 반환하는 동적 리소스입니다.
    """
    import datetime
    now = datetime.datetime.now()
    return {
        "날짜": now.strftime("%Y년 %m월 %d일"),
        "시간": now.strftime("%H시 %M분 %S초"),
        "요일": ["월", "화", "수", "목", "금", "토", "일"][now.weekday()] + "요일",
        "타임스탬프": now.isoformat()
    }


# ============================================================
# 3. 텍스트 형식 리소스
# ============================================================
# 리소스는 문자열을 반환할 수도 있습니다.
# AI는 이 텍스트를 직접 읽어 활용합니다.

@mcp.resource(
    uri="docs://getting-started",
    name="시작 가이드",              # 리소스 이름 (UI에 표시됨)
    description="FastMCP 시작 방법 안내",  # 리소스 설명
    mime_type="text/markdown"        # 데이터 형식 명시
)
def get_getting_started() -> str:
    """
    FastMCP 시작 가이드 문서를 반환합니다.

    마크다운 형식의 텍스트를 반환하는 리소스입니다.
    """
    return """# FastMCP 시작 가이드

## 설치
```bash
pip install fastmcp
```

## 첫 번째 서버 만들기
```python
from fastmcp import FastMCP

mcp = FastMCP("내 서버")

@mcp.tool()
def hello(name: str) -> str:
    return f"안녕하세요, {name}님!"

mcp.run()
```

## 실행
```bash
python server.py
```
"""


# ============================================================
# 4. URI 템플릿 - 동적 경로를 가진 리소스
# ============================================================
# {변수명} 형식으로 URI에 동적 부분을 추가할 수 있습니다.
# 사용자가 특정 항목을 요청할 수 있습니다.

# 샘플 데이터 (실제로는 DB에서 조회)
SAMPLE_USERS = {
    "1": {"이름": "김철수", "이메일": "kim@example.com", "역할": "관리자"},
    "2": {"이름": "이영희", "이메일": "lee@example.com", "역할": "사용자"},
    "3": {"이름": "박지민", "이메일": "park@example.com", "역할": "사용자"},
}

@mcp.resource("users://{user_id}/profile")
def get_user_profile(user_id: str) -> dict:
    """
    특정 사용자의 프로필을 반환합니다.

    URI 템플릿 {user_id} 부분에 실제 사용자 ID가 들어옵니다.
    예: "users://1/profile" → user_id = "1"

    Args:
        user_id: 조회할 사용자 ID

    Returns:
        사용자 프로필 정보 또는 오류 메시지
    """
    user = SAMPLE_USERS.get(user_id)
    if user:
        return {"사용자ID": user_id, **user}
    else:
        return {"오류": f"사용자 ID '{user_id}'를 찾을 수 없습니다"}


# ============================================================
# 5. 목록 리소스 - 여러 항목 나열
# ============================================================

@mcp.resource("users://list")
def list_users() -> list[dict]:
    """
    모든 사용자 목록을 반환합니다.

    이 리소스는 사용 가능한 모든 사용자를 나열합니다.
    개별 사용자 정보는 users://{id}/profile 리소스로 조회하세요.
    """
    return [
        {"사용자ID": uid, **info}
        for uid, info in SAMPLE_USERS.items()
    ]


# ============================================================
# 6. 리소스 템플릿 (ResourceTemplate)
# ============================================================
# 더 복잡한 리소스 목록을 제공할 때 사용합니다.
# AI가 "어떤 리소스들이 있는지"를 알려줍니다.

SAMPLE_PRODUCTS = {
    "laptop": {"이름": "노트북", "가격": 1200000, "재고": 15},
    "mouse": {"이름": "마우스", "가격": 35000, "재고": 50},
    "keyboard": {"이름": "키보드", "가격": 80000, "재고": 30},
}

@mcp.resource("products://{product_id}")
def get_product(product_id: str) -> dict:
    """
    상품 정보를 반환합니다.

    Args:
        product_id: 상품 ID (예: "laptop", "mouse", "keyboard")

    Returns:
        상품 정보 딕셔너리
    """
    product = SAMPLE_PRODUCTS.get(product_id)
    if product:
        return {"상품ID": product_id, **product}
    else:
        return {
            "오류": f"상품 '{product_id}'를 찾을 수 없습니다",
            "사용가능한_상품": list(SAMPLE_PRODUCTS.keys())
        }


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("리소스 예제 서버를 시작합니다...")
    print()
    print("제공하는 리소스:")
    print("  config://app-settings       - 앱 설정")
    print("  data://current-time         - 현재 시간")
    print("  docs://getting-started      - 시작 가이드")
    print("  users://list                - 사용자 목록")
    print("  users://{id}/profile        - 특정 사용자 프로필")
    print("  products://{id}             - 상품 정보")
    mcp.run()
