"""
================================================================================
FastMCP 중급 04: 비동기(Async) 처리
================================================================================

목표: async/await를 활용한 비동기 도구와 리소스 작성 방법을 배웁니다.

언제 비동기가 필요한가?
  - HTTP 요청, API 호출
  - 데이터베이스 쿼리
  - 파일 I/O
  - 여러 작업을 동시에 실행할 때 (병렬 처리)

동기 vs 비동기:
  동기: 한 작업이 끝날 때까지 기다림 → 느릴 수 있음
  비동기: 기다리는 동안 다른 작업 수행 → 효율적

FastMCP는 동기/비동기 함수 모두 지원합니다.
Context가 필요한 경우 반드시 async 함수를 사용해야 합니다.

================================================================================
"""

import asyncio
from typing import Optional
from fastmcp import FastMCP, Context

mcp = FastMCP("비동기 예제 서버")


# ============================================================
# 1. 기본 비동기 도구
# ============================================================
# def → async def 로만 바꾸면 비동기 도구가 됩니다.

@mcp.tool()
async def async_greeting(name: str) -> str:
    """
    비동기 방식으로 인사를 건넵니다.

    이 예제에서는 단순히 async def를 사용하는 방법을 보여줍니다.
    실제로는 await가 있는 비동기 작업을 수행해야 async의 의미가 있습니다.

    Args:
        name: 인사할 대상의 이름
    """
    # asyncio.sleep은 비동기 대기입니다 (실제 작업 시뮬레이션)
    await asyncio.sleep(0.01)  # 10ms 대기 (실제로는 API 호출 등)
    return f"안녕하세요, {name}님! (비동기 처리됨)"


# ============================================================
# 2. asyncio.gather로 병렬 처리
# ============================================================
# 여러 비동기 작업을 동시에 실행하면 훨씬 빠릅니다.

async def _fetch_user_data(user_id: str) -> dict:
    """사용자 데이터를 가져오는 내부 함수 (시뮬레이션)"""
    await asyncio.sleep(0.1)  # 실제로는 DB 쿼리 또는 API 호출
    users = {
        "u1": {"이름": "김철수", "팀": "개발팀"},
        "u2": {"이름": "이영희", "팀": "디자인팀"},
        "u3": {"이름": "박지민", "팀": "마케팅팀"},
    }
    return users.get(user_id, {"오류": f"사용자 '{user_id}'를 찾을 수 없음"})

async def _fetch_user_stats(user_id: str) -> dict:
    """사용자 통계를 가져오는 내부 함수 (시뮬레이션)"""
    await asyncio.sleep(0.15)  # 다른 소요 시간
    return {
        "사용자ID": user_id,
        "로그인횟수": 42,
        "마지막_로그인": "2024-01-15"
    }


@mcp.tool()
async def get_user_full_info(user_id: str, ctx: Context) -> dict:
    """
    사용자의 기본 정보와 통계를 동시에 가져옵니다.

    asyncio.gather()를 사용하면 여러 요청을 동시에 실행합니다.
    순차 실행 (0.1 + 0.15 = 0.25초) 대신
    병렬 실행 (max(0.1, 0.15) = 0.15초)으로 더 빠릅니다.

    Args:
        user_id: 조회할 사용자 ID
        ctx: MCP Context
    """
    await ctx.info(f"사용자 '{user_id}' 정보를 병렬로 조회합니다...")

    # 두 비동기 작업을 동시에 실행!
    # 순차 실행이 아닌 병렬 실행으로 시간 절약
    user_data, user_stats = await asyncio.gather(
        _fetch_user_data(user_id),
        _fetch_user_stats(user_id)
    )

    await ctx.info("모든 데이터 조회 완료!")

    return {
        "기본정보": user_data,
        "통계": user_stats
    }


# ============================================================
# 3. 비동기 리소스
# ============================================================
# 리소스도 async def로 정의할 수 있습니다.

@mcp.resource("realtime://system-status")
async def get_system_status() -> dict:
    """
    실시간 시스템 상태를 반환합니다.

    비동기 리소스의 예시입니다.
    실제 환경에서는 모니터링 API를 호출하여 상태를 가져옵니다.
    """
    # 여러 상태를 병렬로 체크
    cpu_task = asyncio.create_task(_check_cpu())
    memory_task = asyncio.create_task(_check_memory())
    disk_task = asyncio.create_task(_check_disk())

    cpu, memory, disk = await asyncio.gather(cpu_task, memory_task, disk_task)

    return {
        "상태": "정상" if all(s["정상"] for s in [cpu, memory, disk]) else "주의",
        "CPU": cpu,
        "메모리": memory,
        "디스크": disk
    }

async def _check_cpu() -> dict:
    await asyncio.sleep(0.05)  # 실제로는 psutil 등으로 체크
    return {"사용률": "35%", "정상": True}

async def _check_memory() -> dict:
    await asyncio.sleep(0.05)
    return {"사용률": "62%", "정상": True}

async def _check_disk() -> dict:
    await asyncio.sleep(0.05)
    return {"사용률": "78%", "정상": True}


# ============================================================
# 4. 타임아웃 처리
# ============================================================

@mcp.tool()
async def fetch_with_timeout(
    operation: str,
    timeout_seconds: float = 5.0,
    ctx: Context = None
) -> dict:
    """
    타임아웃을 설정하여 오래 걸리는 작업을 처리합니다.

    asyncio.wait_for()로 비동기 작업에 시간 제한을 걸 수 있습니다.

    Args:
        operation: 수행할 작업 유형 ("fast", "slow", "timeout")
        timeout_seconds: 최대 대기 시간 (초, 기본값: 5.0)
        ctx: MCP Context
    """
    if ctx:
        await ctx.info(f"'{operation}' 작업을 최대 {timeout_seconds}초 내에 수행합니다")

    # 작업 소요 시간 설정
    durations = {
        "fast": 0.1,    # 빠른 작업 (0.1초)
        "slow": 3.0,    # 느린 작업 (3초)
        "timeout": 10.0  # 타임아웃될 작업 (10초)
    }
    duration = durations.get(operation, 1.0)

    try:
        # wait_for: timeout 초 내에 완료되지 않으면 TimeoutError 발생
        result = await asyncio.wait_for(
            _simulate_work(operation, duration),
            timeout=timeout_seconds
        )
        return {"success": True, "결과": result, "소요_시간": f"{duration}초"}

    except asyncio.TimeoutError:
        return {
            "success": False,
            "오류": f"작업이 {timeout_seconds}초 내에 완료되지 않았습니다",
            "suggestion": "timeout_seconds를 늘리거나 더 빠른 작업을 선택하세요"
        }

async def _simulate_work(name: str, duration: float) -> str:
    """작업을 시뮬레이션하는 내부 함수"""
    await asyncio.sleep(duration)
    return f"'{name}' 작업 완료"


# ============================================================
# 5. 비동기 제너레이터를 활용한 스트리밍 (개념 설명)
# ============================================================
# MCP는 현재 직접적인 스트리밍을 지원하지 않지만,
# 진행상황 보고로 비슷한 효과를 낼 수 있습니다.

@mcp.tool()
async def process_large_dataset(
    item_count: int,
    ctx: Context
) -> dict:
    """
    대용량 데이터를 청크 단위로 처리하고 진행상황을 보고합니다.

    실제 환경에서 수천 개의 항목을 처리할 때의 패턴을 보여줍니다.
    각 청크마다 진행상황을 보고하여 사용자에게 피드백을 줍니다.

    Args:
        item_count: 처리할 항목 수 (1-50)
        ctx: MCP Context
    """
    item_count = max(1, min(item_count, 50))  # 1~50 범위 제한
    chunk_size = 10  # 한 번에 처리할 항목 수

    await ctx.info(f"총 {item_count}개 항목 처리 시작 (청크 크기: {chunk_size})")

    processed = 0
    errors = 0

    # 청크 단위로 처리
    for chunk_start in range(0, item_count, chunk_size):
        chunk_end = min(chunk_start + chunk_size, item_count)
        chunk = range(chunk_start, chunk_end)

        # 청크 내 항목들을 병렬로 처리
        tasks = [_process_single_item(i) for i in chunk]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 결과 집계
        for result in results:
            if isinstance(result, Exception):
                errors += 1
            else:
                processed += 1

        # 진행상황 보고
        await ctx.report_progress(chunk_end, item_count)
        await ctx.debug(f"청크 처리 완료: {chunk_start}~{chunk_end-1}")

    await ctx.info("전체 처리 완료!")

    return {
        "총_항목수": item_count,
        "성공": processed,
        "실패": errors,
        "성공률": f"{processed / item_count * 100:.1f}%"
    }

async def _process_single_item(item_id: int) -> str:
    """단일 항목 처리 시뮬레이션"""
    await asyncio.sleep(0.01)  # 각 항목 처리 시간
    # 5의 배수인 항목은 실패 시뮬레이션
    if item_id % 5 == 4:
        raise ValueError(f"항목 {item_id} 처리 실패")
    return f"항목_{item_id}_처리완료"


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("비동기 처리 예제 서버를 시작합니다...")
    print()
    print("제공하는 도구 및 리소스:")
    print("  async_greeting         - 기본 비동기 도구")
    print("  get_user_full_info     - 병렬 처리 (asyncio.gather)")
    print("  realtime://system-status - 비동기 리소스")
    print("  fetch_with_timeout     - 타임아웃 처리")
    print("  process_large_dataset  - 대용량 데이터 청크 처리")
    mcp.run()
