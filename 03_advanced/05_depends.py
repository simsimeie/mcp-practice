"""
================================================================================
FastMCP 고급 05: Depends - LLM이 아닌 함수/시스템에서 매개변수 주입
================================================================================

목표: Depends()를 사용하여 LLM(AI)이 아닌 서버 측 함수에서 매개변수를
      자동으로 주입받는 방법을 배웁니다.

핵심 개념:
  - LLM이 제공하는 매개변수: 일반 타입 힌트 (str, int, ...)
  - 서버가 주입하는 매개변수: Depends(의존성_함수) 기본값 사용

Depends()의 특징:
  1. LLM Schema에서 제외: AI는 이 파라미터의 존재를 모름 (보안)
  2. 서버 측에서 자동 해결: 지정한 함수가 자동 호출되어 값이 주입됨
  3. 다양한 함수 타입 지원: 일반 함수, async 함수, context manager 모두 가능
  4. 중첩 가능: 의존성이 다른 의존성을 가질 수 있음

FastAPI의 Depends와 유사하지만 MCP 도구에 적용됩니다.

================================================================================
"""

import os
import time
from contextlib import contextmanager, asynccontextmanager
from typing import Annotated

from pydantic import Field

from fastmcp import FastMCP, Context
from fastmcp.dependencies import (
    Depends,
    CurrentContext,   # 현재 Context 자동 주입
    CurrentFastMCP,   # 현재 FastMCP 서버 인스턴스 주입
    CurrentHeaders,   # HTTP 헤더 주입 (HTTP 전송 시)
)

mcp = FastMCP("Depends 예제 서버")


# ============================================================
# 1. 가장 기본적인 Depends: 일반 함수
# ============================================================
# LLM은 'config' 파라미터를 알지 못합니다.
# 도구 호출 시 get_app_config() 함수가 자동으로 실행되어 값이 주입됩니다.

def get_app_config() -> dict:
    """
    앱 설정을 반환하는 의존성 함수.
    실제로는 환경변수, 설정 파일, DB 등에서 읽어올 수 있습니다.
    """
    return {
        "app_name": "My MCP App",
        "version": "2.0.0",
        "max_results": 10,
        "debug": os.getenv("DEBUG", "false").lower() == "true",
    }


@mcp.tool()
def search_data(
    query: str,                                  # ← LLM이 제공
    limit: int = 5,                              # ← LLM이 제공 (기본값 있음)
    config: dict = Depends(get_app_config),      # ← 서버가 자동 주입 (LLM 모름)
) -> dict:
    """
    데이터를 검색합니다.

    Args:
        query: 검색할 키워드
        limit: 결과 최대 개수 (기본값: 5)
    """
    # config는 LLM이 제공하지 않았지만 함수 내에서 사용 가능
    actual_limit = min(limit, config["max_results"])  # 설정값으로 제한

    return {
        "검색어": query,
        "결과수": actual_limit,
        "앱버전": config["version"],
        "디버그모드": config["debug"],
        "결과": [f"{query}_결과_{i}" for i in range(actual_limit)],
    }


# ============================================================
# 2. async 함수를 의존성으로 사용
# ============================================================
# 비동기 작업이 필요한 경우 async 함수도 의존성으로 사용 가능합니다.
# DB 연결, HTTP 요청, 파일 읽기 등에 유용합니다.

async def get_current_timestamp() -> str:
    """현재 타임스탬프를 반환하는 비동기 의존성"""
    # 실제로는: await asyncio.sleep(0) 후 NTP 서버에서 정확한 시간 조회 가능
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


async def get_server_stats() -> dict:
    """서버 통계를 조회하는 비동기 의존성"""
    # 실제로는 DB나 모니터링 시스템에서 조회
    return {
        "uptime_seconds": int(time.time() % 86400),
        "active_connections": 42,
        "requests_today": 1337,
    }


@mcp.tool()
async def get_system_status(
    include_details: bool = False,               # ← LLM이 제공
    timestamp: str = Depends(get_current_timestamp),   # ← 자동 주입
    stats: dict = Depends(get_server_stats),           # ← 자동 주입
) -> dict:
    """
    서버 시스템 상태를 조회합니다.

    Args:
        include_details: 세부 통계 포함 여부
    """
    result: dict = {
        "상태": "정상",
        "조회시간": timestamp,  # LLM이 제공하지 않았지만 사용 가능
    }

    if include_details:
        result["세부정보"] = stats

    return result


# ============================================================
# 3. Context Manager를 의존성으로 사용
# ============================================================
# 리소스를 열고 닫아야 하는 경우 context manager를 사용합니다.
# 도구 실행 전에 열리고, 실행 후에 자동으로 닫힙니다.

@contextmanager
def get_db_connection():
    """
    데이터베이스 연결을 제공하는 context manager 의존성.

    yield 전: 리소스 초기화 (연결 열기)
    yield:    의존성 값 제공
    yield 후: 리소스 정리 (연결 닫기)
    """
    print("[DB] 연결 시작...")
    connection = {
        "id": "conn_12345",
        "host": "localhost",
        "database": "myapp_db",
        "status": "connected"
    }

    try:
        yield connection  # 이 값이 파라미터로 주입됨
    finally:
        # 도구 실행 완료 후 항상 실행됨 (예외 발생해도)
        print("[DB] 연결 종료...")


@mcp.tool()
def query_database(
    sql: str,                                         # ← LLM이 제공
    conn: dict = Depends(get_db_connection),          # ← context manager로 자동 주입
) -> dict:
    """
    데이터베이스 쿼리를 실행합니다.

    Args:
        sql: 실행할 SQL 쿼리문
    """
    # conn은 context manager의 yield 값 (도구 종료 시 자동 정리)
    return {
        "연결ID": conn["id"],
        "데이터베이스": conn["database"],
        "실행쿼리": sql,
        "결과": f"[시뮬레이션] '{sql}' 실행 완료",
        "영향받은_행수": 5,
    }


# ============================================================
# 4. Async Context Manager를 의존성으로 사용
# ============================================================

@asynccontextmanager
async def get_http_client():
    """HTTP 클라이언트를 제공하는 async context manager 의존성"""
    print("[HTTP] 클라이언트 초기화...")
    client = {
        "base_url": "https://api.example.com",
        "timeout": 30,
        "session_id": "sess_abcde",
    }

    try:
        yield client
    finally:
        print("[HTTP] 클라이언트 정리...")


@mcp.tool()
async def fetch_external_data(
    endpoint: str,                                         # ← LLM이 제공
    client: dict = Depends(get_http_client),               # ← 자동 주입
) -> dict:
    """
    외부 API에서 데이터를 가져옵니다.

    Args:
        endpoint: 호출할 API 경로 (예: /users, /products)
    """
    url = f"{client['base_url']}{endpoint}"

    return {
        "요청URL": url,
        "세션ID": client["session_id"],
        "타임아웃": f"{client['timeout']}초",
        "응답": f"[시뮬레이션] {url} 에서 데이터 수신",
    }


# ============================================================
# 5. 중첩 의존성 (Depends가 다른 Depends를 가짐)
# ============================================================
# 의존성은 중첩될 수 있습니다: Tool → A → B → C 순으로 해결됩니다.

def get_environment() -> str:
    """실행 환경을 반환 (개발/운영)"""
    return os.getenv("APP_ENV", "development")


def get_log_level(env: str = Depends(get_environment)) -> str:
    """
    환경에 따른 로그 레벨을 결정하는 의존성.
    get_environment 의존성에 의존합니다 (중첩!).
    """
    if env == "production":
        return "WARNING"
    elif env == "staging":
        return "INFO"
    else:
        return "DEBUG"


def get_logger_config(
    env: str = Depends(get_environment),       # 재사용: 같은 의존성 중복 주입 없음
    level: str = Depends(get_log_level),       # 중첩 의존성
) -> dict:
    """
    로거 설정을 구성하는 의존성.
    두 개의 다른 의존성에 의존합니다.
    """
    return {
        "환경": env,
        "레벨": level,
        "파일": f"/var/log/app_{env}.log",
        "포맷": "%(asctime)s [%(levelname)s] %(message)s",
    }


@mcp.tool()
def write_log(
    message: str,                                         # ← LLM이 제공
    level: str = "INFO",                                  # ← LLM이 제공 (기본값)
    logger_config: dict = Depends(get_logger_config),     # ← 중첩 의존성으로 자동 주입
) -> dict:
    """
    로그를 기록합니다.

    Args:
        message: 기록할 로그 메시지
        level: 로그 레벨 (DEBUG/INFO/WARNING/ERROR)
    """
    return {
        "기록됨": True,
        "메시지": message,
        "레벨": level,
        "설정된_환경": logger_config["환경"],
        "설정된_최소레벨": logger_config["레벨"],
        "로그파일": logger_config["파일"],
    }


# ============================================================
# 6. 내장 의존성 사용: CurrentContext
# ============================================================
# FastMCP는 기본 제공 의존성을 가지고 있습니다.
# CurrentContext: 현재 MCP Context를 Depends 방식으로 주입

@mcp.tool()
async def process_with_injected_context(
    data: str,                                        # ← LLM이 제공
    ctx: Context = Depends(CurrentContext),           # ← 내장 의존성으로 Context 주입
) -> dict:
    """
    CurrentContext를 사용하여 Context를 주입받는 예제.
    ctx: Context 타입 힌트와 동일하게 동작하지만,
    명시적으로 Depends를 통해 주입받는 방식을 보여줍니다.

    Args:
        data: 처리할 데이터
    """
    await ctx.info(f"데이터 처리 중: {data}")

    return {
        "처리된_데이터": data.upper(),
        "요청ID": ctx.request_id,
        "주입방식": "Depends(CurrentContext) 사용",
    }


# ============================================================
# 7. 내장 의존성 사용: CurrentFastMCP
# ============================================================
# CurrentFastMCP: 현재 서버 인스턴스를 주입받습니다.
# 서버 메타데이터나 다른 도구 정보에 접근할 때 유용합니다.

@mcp.tool()
async def get_server_info(
    server: FastMCP = Depends(CurrentFastMCP),   # ← 서버 인스턴스 자동 주입
) -> dict:
    """
    현재 MCP 서버의 정보를 반환합니다.
    CurrentFastMCP 의존성으로 서버 인스턴스에 접근합니다.
    """
    return {
        "서버명": server.name,
        "주입방식": "Depends(CurrentFastMCP) 사용",
        "설명": "LLM이 이 파라미터를 알지 못하지만 서버가 자동으로 주입합니다",
    }


# ============================================================
# 8. 실용 예제: 인증 토큰 검증
# ============================================================
# 실제 서비스에서 자주 사용되는 패턴:
# 요청 헤더에서 인증 정보를 읽어 사용자를 검증합니다.

def get_api_key(
    headers: dict = Depends(CurrentHeaders),   # ← HTTP 헤더 자동 주입
) -> str:
    """
    HTTP 헤더에서 API 키를 추출하는 의존성.
    Authorization 헤더 또는 X-API-Key 헤더를 확인합니다.
    HTTP 전송 모드에서만 실제 헤더가 제공됩니다.
    """
    # Authorization: Bearer <token> 형식 확인
    auth_header = headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]  # "Bearer " 이후의 토큰 반환

    # X-API-Key 헤더 확인
    api_key = headers.get("x-api-key", "")
    if api_key:
        return api_key

    # 헤더가 없으면 (stdio 모드 등) 기본값 반환
    return "no-auth-in-stdio-mode"


def get_current_user(api_key: str = Depends(get_api_key)) -> dict:
    """
    API 키로 사용자 정보를 조회하는 의존성.
    get_api_key 의존성에 의존합니다 (중첩).
    """
    # 실제로는 DB에서 API 키로 사용자 조회
    users_db = {
        "key_admin_123": {"id": "u001", "name": "관리자", "role": "admin"},
        "key_user_456":  {"id": "u002", "name": "일반사용자", "role": "user"},
    }

    user = users_db.get(api_key)
    if user:
        return user

    # 인증 실패 시 기본 사용자 반환 (실제로는 예외 발생)
    return {"id": "anonymous", "name": "익명", "role": "guest"}


@mcp.tool()
def protected_operation(
    action: str,                                          # ← LLM이 제공
    user: dict = Depends(get_current_user),               # ← 중첩 의존성으로 자동 주입
) -> dict:
    """
    인증된 사용자만 실행 가능한 보호된 작업을 수행합니다.
    API 키는 LLM이 알지 못하며 서버가 헤더에서 자동으로 읽습니다.

    Args:
        action: 수행할 작업 이름
    """
    if user["role"] == "guest":
        return {
            "성공": False,
            "오류": "인증이 필요합니다. API 키를 Authorization 헤더에 제공하세요.",
        }

    if user["role"] != "admin" and action.startswith("admin_"):
        return {
            "성공": False,
            "오류": f"'{user['name']}'는 관리자 작업을 수행할 권한이 없습니다.",
        }

    return {
        "성공": True,
        "수행자": user["name"],
        "역할": user["role"],
        "작업": action,
        "결과": f"'{action}' 작업이 성공적으로 완료되었습니다.",
    }


# ============================================================
# 9. 요약: LLM 파라미터 vs Depends 파라미터 비교
# ============================================================

def get_request_metadata(
    ctx: Context = Depends(CurrentContext),
    server: FastMCP = Depends(CurrentFastMCP),
    headers: dict = Depends(CurrentHeaders),
) -> dict:
    """여러 내장 의존성을 조합하는 의존성"""
    return {
        "request_id": ctx.request_id,
        "server_name": server.name,
        "has_auth": "authorization" in headers,
    }


@mcp.tool()
async def demonstrate_depends(
    # ↓ LLM이 제공하는 파라미터 (AI가 스키마에서 보고 값 제공)
    user_input: str,
    count: int = 3,

    # ↓ Depends로 주입되는 파라미터 (AI 스키마에서 숨겨짐)
    config: dict = Depends(get_app_config),
    meta: dict = Depends(get_request_metadata),
) -> dict:
    """
    LLM 제공 파라미터와 Depends 주입 파라미터의 차이를 보여줍니다.

    Args:
        user_input: LLM이 직접 제공하는 텍스트
        count: LLM이 직접 제공하는 숫자 (기본값: 3)
    """
    return {
        "=== LLM이 제공한 값 ===": {
            "user_input": user_input,
            "count": count,
        },
        "=== 서버가 자동 주입한 값 ===": {
            "앱버전(config에서)": config["version"],
            "요청ID(Context에서)": meta["request_id"],
            "서버명(FastMCP에서)": meta["server_name"],
            "인증여부(Headers에서)": meta["has_auth"],
        },
    }


# ============================================================
# 10. Annotated + Field: 파라미터 메타데이터 제공
# ============================================================
# Pydantic 모델 없이 개별 파라미터에 메타데이터를 붙이는 방법입니다.
#
# 기본 타입 힌트:
#   text: str
#     → AI가 받는 스키마: {"type": "string"}
#
# Annotated + Field 사용:
#   text: Annotated[str, Field(description="...", min_length=1)]
#     → AI가 받는 스키마: {"type": "string", "description": "...", "minLength": 1}
#
# Field()의 주요 옵션:
#   description  - 파라미터 설명 (AI가 읽는 핵심 정보)
#   default      - 기본값 (없으면 필수 파라미터)
#   ge/gt/le/lt  - 숫자 범위 (이상/초과/이하/미만)
#   min_length / max_length - 문자열 길이 제한
#   pattern      - 정규식 패턴
#   examples     - 예시 값 목록

@mcp.tool()
def create_post(
    title: Annotated[
        str,
        Field(description="게시글 제목 (5~100자)", min_length=5, max_length=100),
    ],
    content: Annotated[
        str,
        Field(description="게시글 본문", min_length=1, max_length=5000),
    ],
    category: Annotated[
        str,
        Field(
            description="카테고리",
            examples=["기술", "일상", "질문"],
        ),
    ] = "일반",
    view_count: Annotated[
        int,
        Field(description="초기 조회수", ge=0, le=1000),
    ] = 0,
) -> dict:
    """
    게시글을 작성합니다.
    Annotated + Field로 각 파라미터에 설명과 제약조건을 추가합니다.

    Args:
        title: 게시글 제목 (5~100자)
        content: 게시글 본문
        category: 카테고리 (기본값: 일반)
        view_count: 초기 조회수 (기본값: 0)
    """
    import uuid
    return {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "content": content[:50] + "..." if len(content) > 50 else content,
        "category": category,
        "view_count": view_count,
    }


@mcp.tool()
def calculate_discount(
    price: Annotated[
        float,
        Field(description="원래 가격 (원)", gt=0),
    ],
    rate: Annotated[
        float,
        Field(description="할인율 (0.0 ~ 1.0, 예: 0.2 = 20% 할인)", ge=0.0, le=1.0),
    ],
    coupon_code: Annotated[
        str,
        Field(
            description="쿠폰 코드 (선택, 영문 대문자 4자리)",
            pattern=r"^[A-Z]{4}$",
        ),
    ] = "",
) -> dict:
    """
    가격에 할인을 적용합니다.
    숫자 범위(gt/ge/le)와 문자열 패턴(pattern) 제약조건 예시입니다.

    Args:
        price: 원래 가격 (0보다 커야 함)
        rate: 할인율 (0.0~1.0)
        coupon_code: 쿠폰 코드 (선택, 영문 대문자 4자리)
    """
    discounted = price * (1 - rate)
    bonus = 500 if coupon_code else 0  # 쿠폰 사용 시 추가 할인

    return {
        "원가": price,
        "할인율": f"{rate * 100:.0f}%",
        "할인가": round(discounted - bonus, 2),
        "절약금액": round(price - discounted + bonus, 2),
        "쿠폰적용": bool(coupon_code),
    }


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("Depends 예제 서버를 시작합니다...")
    print()
    print("핵심 개념:")
    print("  LLM 제공 파라미터  → 일반 타입 힌트 (str, int, ...)")
    print("  서버 주입 파라미터 → Depends(함수) 기본값 사용")
    print("  파라미터 메타데이터 → Annotated[타입, Field(...)]")
    print()
    print("제공하는 도구:")
    print("  search_data              - 기본 Depends (일반 함수)")
    print("  get_system_status        - async 함수 의존성")
    print("  query_database           - context manager 의존성")
    print("  fetch_external_data      - async context manager 의존성")
    print("  write_log                - 중첩 의존성")
    print("  process_with_injected_context - Depends(CurrentContext)")
    print("  get_server_info          - Depends(CurrentFastMCP)")
    print("  protected_operation      - 인증 패턴 (헤더 → API키 → 사용자)")
    print("  demonstrate_depends      - LLM vs Depends 비교")
    print("  create_post              - Annotated + Field (description, 길이 제한)")
    print("  calculate_discount       - Annotated + Field (숫자 범위, 패턴)")
    mcp.run()
