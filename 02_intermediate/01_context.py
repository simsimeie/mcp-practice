"""
================================================================================
FastMCP 중급 01: Context (컨텍스트) 활용
================================================================================

목표: Context 객체를 통해 도구 실행 중 추가 기능을 사용하는 법을 배웁니다.

Context는 도구나 리소스 함수에 주입되는 특별한 객체로,
MCP 서버와 클라이언트 간의 풍부한 상호작용을 가능하게 합니다.

Context의 주요 기능:
  1. 로깅: info, debug, warning, error 메시지를 클라이언트에 전달
  2. 진행상황: report_progress로 긴 작업의 진행률 보고
  3. 리소스 읽기: 다른 리소스를 도구 내에서 읽기
  4. 요청 정보: request_id, client_id 등

중요: Context를 사용하는 함수는 반드시 async 함수여야 합니다!

================================================================================
"""

import asyncio  # 비동기 처리를 위한 모듈
from fastmcp import FastMCP, Context  # Context 임포트가 중요!

mcp = FastMCP("Context 예제 서버")


# ============================================================
# 1. 기본 로깅
# ============================================================
# Context를 함수 인자로 받으면 FastMCP가 자동으로 주입합니다.
# 타입 힌트 `ctx: Context`가 있어야 합니다.

@mcp.tool()
async def process_with_logging(data: str, ctx: Context) -> str:
    """
    데이터를 처리하면서 로그를 남기는 도구입니다.

    Context의 로깅 기능을 활용합니다:
    - ctx.debug(): 개발 중 상세 디버그 정보
    - ctx.info(): 일반적인 진행 상황
    - ctx.warning(): 주의가 필요한 상황
    - ctx.error(): 오류 상황

    Args:
        data: 처리할 데이터
        ctx: MCP Context (FastMCP가 자동으로 주입, AI가 직접 제공하지 않음)
    """
    # 디버그 로그: 개발 중 상세 정보 출력
    await ctx.debug(f"입력 데이터 수신: '{data}' (길이: {len(data)})")

    # 정보 로그: 주요 진행 상황
    await ctx.info("데이터 처리를 시작합니다...")

    # 실제 처리 로직
    if len(data) == 0:
        # 경고 로그: 비어있지만 처리는 가능한 상황
        await ctx.warning("빈 데이터가 입력되었습니다!")
        return "빈 데이터"

    if len(data) > 100:
        # 경고: 처리는 하지만 주의 필요
        await ctx.warning(f"데이터가 너무 깁니다 ({len(data)}자). 처음 100자만 처리합니다.")
        data = data[:100]

    result = data.upper()

    # 완료 로그
    await ctx.info(f"처리 완료! 결과: '{result}'")

    return result


# ============================================================
# 2. 진행상황(Progress) 보고
# ============================================================
# 시간이 걸리는 작업에서 AI에게 진행률을 알려줄 수 있습니다.

@mcp.tool()
async def long_running_task(steps: int, ctx: Context) -> str:
    """
    시간이 걸리는 작업의 진행상황을 보고하는 예제입니다.

    report_progress(current, total)로 진행률을 알립니다.
    클라이언트는 이를 받아 진행 표시줄 등을 보여줄 수 있습니다.

    Args:
        steps: 수행할 단계 수 (1-10)
        ctx: MCP Context
    """
    # 입력값 검증
    steps = max(1, min(steps, 10))  # 1~10 범위로 제한

    await ctx.info(f"총 {steps}단계 작업을 시작합니다...")

    results = []

    for i in range(steps):
        # 진행상황 보고: (현재 단계, 전체 단계)
        await ctx.report_progress(i, steps)

        await ctx.info(f"단계 {i + 1}/{steps} 처리 중...")

        # 실제 작업 시뮬레이션 (0.1초 대기)
        await asyncio.sleep(0.1)

        results.append(f"단계{i + 1}완료")

    # 100% 완료 보고
    await ctx.report_progress(steps, steps)
    await ctx.info("모든 단계 완료!")

    return f"작업 완료: {', '.join(results)}"


# ============================================================
# 3. 다른 리소스 읽기
# ============================================================
# 도구 내에서 ctx.read_resource()로 다른 리소스를 읽을 수 있습니다.

# 먼저 읽힐 리소스를 정의합니다
@mcp.resource("config://database")
def get_db_config() -> dict:
    """데이터베이스 설정 리소스"""
    return {
        "host": "localhost",
        "port": 5432,
        "database": "myapp",
        "pool_size": 10
    }

@mcp.resource("config://api")
def get_api_config() -> dict:
    """API 설정 리소스"""
    return {
        "base_url": "https://api.example.com",
        "timeout": 30,
        "retry_count": 3
    }


@mcp.tool()
async def diagnose_system(ctx: Context) -> dict:
    """
    시스템 설정을 읽어 진단 정보를 반환합니다.

    ctx.read_resource()로 같은 서버의 리소스를 읽을 수 있습니다.
    이를 통해 도구들이 서로 협력할 수 있습니다.

    Args:
        ctx: MCP Context
    """
    await ctx.info("시스템 진단을 시작합니다...")

    # 리소스 읽기: URI를 지정하여 해당 리소스의 데이터를 가져옴
    await ctx.debug("데이터베이스 설정 읽는 중...")
    db_config_resources = await ctx.read_resource("config://database")

    await ctx.debug("API 설정 읽는 중...")
    api_config_resources = await ctx.read_resource("config://api")

    await ctx.report_progress(50, 100)

    # read_resource는 리소스 컨텐츠 목록을 반환합니다
    # 첫 번째 항목의 text 필드에 실제 데이터가 있습니다
    import json
    db_config = json.loads(db_config_resources[0].text)
    api_config = json.loads(api_config_resources[0].text)

    await ctx.report_progress(100, 100)
    await ctx.info("진단 완료!")

    return {
        "상태": "정상",
        "데이터베이스": {
            "호스트": db_config["host"],
            "포트": db_config["port"],
            "연결_가능": True  # 실제로는 연결 테스트 수행
        },
        "API": {
            "기본URL": api_config["base_url"],
            "타임아웃": f"{api_config['timeout']}초",
            "접근_가능": True  # 실제로는 ping 테스트 수행
        }
    }


# ============================================================
# 4. 요청 정보 활용
# ============================================================
# Context에서 현재 요청에 대한 메타데이터를 가져올 수 있습니다.

@mcp.tool()
async def get_request_info(ctx: Context) -> dict:
    """
    현재 MCP 요청의 메타데이터를 반환합니다.

    Context에서 요청 정보를 조회합니다:
    - request_id: 이 요청의 고유 ID
    - client_id: 연결된 클라이언트 ID

    Args:
        ctx: MCP Context
    """
    await ctx.info("요청 정보를 조회합니다...")

    return {
        "요청ID": ctx.request_id,
        "클라이언트ID": ctx.client_id,
        "메시지": "Context에서 요청 메타데이터를 조회했습니다"
    }


# ============================================================
# 5. Context를 활용한 복잡한 작업 흐름
# ============================================================

@mcp.tool()
async def analyze_text(text: str, ctx: Context) -> dict:
    """
    텍스트를 분석하여 다양한 통계를 반환합니다.
    진행 단계마다 로그와 진행률을 보고합니다.

    Args:
        text: 분석할 텍스트
        ctx: MCP Context
    """
    await ctx.info(f"텍스트 분석 시작 (입력 길이: {len(text)}자)")

    total_steps = 4
    results = {}

    # 단계 1: 기본 통계
    await ctx.report_progress(0, total_steps)
    await ctx.debug("기본 통계 계산 중...")
    results["기본통계"] = {
        "총_글자수": len(text),
        "공백_제외_글자수": len(text.replace(" ", "")),
        "단어수": len(text.split()),
        "줄수": len(text.splitlines())
    }

    # 단계 2: 문자 분석
    await ctx.report_progress(1, total_steps)
    await ctx.debug("문자 유형 분석 중...")
    results["문자분석"] = {
        "한글수": sum(1 for c in text if '\uAC00' <= c <= '\uD7A3'),
        "영문수": sum(1 for c in text if c.isalpha() and c.isascii()),
        "숫자수": sum(1 for c in text if c.isdigit()),
        "특수문자수": sum(1 for c in text if not c.isalnum() and not c.isspace())
    }

    # 단계 3: 단어 빈도
    await ctx.report_progress(2, total_steps)
    await ctx.debug("단어 빈도 분석 중...")
    words = text.lower().split()
    word_freq: dict[str, int] = {}
    for word in words:
        word = word.strip(".,!?;:")
        if word:
            word_freq[word] = word_freq.get(word, 0) + 1
    # 상위 5개 단어
    top_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:5]
    results["상위단어"] = dict(top_words)

    # 단계 4: 완료
    await ctx.report_progress(3, total_steps)
    await ctx.info("분석 완료!")
    await ctx.report_progress(total_steps, total_steps)

    return results


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("Context 예제 서버를 시작합니다...")
    print()
    print("제공하는 도구:")
    print("  process_with_logging  - 로깅 기능 데모")
    print("  long_running_task     - 진행상황 보고 데모")
    print("  diagnose_system       - 리소스 읽기 데모")
    print("  get_request_info      - 요청 메타데이터 데모")
    print("  analyze_text          - 복합 Context 활용 데모")
    mcp.run()
