"""
================================================================================
FastMCP 중급 02: Pydantic 모델로 복잡한 타입 처리
================================================================================

목표: Pydantic 모델을 활용하여 복잡하고 검증된 데이터 구조를 다루는 법을 배웁니다.

Pydantic은 Python의 타입 힌트를 활용한 데이터 검증 라이브러리입니다.
FastMCP는 Pydantic과 깊이 통합되어 있어, 모델을 도구 인자로 사용하면
자동으로 JSON Schema가 생성되고 입력값이 검증됩니다.

Pydantic의 장점:
  1. 자동 타입 검증: 잘못된 타입이 들어오면 즉시 오류
  2. 명확한 스키마: AI가 정확히 어떤 데이터를 제공해야 하는지 파악
  3. 복잡한 구조: 중첩된 객체, 리스트, 선택적 필드 지원
  4. 커스텀 검증: 복잡한 비즈니스 규칙 적용 가능

================================================================================
"""

from typing import Optional
from enum import Enum  # 열거형 (선택지 제한에 유용)
from pydantic import BaseModel, Field, field_validator, model_validator
from fastmcp import FastMCP

mcp = FastMCP("Pydantic 예제 서버")


# ============================================================
# 1. 기본 Pydantic 모델
# ============================================================
# BaseModel을 상속하여 데이터 모델을 정의합니다.
# Field()로 각 필드에 설명과 제약조건을 추가합니다.

class UserProfile(BaseModel):
    """사용자 프로필 모델"""

    # Field()의 주요 인자:
    #   description: AI에게 이 필드가 무엇인지 설명 (매우 중요!)
    #   default: 기본값 (없으면 필수 필드)
    #   ge: greater than or equal (이상)
    #   le: less than or equal (이하)
    #   min_length/max_length: 문자열 길이 제한
    #   pattern: 정규식 패턴

    name: str = Field(
        description="사용자 이름 (2-50자)",
        min_length=2,
        max_length=50
    )
    age: int = Field(
        description="나이 (0-150세)",
        ge=0,    # 0 이상
        le=150   # 150 이하
    )
    email: str = Field(
        description="이메일 주소",
        pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    )
    bio: Optional[str] = Field(
        default=None,
        description="자기 소개 (선택사항, 최대 500자)",
        max_length=500
    )


@mcp.tool()
def create_user_profile(profile: UserProfile) -> dict:
    """
    새 사용자 프로필을 생성합니다.

    Pydantic 모델을 인자로 받으면 FastMCP가 자동으로
    JSON Schema를 생성하고 입력값을 검증합니다.

    Args:
        profile: 생성할 사용자 프로필 정보

    Returns:
        생성된 사용자 프로필 (ID 포함)
    """
    import uuid

    # model_dump()로 딕셔너리로 변환
    data = profile.model_dump()
    data["user_id"] = str(uuid.uuid4())[:8]  # 간단한 ID 생성
    data["created_at"] = "2024-01-01"  # 실제로는 현재 시간

    return data


# ============================================================
# 2. Enum으로 선택지 제한하기
# ============================================================
# Enum을 사용하면 AI가 정해진 값 중에서만 선택할 수 있습니다.

class Priority(str, Enum):
    """우선순위 열거형"""
    LOW = "low"         # 낮음
    MEDIUM = "medium"   # 중간
    HIGH = "high"       # 높음
    CRITICAL = "critical"  # 긴급

class TaskStatus(str, Enum):
    """작업 상태 열거형"""
    TODO = "todo"           # 할 일
    IN_PROGRESS = "in_progress"  # 진행 중
    DONE = "done"           # 완료
    CANCELLED = "cancelled" # 취소됨

class Task(BaseModel):
    """작업(Task) 모델"""
    title: str = Field(description="작업 제목", min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, description="작업 상세 설명")
    priority: Priority = Field(
        default=Priority.MEDIUM,
        description="우선순위 (low/medium/high/critical)"
    )
    status: TaskStatus = Field(
        default=TaskStatus.TODO,
        description="현재 상태 (todo/in_progress/done/cancelled)"
    )
    assignee: Optional[str] = Field(default=None, description="담당자 이름")
    tags: list[str] = Field(default=[], description="태그 목록")


# 작업을 저장할 임시 저장소 (실제로는 DB 사용)
task_storage: dict[str, dict] = {}

@mcp.tool()
def create_task(task: Task) -> dict:
    """
    새 작업을 생성합니다.

    Args:
        task: 생성할 작업 정보

    Returns:
        생성된 작업 정보 (ID 포함)
    """
    import uuid
    task_id = str(uuid.uuid4())[:8]
    task_data = task.model_dump()
    task_data["id"] = task_id

    task_storage[task_id] = task_data

    return {
        "성공": True,
        "작업ID": task_id,
        "작업": task_data
    }


@mcp.tool()
def update_task_status(task_id: str, new_status: TaskStatus) -> dict:
    """
    작업의 상태를 업데이트합니다.

    Args:
        task_id: 업데이트할 작업 ID
        new_status: 새 상태 (todo/in_progress/done/cancelled)

    Returns:
        업데이트된 작업 정보
    """
    if task_id not in task_storage:
        return {"성공": False, "오류": f"작업 ID '{task_id}'를 찾을 수 없습니다"}

    task_storage[task_id]["status"] = new_status.value
    return {"성공": True, "작업": task_storage[task_id]}


# ============================================================
# 3. 중첩된 Pydantic 모델
# ============================================================

class Address(BaseModel):
    """주소 모델"""
    street: str = Field(description="도로명 주소")
    city: str = Field(description="도시")
    country: str = Field(default="대한민국", description="국가")
    postal_code: Optional[str] = Field(default=None, description="우편번호")

class ContactInfo(BaseModel):
    """연락처 정보 모델"""
    phone: Optional[str] = Field(default=None, description="전화번호")
    email: str = Field(description="이메일")
    address: Optional[Address] = Field(default=None, description="주소 정보")  # 중첩 모델!

class CompanyProfile(BaseModel):
    """회사 프로필 모델 (중첩 구조 예시)"""
    name: str = Field(description="회사 이름")
    industry: str = Field(description="업종")
    employee_count: int = Field(description="직원 수", ge=1)
    contact: ContactInfo  # 중첩된 모델!
    # 리스트 타입의 중첩 모델
    departments: list[str] = Field(default=[], description="부서 목록")


@mcp.tool()
def register_company(company: CompanyProfile) -> dict:
    """
    회사를 등록합니다. 중첩된 Pydantic 모델 처리 예시입니다.

    Args:
        company: 등록할 회사 정보 (중첩된 구조 포함)

    Returns:
        등록 결과
    """
    # model_dump()는 중첩된 구조도 재귀적으로 딕셔너리로 변환합니다
    company_data = company.model_dump()

    return {
        "성공": True,
        "메시지": f"'{company.name}' 회사가 등록되었습니다",
        "데이터": company_data
    }


# ============================================================
# 4. 커스텀 검증 (Validator)
# ============================================================
# @field_validator로 복잡한 비즈니스 규칙을 검증할 수 있습니다.

class DateRange(BaseModel):
    """날짜 범위 모델 - 커스텀 검증 예시"""

    start_date: str = Field(description="시작 날짜 (YYYY-MM-DD 형식)")
    end_date: str = Field(description="종료 날짜 (YYYY-MM-DD 형식)")
    description: Optional[str] = Field(default=None, description="기간 설명")

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        """날짜 형식이 YYYY-MM-DD인지 검증합니다"""
        import re
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            raise ValueError(f"날짜 형식이 잘못되었습니다: '{v}'. YYYY-MM-DD 형식을 사용하세요.")
        return v

    @model_validator(mode="after")
    def validate_date_order(self) -> "DateRange":
        """시작 날짜가 종료 날짜보다 이전인지 검증합니다"""
        if self.start_date > self.end_date:
            raise ValueError(f"시작 날짜({self.start_date})가 종료 날짜({self.end_date})보다 이후입니다")
        return self


@mcp.tool()
def create_date_range(date_range: DateRange) -> dict:
    """
    날짜 범위를 생성하고 기간 정보를 계산합니다.

    Args:
        date_range: 날짜 범위 정보 (자동으로 형식과 순서가 검증됩니다)

    Returns:
        날짜 범위 정보 및 계산된 기간
    """
    from datetime import datetime

    start = datetime.strptime(date_range.start_date, "%Y-%m-%d")
    end = datetime.strptime(date_range.end_date, "%Y-%m-%d")
    days = (end - start).days

    return {
        "시작": date_range.start_date,
        "종료": date_range.end_date,
        "설명": date_range.description or "없음",
        "총_일수": days,
        "총_주수": days // 7,
        "남은_일수": days % 7
    }


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("Pydantic 모델 예제 서버를 시작합니다...")
    print()
    print("제공하는 도구:")
    print("  create_user_profile  - 기본 Pydantic 모델 예시")
    print("  create_task          - Enum 타입 예시")
    print("  update_task_status   - Enum 인자 예시")
    print("  register_company     - 중첩 모델 예시")
    print("  create_date_range    - 커스텀 검증 예시")
    mcp.run()
