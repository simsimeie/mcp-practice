"""
=============================================================
예제 3: Resources (리소스) - 데이터 제공하기
=============================================================

이 예제에서 배우는 것:
  - Resource란 무엇인가? (읽기 전용 데이터 소스)
  - 정적 리소스 vs 동적 리소스
  - URI 템플릿으로 동적 리소스 만들기
  - 다양한 MIME 타입의 리소스

Resource vs Tool의 차이:
  - Resource: 데이터를 "읽는" 것 (GET과 유사) → AI가 정보를 가져올 때
  - Tool:     무언가를 "실행"하는 것 (POST와 유사) → AI가 작업을 수행할 때

URI 형식: "protocol://path/to/resource"
  예: "data://config/settings", "db://users/123", "file://docs/readme"
"""

from datetime import datetime
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP(name="Resources Demo Server")

# -------------------------------------------------------
# 시뮬레이션용 인메모리 데이터베이스
# -------------------------------------------------------
USERS_DB = {
    1: {"id": 1, "name": "김철수", "email": "kim@example.com", "role": "admin"},
    2: {"id": 2, "name": "이영희", "email": "lee@example.com", "role": "user"},
    3: {"id": 3, "name": "박민준", "email": "park@example.com", "role": "user"},
}

PRODUCTS_DB = {
    "P001": {"id": "P001", "name": "노트북", "price": 1500000, "stock": 10},
    "P002": {"id": "P002", "name": "마우스", "price": 30000, "stock": 50},
    "P003": {"id": "P003", "name": "키보드", "price": 80000, "stock": 30},
}

APP_CONFIG = {
    "app_name": "FastMCP Demo",
    "version": "1.0.0",
    "max_connections": 100,
    "debug_mode": False,
    "allowed_origins": ["http://localhost:3000", "https://app.example.com"],
}


# -------------------------------------------------------
# 1. 정적 리소스
#    고정된 URI를 가지는 리소스. 항상 같은 경로로 접근.
# -------------------------------------------------------

@mcp.resource("config://app/settings")
def get_app_config() -> dict:
    """
    애플리케이션 설정을 반환합니다.

    AI는 이 리소스를 읽어 앱의 현재 설정을 파악할 수 있습니다.
    URI: config://app/settings
    """
    return {
        **APP_CONFIG,
        "retrieved_at": datetime.now().isoformat(),
    }


@mcp.resource("data://users/all")
def get_all_users() -> list[dict]:
    """
    모든 사용자 목록을 반환합니다.

    URI: data://users/all
    """
    return list(USERS_DB.values())


@mcp.resource(
    uri="data://products/catalog",
    name="product_catalog",                    # 리소스 이름 (선택사항)
    description="전체 상품 카탈로그",            # 리소스 설명
    mime_type="application/json",              # MIME 타입 지정
)
def get_product_catalog() -> dict:
    """
    전체 상품 카탈로그를 반환합니다.

    URI: data://products/catalog
    """
    return {
        "total": len(PRODUCTS_DB),
        "products": list(PRODUCTS_DB.values()),
    }


# -------------------------------------------------------
# 2. 동적 리소스 (URI 템플릿)
#    URI에 {변수}를 사용해서 동적으로 다른 데이터를 반환할 수 있습니다.
#    REST API의 /users/{id} 패턴과 유사합니다.
# -------------------------------------------------------

@mcp.resource("data://users/{user_id}")
def get_user(user_id: int) -> dict:
    """
    특정 사용자의 정보를 반환합니다.

    URI 템플릿: data://users/{user_id}
    예: data://users/1, data://users/2

    Args:
        user_id: URI에서 추출되는 사용자 ID
    """
    user = USERS_DB.get(user_id)
    if not user:
        raise ValueError(f"사용자 ID {user_id}를 찾을 수 없습니다.")
    return user


@mcp.resource("data://products/{product_id}")
def get_product(product_id: str) -> dict:
    """
    특정 상품 정보를 반환합니다.

    URI 템플릿: data://products/{product_id}
    예: data://products/P001, data://products/P002

    Args:
        product_id: URI에서 추출되는 상품 ID (예: P001, P002)
    """
    product = PRODUCTS_DB.get(product_id.upper())
    if not product:
        raise ValueError(f"상품 ID '{product_id}'를 찾을 수 없습니다.")
    return product


# -------------------------------------------------------
# 3. 텍스트/마크다운 리소스
#    JSON이 아닌 텍스트 형태의 리소스도 만들 수 있습니다.
# -------------------------------------------------------

@mcp.resource(
    uri="docs://guide/quickstart",
    mime_type="text/markdown",
)
def get_quickstart_guide() -> str:
    """
    빠른 시작 가이드를 마크다운 형식으로 반환합니다.

    URI: docs://guide/quickstart
    MIME 타입: text/markdown
    """
    return """
# 빠른 시작 가이드

## 설치
```bash
pip install fastmcp
```

## 기본 서버 만들기
```python
from fastmcp import FastMCP

mcp = FastMCP("My Server")

@mcp.tool()
def hello(name: str) -> str:
    return f"Hello, {name}!"

mcp.run()
```

## 실행
```bash
python server.py
```
""".strip()


# -------------------------------------------------------
# 4. 비동기 리소스
#    데이터베이스 조회, API 호출 등 I/O가 필요한 경우
# -------------------------------------------------------

@mcp.resource("data://reports/summary")
async def get_daily_summary() -> dict:
    """
    일일 요약 보고서를 반환합니다.
    (실제 환경에서는 DB에서 집계 데이터를 조회합니다)

    URI: data://reports/summary
    """
    import asyncio
    await asyncio.sleep(0)  # 비동기 DB 쿼리 시뮬레이션

    total_stock = sum(p["stock"] for p in PRODUCTS_DB.values())
    total_value = sum(p["price"] * p["stock"] for p in PRODUCTS_DB.values())

    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "users": {
            "total": len(USERS_DB),
            "admins": sum(1 for u in USERS_DB.values() if u["role"] == "admin"),
        },
        "inventory": {
            "total_items": len(PRODUCTS_DB),
            "total_stock": total_stock,
            "total_value": total_value,
        },
    }


if __name__ == "__main__":
    mcp.run()
