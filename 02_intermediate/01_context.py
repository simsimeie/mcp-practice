"""
=============================================================
예제 5: Context - 도구 실행 컨텍스트 활용하기
=============================================================

이 예제에서 배우는 것:
  - Context란 무엇인가?
  - ctx.log(), ctx.info(), ctx.warning() 등으로 클라이언트에 로그 전송
  - ctx.report_progress()로 진행 상황 보고
  - ctx.lifespan_context로 서버 상태 공유 데이터 접근
  - ctx.read_resource()로 다른 리소스 읽기
  - ctx.session_id, ctx.request_id로 요청 추적

Context는 도구/리소스/프롬프트 함수에 특별한 "ctx: Context" 파라미터를
추가함으로써 자동으로 주입됩니다. (FastAPI의 Depends와 유사)

중요: Context 파라미터는 AI에게 노출되지 않습니다.
      AI는 이 파라미터의 존재를 알 수 없고, 값을 제공할 수 없습니다.
      FastMCP가 자동으로 주입해 줍니다.
"""

import asyncio
import random
from typing import Any

from fastmcp import FastMCP, Context

mcp = FastMCP(name="Context Demo Server")


# -------------------------------------------------------
# 1. 기본 로깅 - 클라이언트(AI)에게 로그 메시지 전송
#    ctx.debug(), ctx.info(), ctx.warning(), ctx.error()
#    → MCP 클라이언트 로그 시스템으로 전달됨
# -------------------------------------------------------

@mcp.tool()
async def search_database(query: str, ctx: Context) -> list[dict]:
    """
    데이터베이스에서 검색을 수행합니다.
    Context를 사용하여 진행 상황을 로그로 전송합니다.

    Args:
        query: 검색 쿼리 문자열

    Returns:
        검색 결과 목록
    """
    # ctx.info()는 INFO 레벨 로그를 MCP 클라이언트로 전송합니다
    await ctx.info(f"검색 시작: '{query}'")
    await ctx.debug(f"요청 ID: {ctx.request_id}")

    # 검색 시뮬레이션
    await asyncio.sleep(0.1)

    if not query or len(query) < 2:
        # ctx.warning()으로 경고 전송
        await ctx.warning(f"검색 쿼리가 너무 짧습니다: '{query}'")
        return []

    # 결과 생성
    results = [
        {"id": i, "title": f"{query} 관련 항목 {i}", "score": round(random.random(), 3)}
        for i in range(1, 4)
    ]

    await ctx.info(f"검색 완료: {len(results)}개 결과 발견")
    return results


# -------------------------------------------------------
# 2. 진행 상황 보고 - 오래 걸리는 작업에 유용
#    ctx.report_progress(current, total) → 클라이언트에 진행률 전송
# -------------------------------------------------------

@mcp.tool()
async def process_large_dataset(
    dataset_name: str,
    num_records: int,
    ctx: Context,
) -> dict:
    """
    대용량 데이터셋을 처리합니다. 진행 상황을 실시간으로 보고합니다.

    Args:
        dataset_name: 처리할 데이터셋 이름
        num_records: 처리할 레코드 수 (1~100)

    Returns:
        처리 결과 요약
    """
    num_records = max(1, min(num_records, 100))  # 1~100 사이로 제한

    await ctx.info(f"'{dataset_name}' 데이터셋 처리 시작 (총 {num_records}개 레코드)")

    processed = 0
    errors = 0

    for i in range(num_records):
        # 진행 상황 보고: (현재, 전체)
        # 클라이언트가 이 정보를 프로그레스 바 등으로 표시할 수 있음
        await ctx.report_progress(i, num_records)

        # 실제 작업 시뮬레이션
        await asyncio.sleep(0.01)

        # 5% 확률로 에러 발생 시뮬레이션
        if random.random() < 0.05:
            errors += 1
            await ctx.warning(f"레코드 {i+1} 처리 중 경고 발생")
        else:
            processed += 1

        # 25%, 50%, 75% 도달 시 중간 보고
        if (i + 1) in [num_records // 4, num_records // 2, num_records * 3 // 4]:
            progress_pct = ((i + 1) / num_records * 100)
            await ctx.info(f"진행률: {progress_pct:.0f}% 완료")

    # 완료 보고
    await ctx.report_progress(num_records, num_records)
    await ctx.info(f"처리 완료! 성공: {processed}, 오류: {errors}")

    return {
        "dataset": dataset_name,
        "total": num_records,
        "processed": processed,
        "errors": errors,
        "success_rate": f"{processed/num_records*100:.1f}%",
    }


# -------------------------------------------------------
# 3. 세션 상태 저장/읽기
#    ctx.set_state(), ctx.get_state()로 세션간 데이터 공유
#    (같은 MCP 연결/세션 내에서 유지됨)
# -------------------------------------------------------

@mcp.tool()
async def remember_preference(key: str, value: str, ctx: Context) -> str:
    """
    사용자 설정을 세션 상태에 저장합니다.
    저장된 값은 같은 세션 내 다른 도구 호출에서 접근할 수 있습니다.

    Args:
        key: 저장할 설정 키 (예: "language", "theme")
        value: 저장할 값

    Returns:
        저장 확인 메시지
    """
    await ctx.set_state(key, value)
    await ctx.info(f"설정 저장됨: {key} = {value}")
    return f"설정 '{key}'이(가) '{value}'(으)로 저장되었습니다."


@mcp.tool()
async def recall_preference(key: str, ctx: Context) -> str:
    """
    세션 상태에서 저장된 사용자 설정을 읽습니다.

    Args:
        key: 읽을 설정 키

    Returns:
        저장된 값 또는 기본 메시지
    """
    value = await ctx.get_state(key)

    if value is None:
        await ctx.warning(f"설정 '{key}'을 찾을 수 없습니다.")
        return f"설정 '{key}'이 저장되지 않았습니다."

    await ctx.info(f"설정 읽기 성공: {key} = {value}")
    return f"저장된 설정: '{key}' = '{value}'"


# -------------------------------------------------------
# 4. 요청 추적 정보
#    ctx.request_id, ctx.session_id, ctx.transport
# -------------------------------------------------------

@mcp.tool()
async def get_request_info(ctx: Context) -> dict:
    """
    현재 요청의 컨텍스트 정보를 반환합니다.
    디버깅 및 로깅에 유용한 메타데이터를 확인할 수 있습니다.

    Returns:
        요청 ID, 세션 ID, 전송 방식 등의 메타데이터
    """
    await ctx.info("요청 정보 조회 중...")

    return {
        "request_id": ctx.request_id,             # 각 요청마다 고유한 ID
        "session_id": ctx.session_id,             # 연결/세션 ID
        "transport": str(ctx.transport),          # stdio, sse, streamable-http
        "is_background_task": ctx.is_background_task,  # 백그라운드 태스크 여부
    }


# -------------------------------------------------------
# 5. 도구에서 다른 리소스 읽기
#    ctx.read_resource()로 도구 실행 중 리소스 접근
# -------------------------------------------------------

# 예시 리소스 등록
@mcp.resource("data://config/thresholds")
def get_thresholds() -> dict:
    """임계값 설정"""
    return {"max_retries": 3, "timeout_seconds": 30, "min_score": 0.7}


@mcp.tool()
async def validate_score(score: float, ctx: Context) -> dict:
    """
    점수가 임계값 기준을 충족하는지 검증합니다.
    도구 실행 중 리소스를 동적으로 읽어옵니다.

    Args:
        score: 검증할 점수 (0.0 ~ 1.0)

    Returns:
        검증 결과
    """
    await ctx.info("임계값 설정 로드 중...")

    # 도구 실행 중에 다른 리소스 읽기
    # ctx.read_resource()로 등록된 리소스를 읽어올 수 있습니다
    thresholds_result = await ctx.read_resource("data://config/thresholds")

    # ResourceResult에서 데이터 추출
    import json
    thresholds = json.loads(thresholds_result.content[0].text)
    min_score = thresholds["min_score"]

    passed = score >= min_score
    status = "통과" if passed else "실패"

    await ctx.info(f"점수 검증 완료: {score} {'≥' if passed else '<'} {min_score} → {status}")

    return {
        "score": score,
        "threshold": min_score,
        "passed": passed,
        "status": status,
    }


if __name__ == "__main__":
    mcp.run()
