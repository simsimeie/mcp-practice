# 02. 중급 단계 - 실용적인 FastMCP 패턴

## 이 단계에서 배울 것

- **Context**: 로깅, 진행상황 보고, 리소스 읽기
- **Pydantic**: 복잡한 데이터 타입 검증 및 스키마
- **에러 처리**: 우아하게 오류 상황 다루기
- **비동기(Async)**: 비동기 도구와 리소스 작성

---

## 01. Context 활용

**파일:** `01_context.py`

`Context` 객체를 통해 도구 실행 중 추가 기능을 사용할 수 있습니다.

```python
from fastmcp import FastMCP, Context

@mcp.tool()
async def my_tool(query: str, ctx: Context) -> str:
    # 로깅
    await ctx.info("작업을 시작합니다")

    # 진행상황 보고
    await ctx.report_progress(50, 100)

    # 다른 리소스 읽기
    data = await ctx.read_resource("config://settings")

    return "완료"
```

**Context가 제공하는 기능:**
- `ctx.info/debug/warning/error()` - 로그 메시지 전송
- `ctx.report_progress()` - 진행률 보고
- `ctx.read_resource()` - 리소스 읽기
- `ctx.request_id` - 현재 요청 ID
- `ctx.client_id` - 클라이언트 ID

---

## 02. Pydantic 모델

**파일:** `02_pydantic_models.py`

Pydantic 모델로 복잡한 데이터 구조를 타입 안전하게 처리합니다.

```python
from pydantic import BaseModel, Field

class UserProfile(BaseModel):
    name: str = Field(description="사용자 이름")
    age: int = Field(ge=0, le=150, description="나이 (0-150)")
    email: str = Field(pattern=r".*@.*", description="이메일 주소")

@mcp.tool()
def create_user(profile: UserProfile) -> dict:
    """복잡한 사용자 프로필을 생성합니다"""
    return profile.model_dump()
```

**Pydantic의 장점:**
- 자동 타입 검증
- 명확한 스키마 문서화
- 중첩된 복잡한 구조 지원

---

## 03. 에러 처리

**파일:** `03_error_handling.py`

MCP에서 오류를 처리하는 다양한 패턴을 배웁니다.

```
오류 발생 상황:
  - 잘못된 입력값
  - 외부 서비스 오류
  - 리소스를 찾을 수 없음
  - 권한 없음
```

---

## 04. 비동기 처리

**파일:** `04_async.py`

`async/await`를 활용한 비동기 도구와 리소스 작성 방법을 배웁니다.

**언제 비동기가 필요한가?**
- 외부 API 호출 (HTTP 요청)
- 데이터베이스 쿼리
- 파일 I/O
- 여러 작업을 병렬로 실행할 때
