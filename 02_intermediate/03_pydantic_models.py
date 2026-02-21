"""
=============================================================
예제 7: Pydantic 모델 - 복잡한 입력/출력 처리
=============================================================

이 예제에서 배우는 것:
  - Pydantic BaseModel로 복잡한 입력 구조 정의
  - Field()로 상세한 유효성 검사 규칙 설정
  - 중첩 모델 (Nested Models) 사용
  - 커스텀 유효성 검사 (@field_validator)
  - AI가 복잡한 객체를 정확하게 구성하도록 돕기

왜 Pydantic을 사용하는가?
  - 자동 유효성 검사: 입력값이 잘못되면 명확한 에러 메시지 제공
  - 자동 문서화: AI가 어떤 값을 넣어야 하는지 정확히 알 수 있음
  - 타입 안정성: 런타임 타입 에러 방지
"""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator
from fastmcp import FastMCP

mcp = FastMCP(name="Pydantic Models Demo")


# -------------------------------------------------------
# 1. 기본 Pydantic 모델
# -------------------------------------------------------

class Address(BaseModel):
    """주소 모델"""
    street: str = Field(description="도로명 주소 (예: 강남대로 123)")
    city: str = Field(description="도시 (예: 서울)")
    postal_code: str = Field(
        pattern=r"^\d{5}$",
        description="우편번호 (5자리 숫자, 예: 06000)"
    )
    country: str = Field(default="KR", description="국가 코드 (기본값: KR)")


class ContactInfo(BaseModel):
    """연락처 정보 모델"""
    email: str = Field(
        pattern=r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$",
        description="이메일 주소"
    )
    phone: Optional[str] = Field(
        default=None,
        pattern=r"^010-\d{4}-\d{4}$",
        description="휴대폰 번호 (형식: 010-0000-0000)"
    )


class UserProfile(BaseModel):
    """사용자 프로필 모델 (중첩 모델 예시)"""
    name: str = Field(min_length=2, max_length=50, description="이름 (2~50자)")
    age: int = Field(ge=0, le=150, description="나이 (0~150)")
    gender: Literal["male", "female", "other"] = Field(description="성별")
    address: Address = Field(description="주소 정보")
    contact: ContactInfo = Field(description="연락처 정보")
    interests: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="관심사 목록 (최대 10개)"
    )

    # 커스텀 유효성 검사
    @field_validator("name")
    @classmethod
    def name_must_not_be_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("이름은 공백만으로 이루어질 수 없습니다.")
        return v.strip()


@mcp.tool()
def create_user_profile(profile: UserProfile) -> dict:
    """
    새로운 사용자 프로필을 생성합니다.

    Args:
        profile: 생성할 사용자 프로필 정보
                 (name, age, gender, address, contact, interests)

    Returns:
        생성된 사용자 프로필 (ID 포함)
    """
    import random
    user_id = f"USR{random.randint(10000, 99999)}"

    return {
        "id": user_id,
        "status": "created",
        **profile.model_dump(),
    }


# -------------------------------------------------------
# 2. 유효성 검사가 풍부한 주문 모델
# -------------------------------------------------------

class OrderItem(BaseModel):
    """주문 항목"""
    product_id: str = Field(pattern=r"^P\d{3}$", description="상품 ID (예: P001)")
    quantity: int = Field(ge=1, le=100, description="수량 (1~100)")
    unit_price: float = Field(gt=0, description="단가 (원, 0보다 커야 함)")

    @property
    def subtotal(self) -> float:
        return self.quantity * self.unit_price


class ShippingMethod(BaseModel):
    """배송 방법"""
    method: Literal["standard", "express", "overnight"] = Field(
        description="배송 방법: standard(일반), express(빠른), overnight(익일)"
    )
    address: Address = Field(description="배송 주소")


class Order(BaseModel):
    """주문 모델 (model_validator 예시)"""
    customer_id: str = Field(description="고객 ID")
    items: list[OrderItem] = Field(min_length=1, description="주문 항목 (최소 1개)")
    shipping: ShippingMethod = Field(description="배송 정보")
    coupon_code: Optional[str] = Field(default=None, description="쿠폰 코드 (선택)")
    notes: Optional[str] = Field(
        default=None,
        max_length=500,
        description="주문 메모 (최대 500자)"
    )

    # 모델 레벨 유효성 검사 (여러 필드를 동시에 검증)
    @model_validator(mode="after")
    def validate_order_total(self) -> "Order":
        total = sum(item.subtotal for item in self.items)
        if total > 10_000_000:  # 천만원 초과 주문 제한
            raise ValueError(
                f"주문 총액이 너무 큽니다: {total:,.0f}원 (최대 10,000,000원)"
            )
        return self


@mcp.tool()
def place_order(order: Order) -> dict:
    """
    새로운 주문을 접수합니다.

    Args:
        order: 주문 정보 (customer_id, items, shipping, coupon_code, notes)

    Returns:
        주문 접수 결과 (주문번호, 총액, 예상 배송일)
    """
    import random
    from datetime import timedelta, datetime

    order_id = f"ORD-{datetime.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"

    # 총액 계산
    subtotal = sum(item.subtotal for item in order.items)

    # 쿠폰 할인
    discount = 0
    if order.coupon_code:
        discount_rates = {"SAVE10": 0.10, "SAVE20": 0.20, "WELCOME": 0.15}
        rate = discount_rates.get(order.coupon_code, 0)
        discount = subtotal * rate

    # 배송비
    shipping_costs = {"standard": 3000, "express": 6000, "overnight": 15000}
    shipping_cost = shipping_costs[order.shipping.method]

    total = subtotal - discount + shipping_cost

    # 예상 배송일
    delivery_days = {"standard": 3, "express": 1, "overnight": 0}
    delivery_date = (
        datetime.now() + timedelta(days=delivery_days[order.shipping.method] + 1)
    ).strftime("%Y-%m-%d")

    return {
        "order_id": order_id,
        "status": "accepted",
        "customer_id": order.customer_id,
        "items_count": len(order.items),
        "subtotal": subtotal,
        "discount": discount,
        "shipping_cost": shipping_cost,
        "total": total,
        "shipping_method": order.shipping.method,
        "estimated_delivery": delivery_date,
    }


# -------------------------------------------------------
# 3. 설문 응답 모델 (다양한 Field 옵션 예시)
# -------------------------------------------------------

class SurveyResponse(BaseModel):
    """설문 응답 모델"""
    respondent_id: str = Field(description="응답자 ID")
    survey_date: date = Field(description="설문 날짜 (YYYY-MM-DD 형식)")

    # 1~5 점 척도
    satisfaction: int = Field(
        ge=1, le=5,
        description="전반적 만족도 (1: 매우 불만족 ~ 5: 매우 만족)"
    )
    ease_of_use: int = Field(
        ge=1, le=5,
        description="사용 편의성 (1: 매우 어려움 ~ 5: 매우 쉬움)"
    )

    # 복수 선택
    features_used: list[Literal["search", "filter", "export", "dashboard", "api"]] = Field(
        description="사용한 기능 목록"
    )

    # 선택적 텍스트 피드백
    feedback: Optional[str] = Field(
        default=None,
        min_length=10,
        max_length=1000,
        description="추가 의견 (10~1000자, 선택사항)"
    )
    would_recommend: bool = Field(description="다른 사람에게 추천 의향")


@mcp.tool()
def submit_survey(response: SurveyResponse) -> dict:
    """
    설문 응답을 제출하고 분석 결과를 반환합니다.

    Args:
        response: 설문 응답 데이터

    Returns:
        제출 확인 및 기본 분석 결과
    """
    avg_score = (response.satisfaction + response.ease_of_use) / 2
    sentiment = (
        "긍정적" if avg_score >= 4
        else "중립적" if avg_score >= 3
        else "부정적"
    )

    return {
        "submitted": True,
        "respondent_id": response.respondent_id,
        "average_score": round(avg_score, 2),
        "sentiment": sentiment,
        "features_count": len(response.features_used),
        "has_feedback": response.feedback is not None,
        "would_recommend": response.would_recommend,
        "message": f"설문에 응해 주셔서 감사합니다! 전반적 점수: {avg_score:.1f}/5",
    }


if __name__ == "__main__":
    mcp.run()
