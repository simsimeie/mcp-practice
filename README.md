# FastMCP 완전 학습 가이드

FastMCP를 사용하여 MCP(Model Context Protocol) 서버를 만드는 방법을 기초부터 고급까지 단계별로 배울 수 있는 교육용 예제 모음입니다.

## MCP란 무엇인가?

**MCP(Model Context Protocol)**는 Anthropic이 만든 오픈 표준 프로토콜입니다.
AI 모델(Claude 등)이 외부 도구, 데이터, 서비스와 표준화된 방식으로 상호작용할 수 있게 해줍니다.

```
[Claude / AI 클라이언트]  <--MCP 프로토콜-->  [MCP 서버]  <--> [외부 서비스/데이터]
```

### MCP의 3가지 핵심 요소

| 요소 | 설명 | 예시 |
|------|------|------|
| **Tools** | AI가 호출할 수 있는 함수 | 계산기, 웹 검색, DB 조회 |
| **Resources** | AI가 읽을 수 있는 데이터 | 파일, 설정, 실시간 데이터 |
| **Prompts** | 재사용 가능한 프롬프트 템플릿 | 코드 리뷰 템플릿, 번역 프롬프트 |

## FastMCP란?

**FastMCP**는 Python으로 MCP 서버를 쉽게 만들 수 있는 프레임워크입니다.
FastAPI처럼 데코레이터 기반으로 간단하게 MCP 서버를 구축할 수 있습니다.

```python
from fastmcp import FastMCP

mcp = FastMCP("내 서버")

@mcp.tool()
def hello(name: str) -> str:
    """인사를 건네는 도구"""
    return f"안녕하세요, {name}님!"
```

## 학습 구조

```
mcp-practice/
├── README.md                    # 이 파일 (전체 가이드)
├── requirements.txt             # 의존성 패키지
│
├── 01_basic/                    # 기초 단계
│   ├── README.md                # 기초 개념 설명
│   ├── 01_hello_world.py        # 첫 번째 MCP 서버
│   ├── 02_tools.py              # 도구(Tools) 심화
│   ├── 03_resources.py          # 리소스(Resources) 기초
│   └── 04_prompts.py            # 프롬프트(Prompts) 기초
│
├── 02_intermediate/             # 중급 단계
│   ├── README.md                # 중급 개념 설명
│   ├── 01_context.py            # Context 활용 (로깅, 진행상황)
│   ├── 02_pydantic_models.py    # Pydantic으로 복잡한 타입 처리
│   ├── 03_error_handling.py     # 에러 처리 패턴
│   └── 04_async.py              # 비동기 처리
│
├── 03_advanced/                 # 고급 단계
│   ├── README.md                # 고급 개념 설명
│   ├── 01_dependencies.py       # 의존성 주입
│   ├── 02_lifespan.py           # 서버 생명주기 관리
│   ├── 03_composition.py        # 서버 합성 (여러 서버 조합)
│   └── 04_middleware.py         # 미들웨어 패턴
│
└── 04_real_world/               # 실전 예제
    ├── README.md                # 실전 예제 설명
    ├── weather_server.py        # 날씨 API 연동 서버
    ├── file_manager.py          # 파일 관리 서버
    └── database_server.py       # 데이터베이스 연동 서버
```

## 시작하기

### 1. 환경 설정

```bash
# 가상환경 생성 (권장)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 의존성 설치
pip install -r requirements.txt
```

### 2. 서버 실행 방법

각 예제 파일은 독립적으로 실행 가능합니다:

```bash
# stdio 모드로 실행 (MCP 클라이언트와 표준입출력으로 통신)
python 01_basic/01_hello_world.py

# HTTP 모드로 실행 (웹 서버처럼 동작)
python 01_basic/01_hello_world.py --transport streamable-http --port 8000
```

### 3. 테스트 방법

**MCP Inspector 사용 (추천):**
```bash
npx @modelcontextprotocol/inspector python 파일명.py
```

**FastMCP CLI 사용:**
```bash
fastmcp dev 파일명.py
```

## 학습 순서 권장

1. `01_basic/` - MCP의 기본 개념 이해
2. `02_intermediate/` - 실용적인 패턴 학습
3. `03_advanced/` - 고급 기능 및 아키텍처
4. `04_real_world/` - 실전 프로젝트 적용

## 참고 자료

- [FastMCP 공식 문서](https://gofastmcp.com)
- [MCP 공식 사이트](https://modelcontextprotocol.io)
- [FastMCP GitHub](https://github.com/jlowin/fastmcp)
