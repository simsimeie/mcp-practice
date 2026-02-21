"""
================================================================================
FastMCP 실전 03: SQLite 데이터베이스 MCP 서버
================================================================================

SQLite를 사용하는 완전한 데이터베이스 MCP 서버입니다.
실제 환경에서 PostgreSQL, MySQL 등으로 쉽게 전환할 수 있습니다.

이 예제에서 보여주는 기술:
  - Lifespan으로 데이터베이스 연결 관리
  - aiosqlite를 활용한 비동기 데이터베이스 쿼리
  - 완전한 CRUD (생성/조회/수정/삭제) 구현
  - SQL 인젝션 방지 (파라미터화 쿼리 사용)
  - 트랜잭션 처리
  - 페이지네이션

실행 전 필요: pip install aiosqlite

================================================================================
"""

import json
import asyncio
from contextlib import asynccontextmanager
from typing import Optional, Any
from enum import Enum
from pydantic import BaseModel, Field
from fastmcp import FastMCP, Context

# aiosqlite: SQLite의 비동기 버전
# 설치: pip install aiosqlite
try:
    import aiosqlite
    AIOSQLITE_AVAILABLE = True
except ImportError:
    AIOSQLITE_AVAILABLE = False
    print("경고: aiosqlite가 설치되지 않았습니다. 일부 기능이 제한됩니다.")
    print("설치 방법: pip install aiosqlite")


# ============================================================
# 데이터 모델
# ============================================================

class ProductCategory(str, Enum):
    """상품 카테고리"""
    ELECTRONICS = "전자제품"
    CLOTHING = "의류"
    FOOD = "식품"
    BOOKS = "도서"
    OTHER = "기타"


class CreateProductRequest(BaseModel):
    """상품 생성 요청"""
    name: str = Field(description="상품 이름", min_length=1, max_length=100)
    category: ProductCategory = Field(description="상품 카테고리")
    price: float = Field(description="가격 (원)", gt=0)
    stock: int = Field(description="재고 수량", ge=0)
    description: Optional[str] = Field(default=None, description="상품 설명", max_length=500)


class UpdateProductRequest(BaseModel):
    """상품 수정 요청 (모든 필드 선택사항)"""
    name: Optional[str] = Field(default=None, description="새 상품 이름", max_length=100)
    price: Optional[float] = Field(default=None, description="새 가격", gt=0)
    stock: Optional[int] = Field(default=None, description="새 재고 수량", ge=0)
    description: Optional[str] = Field(default=None, description="새 상품 설명")


class SearchFilter(BaseModel):
    """검색 필터"""
    category: Optional[ProductCategory] = Field(default=None, description="카테고리 필터")
    min_price: Optional[float] = Field(default=None, description="최소 가격")
    max_price: Optional[float] = Field(default=None, description="최대 가격")
    in_stock_only: bool = Field(default=False, description="재고 있는 상품만")
    keyword: Optional[str] = Field(default=None, description="이름/설명 검색 키워드")


# ============================================================
# 데이터베이스 관리 클래스
# ============================================================

class Database:
    """
    SQLite 데이터베이스 관리 클래스

    실제 환경에서는 asyncpg(PostgreSQL)나 aiomysql(MySQL)로 대체합니다.
    """

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn: Optional[Any] = None

    async def connect(self) -> None:
        """데이터베이스 연결 및 테이블 초기화"""
        if not AIOSQLITE_AVAILABLE:
            raise RuntimeError("aiosqlite가 설치되지 않았습니다: pip install aiosqlite")

        self._conn = await aiosqlite.connect(self.db_path)
        # 결과를 딕셔너리 형태로 반환하도록 설정
        self._conn.row_factory = aiosqlite.Row

        await self._create_tables()
        await self._seed_data()
        print(f"[DB] 연결됨: {self.db_path}")

    async def close(self) -> None:
        """데이터베이스 연결 해제"""
        if self._conn:
            await self._conn.close()
            print("[DB] 연결 해제됨")

    async def _create_tables(self) -> None:
        """테이블 생성"""
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS order_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                action TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await self._conn.commit()

    async def _seed_data(self) -> None:
        """초기 샘플 데이터 삽입 (없을 때만)"""
        count = await self.execute_scalar("SELECT COUNT(*) FROM products")
        if count == 0:
            sample_products = [
                ("노트북", "전자제품", 1200000, 15, "고성능 노트북"),
                ("무선 마우스", "전자제품", 35000, 50, "2.4GHz 무선"),
                ("청바지", "의류", 59000, 30, "스트레치 데님"),
                ("파이썬 프로그래밍", "도서", 28000, 20, "파이썬 입문서"),
                ("유기농 사과", "식품", 8000, 100, "국내산 유기농"),
            ]
            await self._conn.executemany(
                "INSERT INTO products (name, category, price, stock, description) VALUES (?, ?, ?, ?, ?)",
                sample_products
            )
            await self._conn.commit()
            print("[DB] 샘플 데이터 삽입 완료")

    async def execute(self, query: str, params: tuple = ()) -> list[dict]:
        """SELECT 쿼리 실행 - 결과 목록 반환"""
        async with self._conn.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def execute_one(self, query: str, params: tuple = ()) -> Optional[dict]:
        """SELECT 쿼리 실행 - 단일 결과 반환"""
        async with self._conn.execute(query, params) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def execute_scalar(self, query: str, params: tuple = ()) -> Any:
        """단일 값을 반환하는 쿼리 실행"""
        async with self._conn.execute(query, params) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

    async def execute_write(self, query: str, params: tuple = ()) -> int:
        """INSERT/UPDATE/DELETE 쿼리 실행 - 영향받은 행 수 반환"""
        async with self._conn.execute(query, params) as cursor:
            await self._conn.commit()
            return cursor.rowcount

    async def execute_insert(self, query: str, params: tuple = ()) -> int:
        """INSERT 쿼리 실행 - 새로 삽입된 행의 ID 반환"""
        async with self._conn.execute(query, params) as cursor:
            await self._conn.commit()
            return cursor.lastrowid


# ============================================================
# Lifespan
# ============================================================

@asynccontextmanager
async def db_lifespan(server: FastMCP):
    """데이터베이스 서버 생명주기"""
    print("[데이터베이스 서버] 시작 중...")
    db = Database("/tmp/mcp_products.db")

    try:
        await db.connect()
        print("[데이터베이스 서버] 준비 완료!")
        yield {"db": db}
    finally:
        await db.close()
        print("[데이터베이스 서버] 종료")


# ============================================================
# FastMCP 서버
# ============================================================
mcp = FastMCP(
    name="데이터베이스 MCP 서버",
    instructions="SQLite 데이터베이스를 통해 상품 정보를 관리합니다.",
    lifespan=db_lifespan
)


# ============================================================
# 도구: CRUD 작업
# ============================================================

@mcp.tool()
async def create_product(product: CreateProductRequest, ctx: Context) -> dict:
    """
    새 상품을 데이터베이스에 저장합니다.

    Args:
        product: 생성할 상품 정보
        ctx: MCP Context
    """
    db: Database = ctx.lifespan_context["db"]
    await ctx.info(f"상품 생성: '{product.name}'")

    product_id = await db.execute_insert(
        """INSERT INTO products (name, category, price, stock, description)
           VALUES (?, ?, ?, ?, ?)""",
        (product.name, product.category.value, product.price,
         product.stock, product.description)
    )

    await ctx.info(f"상품 생성 완료. ID: {product_id}")

    return {
        "success": True,
        "product_id": product_id,
        "message": f"상품 '{product.name}'이 생성되었습니다 (ID: {product_id})"
    }


@mcp.tool()
async def get_product(product_id: int, ctx: Context) -> dict:
    """
    특정 상품을 ID로 조회합니다.

    Args:
        product_id: 조회할 상품 ID
        ctx: MCP Context
    """
    db: Database = ctx.lifespan_context["db"]

    product = await db.execute_one(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    )

    if not product:
        return {
            "success": False,
            "error": f"상품 ID {product_id}를 찾을 수 없습니다"
        }

    return {"success": True, "product": product}


@mcp.tool()
async def search_products(
    filters: SearchFilter,
    ctx: Context,
    page: int = 1,
    page_size: int = 10
) -> dict:
    """
    조건에 맞는 상품을 검색합니다.

    Args:
        filters: 검색 필터 (카테고리, 가격 범위, 재고 여부, 키워드)
        ctx: MCP Context
        page: 페이지 번호 (기본값: 1)
        page_size: 페이지당 항목 수 (기본값: 10)
    """
    db: Database = ctx.lifespan_context["db"]
    await ctx.info("상품 검색 중...")

    # 동적 쿼리 빌딩 (SQL 인젝션 방지: 값은 파라미터로 전달)
    conditions = []
    params: list = []

    if filters.category:
        conditions.append("category = ?")
        params.append(filters.category.value)

    if filters.min_price is not None:
        conditions.append("price >= ?")
        params.append(filters.min_price)

    if filters.max_price is not None:
        conditions.append("price <= ?")
        params.append(filters.max_price)

    if filters.in_stock_only:
        conditions.append("stock > 0")

    if filters.keyword:
        conditions.append("(name LIKE ? OR description LIKE ?)")
        keyword_pattern = f"%{filters.keyword}%"
        params.extend([keyword_pattern, keyword_pattern])

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    # 총 개수 조회
    count_query = f"SELECT COUNT(*) FROM products {where_clause}"
    total_count = await db.execute_scalar(count_query, tuple(params))

    # 페이지네이션 계산
    offset = (page - 1) * page_size
    total_pages = (total_count + page_size - 1) // page_size

    # 실제 데이터 조회
    data_query = f"""
        SELECT * FROM products {where_clause}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
    """
    products = await db.execute(data_query, tuple(params) + (page_size, offset))

    await ctx.info(f"검색 완료: {total_count}개 상품 발견")

    return {
        "success": True,
        "products": products,
        "pagination": {
            "현재_페이지": page,
            "페이지당_항목수": page_size,
            "총_항목수": total_count,
            "총_페이지수": total_pages
        }
    }


@mcp.tool()
async def update_product(
    product_id: int,
    updates: UpdateProductRequest,
    ctx: Context
) -> dict:
    """
    상품 정보를 수정합니다. 제공된 필드만 업데이트합니다.

    Args:
        product_id: 수정할 상품 ID
        updates: 수정할 필드와 값
        ctx: MCP Context
    """
    db: Database = ctx.lifespan_context["db"]

    # 기존 상품 확인
    existing = await db.execute_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not existing:
        return {"success": False, "error": f"상품 ID {product_id}를 찾을 수 없습니다"}

    # 업데이트할 필드만 추출 (None이 아닌 것만)
    update_data = updates.model_dump(exclude_none=True)
    if not update_data:
        return {"success": False, "error": "수정할 내용이 없습니다"}

    # 동적 UPDATE 쿼리 생성
    set_clauses = [f"{field} = ?" for field in update_data.keys()]
    params = list(update_data.values()) + [product_id]

    query = f"""
        UPDATE products
        SET {', '.join(set_clauses)}, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """

    await db.execute_write(query, tuple(params))
    await ctx.info(f"상품 ID {product_id} 수정 완료")

    # 수정된 상품 반환
    updated = await db.execute_one("SELECT * FROM products WHERE id = ?", (product_id,))

    return {
        "success": True,
        "message": f"상품 ID {product_id}가 수정되었습니다",
        "updated_product": updated
    }


@mcp.tool()
async def delete_product(product_id: int, ctx: Context) -> dict:
    """
    상품을 데이터베이스에서 삭제합니다.

    Args:
        product_id: 삭제할 상품 ID
        ctx: MCP Context
    """
    db: Database = ctx.lifespan_context["db"]

    # 기존 상품 확인
    existing = await db.execute_one("SELECT name FROM products WHERE id = ?", (product_id,))
    if not existing:
        return {"success": False, "error": f"상품 ID {product_id}를 찾을 수 없습니다"}

    await ctx.warning(f"상품 삭제: ID {product_id}, 이름: '{existing['name']}'")

    await db.execute_write("DELETE FROM products WHERE id = ?", (product_id,))

    return {
        "success": True,
        "message": f"상품 '{existing['name']}' (ID: {product_id})가 삭제되었습니다"
    }


@mcp.tool()
async def get_statistics(ctx: Context) -> dict:
    """
    데이터베이스의 상품 통계를 반환합니다.

    Args:
        ctx: MCP Context
    """
    db: Database = ctx.lifespan_context["db"]
    await ctx.info("통계 계산 중...")

    # 여러 통계를 병렬로 조회
    total, avg_price, out_of_stock, category_stats = await asyncio.gather(
        db.execute_scalar("SELECT COUNT(*) FROM products"),
        db.execute_scalar("SELECT AVG(price) FROM products"),
        db.execute_scalar("SELECT COUNT(*) FROM products WHERE stock = 0"),
        db.execute("SELECT category, COUNT(*) as count, AVG(price) as avg_price FROM products GROUP BY category")
    )

    return {
        "총_상품수": total,
        "평균_가격": f"{avg_price:,.0f}원" if avg_price else "0원",
        "품절_상품수": out_of_stock,
        "카테고리별_통계": category_stats
    }


# ============================================================
# 리소스: 데이터베이스 내용을 리소스로 제공
# ============================================================

@mcp.resource("db://products/all")
async def get_all_products_resource(ctx: Context) -> str:
    """
    모든 상품을 JSON 리소스로 제공합니다.
    AI가 전체 상품 목록을 컨텍스트로 읽을 때 사용합니다.
    """
    db: Database = ctx.lifespan_context["db"]
    products = await db.execute("SELECT * FROM products ORDER BY id")
    return json.dumps(products, ensure_ascii=False, indent=2)


@mcp.resource("db://products/{product_id}")
async def get_product_resource(product_id: str, ctx: Context) -> str:
    """특정 상품을 리소스로 제공합니다."""
    db: Database = ctx.lifespan_context["db"]
    product = await db.execute_one("SELECT * FROM products WHERE id = ?", (int(product_id),))
    if not product:
        from fastmcp.exceptions import ResourceError
        raise ResourceError(f"상품 ID {product_id}를 찾을 수 없습니다")
    return json.dumps(product, ensure_ascii=False, indent=2)


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    if not AIOSQLITE_AVAILABLE:
        print("오류: aiosqlite가 필요합니다.")
        print("설치: pip install aiosqlite")
        exit(1)

    print("데이터베이스 MCP 서버를 시작합니다...")
    print()
    print("제공하는 도구:")
    print("  create_product   - 상품 생성")
    print("  get_product      - 상품 조회")
    print("  search_products  - 상품 검색/필터링")
    print("  update_product   - 상품 수정")
    print("  delete_product   - 상품 삭제")
    print("  get_statistics   - 통계 조회")
    print()
    print("제공하는 리소스:")
    print("  db://products/all         - 전체 상품 목록")
    print("  db://products/{id}        - 특정 상품 정보")
    mcp.run()
