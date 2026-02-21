# 03. 고급 단계 - FastMCP 아키텍처 패턴

## 이 단계에서 배울 것

- **Dependencies**: 의존성 주입으로 서비스 레이어 구성
- **Lifespan**: 서버 시작/종료 시 초기화/정리 작업
- **Composition**: 여러 MCP 서버를 하나로 합성
- **Middleware**: 요청/응답 처리 미들웨어 패턴

---

## 01. 의존성 주입 (Dependencies)

**파일:** `01_dependencies.py`

FastMCP의 의존성 주입 시스템을 통해 서비스 레이어를 구성합니다.

```python
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_client

@mcp.tool()
async def search(query: str, client=Depends(get_http_client)) -> dict:
    response = await client.get(f"https://api.example.com/search?q={query}")
    return response.json()
```

**의존성 주입의 장점:**
- 서비스 레이어 분리 (테스트 용이)
- 리소스 재사용 (DB 연결 풀 등)
- 코드 중복 제거

---

## 02. 서버 생명주기 (Lifespan)

**파일:** `02_lifespan.py`

서버 시작/종료 시 초기화 및 정리 작업을 수행합니다.

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(server: FastMCP):
    # 서버 시작 시 실행
    db = await connect_database()

    yield {"db": db}  # 도구에서 접근 가능한 상태

    # 서버 종료 시 실행
    await db.close()

mcp = FastMCP("서버", lifespan=lifespan)
```

**Lifespan 활용 사례:**
- 데이터베이스 연결 초기화
- 캐시 워밍업
- 외부 서비스 연결
- 리소스 정리

---

## 03. 서버 합성 (Composition)

**파일:** `03_composition.py`

여러 MCP 서버를 하나의 서버로 합성합니다.

```python
main_server = FastMCP("메인 서버")
math_server = FastMCP("수학 서버")
text_server = FastMCP("텍스트 서버")

# 서버 합성: math_server와 text_server의 도구들이 main_server에 포함됨
main_server.mount(math_server, prefix="math")
main_server.mount(text_server, prefix="text")
```

**서버 합성의 장점:**
- 관심사 분리 (각 서버가 특정 기능만 담당)
- 재사용성 (공통 서버를 여러 곳에서 사용)
- 모듈식 아키텍처

---

## 04. 미들웨어 패턴

**파일:** `04_middleware.py`

요청과 응답을 중간에서 처리하는 미들웨어 패턴을 배웁니다.

**미들웨어 활용:**
- 인증/인가
- 요청 로깅
- 응답 변환
- 속도 제한
