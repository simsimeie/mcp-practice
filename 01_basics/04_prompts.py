"""
=============================================================
예제 4: Prompts (프롬프트) - 재사용 가능한 프롬프트 템플릿
=============================================================

이 예제에서 배우는 것:
  - Prompt란 무엇인가?
  - 파라미터가 있는 프롬프트 템플릿 만들기
  - user/assistant 역할로 대화 형식 프롬프트 만들기
  - 여러 메시지로 구성된 프롬프트 만들기

Prompt는 AI에게 제공하는 재사용 가능한 메시지 템플릿입니다.
Tool/Resource와의 차이:
  - Tool:     AI가 실행하는 함수
  - Resource: AI가 읽는 데이터
  - Prompt:   AI에게 주는 지침/맥락 (시스템 메시지, 예시 등)

Prompt는 Claude Desktop의 "/" 명령처럼 사용자가 직접 선택하거나,
AI가 자동으로 사용할 수 있습니다.
"""

from fastmcp import FastMCP
from fastmcp.prompts import UserMessage, AssistantMessage

mcp = FastMCP(name="Prompts Demo Server")


# -------------------------------------------------------
# 1. 단순 텍스트 프롬프트 (문자열 반환)
#    가장 간단한 형태의 프롬프트
# -------------------------------------------------------

@mcp.prompt()
def code_review_prompt(
    language: str,
    code: str,
    focus: str = "전반적인 코드 품질",
) -> str:
    """
    코드 리뷰 요청 프롬프트를 생성합니다.

    Args:
        language: 프로그래밍 언어 (예: Python, JavaScript, Go)
        code: 리뷰할 코드
        focus: 리뷰 집중 영역 (기본값: "전반적인 코드 품질")

    Returns:
        코드 리뷰 요청 프롬프트 문자열
    """
    return f"""
다음 {language} 코드를 리뷰해 주세요. 특히 {focus}에 집중해 주세요.

## 코드
```{language.lower()}
{code}
```

리뷰 시 다음 사항을 확인해 주세요:
1. 코드 품질과 가독성
2. 잠재적인 버그나 오류
3. 성능 개선 가능성
4. 보안 취약점 (있다면)
5. 개선 제안사항

구체적인 예시와 함께 설명해 주세요.
""".strip()


# -------------------------------------------------------
# 2. 대화 형식 프롬프트 (메시지 목록 반환)
#    user/assistant 역할의 메시지를 사용해 few-shot 예시를 제공합니다.
# -------------------------------------------------------

@mcp.prompt()
def data_analysis_prompt(
    data_description: str,
    analysis_goal: str,
    output_format: str = "마크다운 보고서",
) -> list[UserMessage | AssistantMessage]:
    """
    데이터 분석 프롬프트를 생성합니다.

    Args:
        data_description: 분석할 데이터 설명
        analysis_goal: 분석 목표
        output_format: 원하는 출력 형식 (기본값: "마크다운 보고서")

    Returns:
        대화 형식의 프롬프트 메시지 목록
    """
    return [
        # 사용자 메시지: 요청 맥락 제공
        UserMessage(
            f"""데이터 분석을 도와주세요.

**데이터 설명:** {data_description}

**분석 목표:** {analysis_goal}

**원하는 출력 형식:** {output_format}

단계별로 분석 계획을 세우고 실행해 주세요."""
        ),

        # 어시스턴트 메시지: 분석 방법론 안내 (few-shot 예시)
        AssistantMessage(
            """알겠습니다. 다음 순서로 분석을 진행하겠습니다:

1. **데이터 이해**: 데이터 구조와 특성 파악
2. **탐색적 분석**: 기본 통계와 분포 확인
3. **핵심 인사이트**: 목표에 맞는 패턴 발견
4. **결론 및 권고사항**: 실행 가능한 제안

분석을 시작하겠습니다..."""
        ),
    ]


# -------------------------------------------------------
# 3. 역할 기반 프롬프트
#    특정 페르소나(전문가 역할)로 AI를 설정하는 프롬프트
# -------------------------------------------------------

@mcp.prompt()
def expert_consultant_prompt(
    domain: str,
    question: str,
    expertise_level: str = "초급자",
) -> list[UserMessage]:
    """
    전문 컨설턴트 역할 프롬프트를 생성합니다.

    Args:
        domain: 전문 분야 (예: "Python 개발", "마케팅 전략", "재무 계획")
        question: 컨설팅 받고 싶은 질문
        expertise_level: 질문자의 전문성 수준 (기본값: "초급자")

    Returns:
        전문 컨설턴트 역할 프롬프트
    """
    level_description = {
        "초급자": "기초 개념부터 쉽게 설명해 주세요. 전문 용어는 반드시 설명을 추가해 주세요.",
        "중급자": "실용적인 예시와 함께 설명해 주세요. 일부 전문 용어는 사용해도 됩니다.",
        "고급자": "심층적인 분석과 전문적인 내용을 포함해 주세요. 전문 용어를 자유롭게 사용해도 됩니다.",
    }.get(expertise_level, "명확하고 구체적으로 설명해 주세요.")

    return [
        UserMessage(
            f"""당신은 {domain} 분야의 10년 경력 전문 컨설턴트입니다.
질문자는 {expertise_level}입니다. {level_description}

## 질문
{question}

전문적이고 실용적인 답변을 부탁드립니다.
가능하면 구체적인 사례나 예시를 포함해 주세요."""
        )
    ]


# -------------------------------------------------------
# 4. 번역 프롬프트 (실용적 예시)
# -------------------------------------------------------

@mcp.prompt()
def translation_prompt(
    text: str,
    source_language: str,
    target_language: str,
    style: str = "자연스럽고 유창하게",
) -> str:
    """
    번역 요청 프롬프트를 생성합니다.

    Args:
        text: 번역할 텍스트
        source_language: 원본 언어 (예: "영어", "일본어")
        target_language: 번역 대상 언어 (예: "한국어", "영어")
        style: 번역 스타일 (기본값: "자연스럽고 유창하게")

    Returns:
        번역 요청 프롬프트
    """
    return f"""
다음 텍스트를 {source_language}에서 {target_language}로 번역해 주세요.

번역 스타일: {style}

## 원문 ({source_language})
{text}

## 번역 지침
- 원문의 의미와 뉘앙스를 최대한 보존해 주세요
- {target_language} 화자에게 자연스럽게 들리도록 번역해 주세요
- 관용 표현은 {target_language}의 동등한 표현으로 대체해 주세요
- 번역문만 제공해 주세요 (설명 없이)
""".strip()


if __name__ == "__main__":
    mcp.run()
