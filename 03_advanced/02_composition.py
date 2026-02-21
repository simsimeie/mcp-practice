"""
=============================================================
예제 10: Server Composition - 서버 합성
=============================================================

이 예제에서 배우는 것:
  - mount()로 여러 서버를 하나로 합성하기
  - import_server()로 다른 서버의 컴포넌트 가져오기
  - Namespace transform으로 네임스페이스 적용
  - 도메인별로 서버를 분리하고 통합하는 패턴

서버 합성의 장점:
  1. 관심사 분리: 각 도메인(사용자, 상품, 주문)마다 별도 서버
  2. 재사용성: 서버를 모듈처럼 다른 프로젝트에서 재사용
  3. 테스트 용이성: 각 서버를 독립적으로 테스트
  4. 팀 협업: 팀별로 담당 서버를 개발

mount vs import_server:
  - mount():         서브서버를 독립 실행 단위로 붙임 (독립 lifespan)
  - import_server(): 서브서버의 컴포넌트만 가져옴 (lifespan은 메인으로 통합)
"""

from fastmcp import FastMCP
from fastmcp.server.transforms import Namespace

# ============================================================
# 도메인별 서브서버 정의
# ============================================================

# -------------------------------------------------------
# 사용자 관리 서버
# -------------------------------------------------------
user_server = FastMCP(name="User Service")

_users = {
    1: {"id": 1, "name": "김철수", "email": "kim@example.com", "active": True},
    2: {"id": 2, "name": "이영희", "email": "lee@example.com", "active": True},
    3: {"id": 3, "name": "박민준", "email": "park@example.com", "active": False},
}


@user_server.tool()
def get_user(user_id: int) -> dict:
    """사용자 정보를 조회합니다."""
    user = _users.get(user_id)
    if not user:
        raise ValueError(f"사용자 {user_id}를 찾을 수 없습니다.")
    return user


@user_server.tool()
def list_users(active_only: bool = False) -> list[dict]:
    """사용자 목록을 조회합니다."""
    users = list(_users.values())
    if active_only:
        users = [u for u in users if u["active"]]
    return users


@user_server.tool()
def create_user(name: str, email: str) -> dict:
    """새 사용자를 생성합니다."""
    new_id = max(_users.keys()) + 1
    user = {"id": new_id, "name": name, "email": email, "active": True}
    _users[new_id] = user
    return user


@user_server.resource("data://users/all")
def user_list_resource() -> list[dict]:
    """모든 사용자 리소스"""
    return list(_users.values())


# -------------------------------------------------------
# 상품 관리 서버
# -------------------------------------------------------
product_server = FastMCP(name="Product Service")

_products = {
    "P001": {"id": "P001", "name": "노트북", "price": 1500000, "category": "전자기기", "stock": 10},
    "P002": {"id": "P002", "name": "마우스", "price": 30000, "category": "주변기기", "stock": 50},
    "P003": {"id": "P003", "name": "키보드", "price": 80000, "category": "주변기기", "stock": 30},
    "P004": {"id": "P004", "name": "모니터", "price": 350000, "category": "전자기기", "stock": 15},
}


@product_server.tool()
def get_product(product_id: str) -> dict:
    """상품 정보를 조회합니다."""
    product = _products.get(product_id.upper())
    if not product:
        raise ValueError(f"상품 '{product_id}'를 찾을 수 없습니다.")
    return product


@product_server.tool()
def search_products(category: str = "", min_price: float = 0, max_price: float = float("inf")) -> list[dict]:
    """조건에 맞는 상품을 검색합니다."""
    results = list(_products.values())
    if category:
        results = [p for p in results if p["category"] == category]
    results = [p for p in results if min_price <= p["price"] <= max_price]
    return sorted(results, key=lambda p: p["price"])


@product_server.resource("data://products/all")
def product_list_resource() -> list[dict]:
    """모든 상품 리소스"""
    return list(_products.values())


@product_server.resource("data://products/{product_id}")
def product_detail_resource(product_id: str) -> dict:
    """특정 상품 리소스"""
    product = _products.get(product_id.upper())
    if not product:
        raise ValueError(f"상품을 찾을 수 없습니다: {product_id}")
    return product


# -------------------------------------------------------
# 주문 관리 서버
# -------------------------------------------------------
order_server = FastMCP(name="Order Service")

_orders: list[dict] = []


@order_server.tool()
def create_order(user_id: int, product_id: str, quantity: int) -> dict:
    """새 주문을 생성합니다."""
    from datetime import datetime

    # 유효성 검사
    if user_id not in _users:
        raise ValueError(f"존재하지 않는 사용자입니다: {user_id}")

    product = _products.get(product_id.upper())
    if not product:
        raise ValueError(f"존재하지 않는 상품입니다: {product_id}")

    if quantity <= 0:
        raise ValueError("수량은 1 이상이어야 합니다.")

    if product["stock"] < quantity:
        raise ValueError(
            f"재고가 부족합니다. 요청: {quantity}, 재고: {product['stock']}"
        )

    # 주문 생성
    order = {
        "id": f"ORD{len(_orders) + 1:04d}",
        "user_id": user_id,
        "product_id": product_id.upper(),
        "quantity": quantity,
        "total_price": product["price"] * quantity,
        "status": "confirmed",
        "created_at": datetime.now().isoformat(),
    }
    _orders.append(order)

    # 재고 감소
    product["stock"] -= quantity

    return order


@order_server.tool()
def list_orders(user_id: int | None = None) -> list[dict]:
    """주문 목록을 조회합니다."""
    if user_id is not None:
        return [o for o in _orders if o["user_id"] == user_id]
    return _orders


@order_server.resource("data://orders/all")
def orders_resource() -> list[dict]:
    """모든 주문 리소스"""
    return _orders


# ============================================================
# 메인 서버 - 서브서버들을 합성
# ============================================================

main_server = FastMCP(name="E-Commerce API Server")


# -------------------------------------------------------
# mount()로 서브서버를 네임스페이스와 함께 합성
#
# mount() 후 서브서버의 컴포넌트는 prefix가 붙습니다:
#   - user_server의 get_user  → "users_get_user"
#   - product_server의 get_product → "products_get_product"
#   - order_server의 create_order → "orders_create_order"
# -------------------------------------------------------

# 사용자 서버: "users" 네임스페이스로 마운트
user_mount = main_server.mount(user_server, prefix="users")

# 상품 서버: "products" 네임스페이스로 마운트
product_mount = main_server.mount(product_server, prefix="products")

# 주문 서버: "orders" 네임스페이스로 마운트
order_mount = main_server.mount(order_server, prefix="orders")


# -------------------------------------------------------
# 메인 서버 자체의 도구들 (통합 기능)
# -------------------------------------------------------

@main_server.tool()
def get_dashboard() -> dict:
    """
    전체 서비스 대시보드를 반환합니다.
    사용자, 상품, 주문 통계를 한 번에 확인합니다.

    Returns:
        사용자 수, 상품 수, 주문 수, 매출 통계
    """
    total_revenue = sum(o["total_price"] for o in _orders)
    pending_orders = [o for o in _orders if o["status"] == "confirmed"]

    return {
        "summary": {
            "total_users": len(_users),
            "active_users": sum(1 for u in _users.values() if u["active"]),
            "total_products": len(_products),
            "low_stock_products": sum(1 for p in _products.values() if p["stock"] < 5),
            "total_orders": len(_orders),
            "total_revenue": total_revenue,
        },
        "top_products": sorted(
            _products.values(),
            key=lambda p: p["stock"],
        )[:3],
    }


@main_server.resource("data://dashboard/overview")
def dashboard_resource() -> dict:
    """대시보드 리소스"""
    return get_dashboard()


# ============================================================
# 실행
# ============================================================

if __name__ == "__main__":
    print("=" * 50)
    print("E-Commerce API Server (합성 서버)")
    print("=" * 50)
    print("\n마운트된 서브서버:")
    print("  - User Service    → 'users_' 접두사")
    print("  - Product Service → 'products_' 접두사")
    print("  - Order Service   → 'orders_' 접두사")
    print("\n사용 가능한 도구 (예시):")
    print("  - users_get_user")
    print("  - users_list_users")
    print("  - products_get_product")
    print("  - products_search_products")
    print("  - orders_create_order")
    print("  - get_dashboard  (메인 서버)")
    main_server.run()
