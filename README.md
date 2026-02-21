# FastMCP 학습 가이드

[FastMCP](https://github.com/jlowin/fastmcp)를 사용하여 MCP(Model Context Protocol) 서버를 만드는 방법을 단계별로 배우는 예제 모음입니다.

## MCP란?

**Model Context Protocol(MCP)** 은 AI 모델이 외부 도구, 데이터 소스, 서비스와 표준화된 방식으로 상호작용할 수 있도록 하는 프로토콜입니다. MCP 서버를 만들면 Claude 같은 AI가 당신의 도구를 직접 사용할 수 있습니다.

FastMCP는 Python으로 MCP 서버를 쉽게 만들 수 있는 프레임워크입니다. FastAPI와 비슷한 데코레이터 기반 API를 제공합니다.

## MCP의 핵심 개념

```
┌─────────────────────────────────────────────────────┐
│                   MCP 서버                          │
│                                                     │
│  ┌─────────┐  ┌──────────┐  ┌─────────────────┐   │
│  │  Tools  │  │Resources │  │    Prompts      │   │
│  │ (도구)  │  │ (리소스)  │  │  (프롬프트)      │   │
│  └─────────┘  └──────────┘  └─────────────────┘   │
│                                                     │
│  AI가 호출할 수  AI가 읽을 수  AI에게 제공할       │
│  있는 함수들    있는 데이터   템플릿 프롬프트들     │
└─────────────────────────────────────────────────────┘
```

- **Tools (도구)**: AI가 호출할 수 있는 함수. 계산, API 호출, 파일 조작 등
- **Resources (리소스)**: AI가 읽을 수 있는 데이터. 파일, DB 레코드, API 응답 등
- **Prompts (프롬프트)**: 재사용 가능한 프롬프트 템플릿

## 학습 경로

```
01_basics/          ← 여기서 시작!
├── 01_hello_world.py       # 가장 간단한 MCP 서버
├── 02_tools.py             # 도구(Tool) 만들기
├── 03_resources.py         # 리소스(Resource) 만들기
└── 04_prompts.py           # 프롬프트(Prompt) 만들기

02_intermediate/
├── 01_context.py           # Context 사용 (로깅, 진행률)
├── 02_lifespan.py          # 서버 생애주기 관리
├── 03_pydantic_models.py   # Pydantic 모델로 복잡한 입력 처리
└── 04_error_handling.py    # 에러 처리

03_advanced/
├── 01_middleware.py        # 미들웨어로 요청/응답 가로채기
├── 02_composition.py       # 여러 서버 합성하기
├── 03_tool_transforms.py   # 도구 변환 및 필터링
└── 04_real_world.py        # 실전 예제 (Todo API 서버)
```

## 설치

```bash
pip install fastmcp
```

## 각 예제 실행 방법

```bash
# stdio 모드 (기본, Claude Desktop과 연동)
python 01_basics/01_hello_world.py

# HTTP 모드 (웹 클라이언트와 연동)
python 01_basics/01_hello_world.py --transport http --port 8000
```

## Claude Desktop 연동 설정

`claude_desktop_config.json`에 아래와 같이 추가:

```json
{
  "mcpServers": {
    "my-server": {
      "command": "python",
      "args": ["/path/to/your/server.py"]
    }
  }
}
```

## 버전 정보

- fastmcp: 3.0.1
- Python: 3.11+
