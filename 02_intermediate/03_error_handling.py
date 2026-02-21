"""
================================================================================
FastMCP 중급 03: 에러 처리 패턴
================================================================================

목표: MCP 도구와 리소스에서 오류를 우아하게 처리하는 방법을 배웁니다.

MCP에서 오류를 처리하는 주요 방법:
  1. 예외(Exception) 발생: MCP 프로토콜이 자동으로 오류를 클라이언트에 전달
  2. 오류 결과 반환: 딕셔너리로 성공/실패 상태 반환
  3. 타입 검증 오류: Pydantic이 자동으로 처리

오류 처리 시 고려사항:
  - 오류 메시지는 AI가 이해할 수 있도록 명확하게 작성
  - 복구 방법이나 대안을 함께 제시
  - 민감한 정보(패스워드, 토큰 등)는 오류 메시지에 포함하지 않음

================================================================================
"""

from typing import Optional
from fastmcp import FastMCP, Context
from fastmcp.exceptions import ResourceError  # MCP 전용 예외 클래스

mcp = FastMCP("에러 처리 예제 서버")


# ============================================================
# 1. 예외를 발생시키는 방법
# ============================================================
# Python 표준 예외를 그대로 사용하면 됩니다.
# FastMCP가 자동으로 MCP 오류 응답으로 변환합니다.

@mcp.tool()
def divide(numerator: float, denominator: float) -> float:
    """
    두 수를 나눕니다. (0으로 나누기 오류 처리 예시)

    Args:
        numerator: 분자
        denominator: 분모 (0이면 오류 발생)

    Returns:
        나눗셈 결과

    Raises:
        ValueError: 분모가 0인 경우
    """
    # 일반 Python 예외를 발생시키면 됩니다.
    # FastMCP가 이를 MCP 프로토콜 오류로 변환합니다.
    if denominator == 0:
        raise ValueError(
            "분모가 0입니다. 0이 아닌 숫자를 분모로 사용해주세요."
        )

    return numerator / denominator


@mcp.tool()
def get_element(items: list[str], index: int) -> str:
    """
    리스트에서 특정 인덱스의 요소를 가져옵니다.

    Args:
        items: 문자열 리스트
        index: 가져올 인덱스 (0부터 시작)

    Returns:
        해당 인덱스의 요소

    Raises:
        IndexError: 인덱스가 범위를 벗어난 경우
        ValueError: 빈 리스트인 경우
    """
    if not items:
        raise ValueError("리스트가 비어 있습니다. 최소 하나의 항목이 있어야 합니다.")

    if index < 0 or index >= len(items):
        raise IndexError(
            f"인덱스 {index}가 범위를 벗어났습니다. "
            f"유효한 범위: 0 ~ {len(items) - 1}"
        )

    return items[index]


# ============================================================
# 2. 오류 결과를 반환하는 방법 (예외 없이)
# ============================================================
# 예외 대신 성공/실패를 딕셔너리로 반환하는 패턴
# 도구가 항상 응답을 반환하되, 성공 여부를 포함

USERS_DB = {
    "u001": {"이름": "김철수", "역할": "admin"},
    "u002": {"이름": "이영희", "역할": "user"},
}

@mcp.tool()
def find_user(user_id: str) -> dict:
    """
    사용자를 조회합니다. (오류 결과 반환 패턴)

    예외를 발생시키는 대신, 성공/실패 상태를 딕셔너리로 반환합니다.
    AI가 오류 상황을 이해하고 적절히 대응할 수 있습니다.

    Args:
        user_id: 조회할 사용자 ID

    Returns:
        성공: {"success": True, "user": {...}}
        실패: {"success": False, "error": "오류 설명", "suggestion": "해결 방법"}
    """
    user = USERS_DB.get(user_id)

    if user:
        return {
            "success": True,
            "user": {"id": user_id, **user}
        }
    else:
        return {
            "success": False,
            "error": f"사용자 '{user_id}'를 찾을 수 없습니다",
            "suggestion": f"사용 가능한 사용자 ID: {', '.join(USERS_DB.keys())}",
        }


# ============================================================
# 3. 리소스에서의 오류 처리
# ============================================================
# 리소스에서는 ResourceError를 사용하는 것이 권장됩니다.

@mcp.resource("report://{report_id}")
def get_report(report_id: str) -> dict:
    """
    보고서를 가져옵니다.

    리소스를 찾을 수 없을 때 ResourceError를 발생시킵니다.

    Args:
        report_id: 조회할 보고서 ID
    """
    # 샘플 보고서 데이터
    reports = {
        "monthly-2024-01": {"제목": "2024년 1월 월간 보고서", "상태": "완료"},
        "quarterly-2024-Q1": {"제목": "2024년 1분기 보고서", "상태": "검토중"},
    }

    report = reports.get(report_id)

    if not report:
        # ResourceError: 리소스를 찾을 수 없을 때 사용하는 MCP 전용 예외
        raise ResourceError(
            f"보고서 '{report_id}'를 찾을 수 없습니다. "
            f"사용 가능한 보고서: {', '.join(reports.keys())}"
        )

    return {"보고서ID": report_id, **report}


# ============================================================
# 4. 외부 API 오류 처리 (실제 HTTP 요청 시뮬레이션)
# ============================================================

@mcp.tool()
async def fetch_external_data(url: str, ctx: Context) -> dict:
    """
    외부 URL에서 데이터를 가져옵니다. (HTTP 오류 처리 패턴)

    실제 환경에서 외부 API를 호출할 때의 오류 처리 패턴을 보여줍니다.

    Args:
        url: 데이터를 가져올 URL
        ctx: MCP Context (로깅용)

    Returns:
        가져온 데이터 또는 오류 정보
    """
    import httpx

    await ctx.info(f"URL 요청 중: {url}")

    try:
        # 실제 HTTP 요청
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)

            # HTTP 상태 코드 확인
            response.raise_for_status()

            await ctx.info(f"요청 성공 (상태: {response.status_code})")
            return {
                "success": True,
                "status_code": response.status_code,
                "content_type": response.headers.get("content-type", "unknown"),
                "data_size": f"{len(response.content)} bytes"
            }

    except httpx.TimeoutException:
        # 타임아웃 오류
        await ctx.error(f"요청 타임아웃: {url}")
        return {
            "success": False,
            "error": "요청이 시간 초과되었습니다 (10초)",
            "url": url,
            "suggestion": "URL이 올바른지 확인하거나 나중에 다시 시도해주세요"
        }

    except httpx.HTTPStatusError as e:
        # HTTP 오류 상태 (4xx, 5xx)
        await ctx.error(f"HTTP 오류: {e.response.status_code}")
        return {
            "success": False,
            "error": f"HTTP 오류: {e.response.status_code}",
            "url": url,
            "suggestion": _get_http_error_suggestion(e.response.status_code)
        }

    except httpx.RequestError as e:
        # 네트워크 오류 (DNS 실패, 연결 거부 등)
        await ctx.error(f"네트워크 오류: {str(e)}")
        return {
            "success": False,
            "error": "네트워크 오류가 발생했습니다",
            "url": url,
            "suggestion": "네트워크 연결을 확인하고 URL이 올바른지 확인해주세요"
        }

    except Exception as e:
        # 예상치 못한 오류는 로그를 남기고 일반 오류 반환
        await ctx.error(f"예상치 못한 오류: {type(e).__name__}: {str(e)}")
        raise  # 예상치 못한 오류는 다시 발생시켜 MCP가 처리하게 함


def _get_http_error_suggestion(status_code: int) -> str:
    """HTTP 상태 코드에 따른 해결 방법 제안"""
    suggestions = {
        400: "요청 형식이 잘못되었습니다. URL을 확인해주세요",
        401: "인증이 필요합니다. 인증 토큰을 확인해주세요",
        403: "접근 권한이 없습니다",
        404: "해당 리소스를 찾을 수 없습니다. URL을 확인해주세요",
        429: "요청이 너무 많습니다. 잠시 후 다시 시도해주세요",
        500: "서버 내부 오류입니다. 나중에 다시 시도해주세요",
        503: "서비스를 일시적으로 사용할 수 없습니다",
    }
    return suggestions.get(status_code, f"HTTP {status_code} 오류가 발생했습니다")


# ============================================================
# 5. 부분 실패 처리 (일부는 성공, 일부는 실패)
# ============================================================

@mcp.tool()
def process_batch(items: list[str]) -> dict:
    """
    여러 항목을 일괄 처리합니다. 일부가 실패해도 나머지를 계속 처리합니다.

    배치 처리에서 부분 실패를 처리하는 패턴을 보여줍니다.

    Args:
        items: 처리할 항목 목록

    Returns:
        성공/실패 항목 목록과 요약
    """
    results = {
        "성공": [],
        "실패": [],
        "요약": {}
    }

    for item in items:
        try:
            # 간단한 처리 로직 (실제로는 더 복잡한 작업)
            if not item.strip():
                raise ValueError("빈 항목은 처리할 수 없습니다")

            if len(item) > 20:
                raise ValueError(f"항목이 너무 깁니다 ({len(item)}자, 최대 20자)")

            # 처리 성공
            processed = item.strip().upper()
            results["성공"].append({"원본": item, "결과": processed})

        except ValueError as e:
            # 처리 실패 (해당 항목만 실패, 나머지는 계속)
            results["실패"].append({"항목": item, "오류": str(e)})

    # 요약 추가
    total = len(items)
    success_count = len(results["성공"])
    fail_count = len(results["실패"])

    results["요약"] = {
        "총_항목수": total,
        "성공": success_count,
        "실패": fail_count,
        "성공률": f"{success_count / total * 100:.1f}%" if total > 0 else "0%"
    }

    return results


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("에러 처리 예제 서버를 시작합니다...")
    print()
    print("제공하는 도구 및 리소스:")
    print("  divide              - ValueError 발생 예시")
    print("  get_element         - IndexError 발생 예시")
    print("  find_user           - 오류 결과 반환 패턴")
    print("  report://{id}       - ResourceError 예시")
    print("  fetch_external_data - HTTP 오류 처리")
    print("  process_batch       - 부분 실패 처리")
    mcp.run()
