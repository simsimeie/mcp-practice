"""
=============================================================
예제 12: Real World - 실전 Todo API MCP 서버
=============================================================

이 예제에서 배우는 것:
  - 지금까지 배운 모든 것을 통합한 실전 예제
  - 완전한 CRUD API를 MCP 서버로 구현
  - Lifespan으로 인메모리 DB 초기화
  - Context로 로깅과 진행 상황 보고
  - Pydantic 모델로 입력 유효성 검사
  - 풍부한 에러 처리
  - Resource + Tool + Prompt 모두 활용
  - TimingMiddleware + LoggingMiddleware 적용

실제 프로덕션에서는:
  - 인메모리 DB → PostgreSQL/MySQL/MongoDB
  - 가상 인증 → JWT/OAuth
  - 로컬 상태 → Redis
"""

import logging
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from fastmcp import FastMCP, Context
from fastmcp.server.lifespan import lifespan
from fastmcp.server.middleware.timing import TimingMiddleware
from fastmcp.server.middleware.logging import LoggingMiddleware
from fastmcp.prompts import UserMessage

# 로깅 설정
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

# ============================================================
# 데이터 모델
# ============================================================

class Priority(str, Enum):
    """우선순위"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TodoStatus(str, Enum):
    """할 일 상태"""
    PENDING = "pending"       # 대기 중
    IN_PROGRESS = "in_progress"  # 진행 중
    COMPLETED = "completed"   # 완료
    CANCELLED = "cancelled"   # 취소


class CreateTodoRequest(BaseModel):
    """할 일 생성 요청"""
    title: str = Field(
        min_length=1,
        max_length=200,
        description="할 일 제목 (1~200자)",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="상세 설명 (최대 2000자)",
    )
    priority: Priority = Field(
        default=Priority.MEDIUM,
        description="우선순위: low, medium, high, urgent",
    )
    tags: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="태그 목록 (최대 10개)",
    )
    due_date: Optional[str] = Field(
        default=None,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="마감일 (YYYY-MM-DD 형식)",
    )


class UpdateTodoRequest(BaseModel):
    """할 일 수정 요청"""
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    priority: Optional[Priority] = None
    status: Optional[TodoStatus] = None
    tags: Optional[list[str]] = Field(default=None, max_length=10)
    due_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


# ============================================================
# 인메모리 저장소 (실제 환경에서는 DB)
# ============================================================

class TodoRepository:
    """할 일 저장소 (인메모리)"""

    def __init__(self):
        self._todos: dict[str, dict] = {}
        self._operation_log: list[dict] = []

    def _log_operation(self, operation: str, todo_id: str, details: str = ""):
        self._operation_log.append({
            "timestamp": datetime.now().isoformat(),
            "operation": operation,
            "todo_id": todo_id,
            "details": details,
        })

    def create(self, data: CreateTodoRequest) -> dict:
        todo_id = str(uuid4())[:8].upper()
        now = datetime.now().isoformat()

        todo = {
            "id": todo_id,
            "title": data.title,
            "description": data.description,
            "priority": data.priority.value,
            "status": TodoStatus.PENDING.value,
            "tags": data.tags,
            "due_date": data.due_date,
            "created_at": now,
            "updated_at": now,
        }
        self._todos[todo_id] = todo
        self._log_operation("CREATE", todo_id, f"제목: {data.title}")
        return todo

    def get(self, todo_id: str) -> dict | None:
        return self._todos.get(todo_id.upper())

    def list(
        self,
        status: str | None = None,
        priority: str | None = None,
        tag: str | None = None,
    ) -> list[dict]:
        todos = list(self._todos.values())

        if status:
            todos = [t for t in todos if t["status"] == status]
        if priority:
            todos = [t for t in todos if t["priority"] == priority]
        if tag:
            todos = [t for t in todos if tag in t["tags"]]

        # 우선순위 순 정렬
        priority_order = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
        todos.sort(key=lambda t: priority_order.get(t["priority"], 99))
        return todos

    def update(self, todo_id: str, data: UpdateTodoRequest) -> dict | None:
        todo = self._todos.get(todo_id.upper())
        if not todo:
            return None

        updates = data.model_dump(exclude_none=True)
        if "priority" in updates:
            updates["priority"] = updates["priority"].value
        if "status" in updates:
            updates["status"] = updates["status"].value

        todo.update(updates)
        todo["updated_at"] = datetime.now().isoformat()

        self._log_operation("UPDATE", todo_id, f"변경 필드: {list(updates.keys())}")
        return todo

    def delete(self, todo_id: str) -> bool:
        if todo_id.upper() in self._todos:
            del self._todos[todo_id.upper()]
            self._log_operation("DELETE", todo_id)
            return True
        return False

    def get_stats(self) -> dict:
        todos = list(self._todos.values())
        by_status = {}
        by_priority = {}

        for todo in todos:
            status = todo["status"]
            priority = todo["priority"]
            by_status[status] = by_status.get(status, 0) + 1
            by_priority[priority] = by_priority.get(priority, 0) + 1

        return {
            "total": len(todos),
            "by_status": by_status,
            "by_priority": by_priority,
            "operation_count": len(self._operation_log),
        }


# ============================================================
# Lifespan - 저장소 초기화
# ============================================================

@lifespan
async def repo_lifespan(server: FastMCP):
    """할 일 저장소를 초기화하고 샘플 데이터를 추가합니다."""
    print("[서버 시작] Todo 저장소 초기화 중...")
    repo = TodoRepository()

    # 샘플 데이터
    samples = [
        CreateTodoRequest(
            title="FastMCP 기초 학습",
            description="Tool, Resource, Prompt 개념 학습",
            priority=Priority.HIGH,
            tags=["학습", "개발"],
            due_date="2024-12-31",
        ),
        CreateTodoRequest(
            title="미들웨어 예제 작성",
            priority=Priority.MEDIUM,
            tags=["개발"],
        ),
        CreateTodoRequest(
            title="장보기",
            description="우유, 계란, 빵",
            priority=Priority.LOW,
            tags=["개인"],
        ),
    ]

    for sample in samples:
        todo = repo.create(sample)
        print(f"  [샘플] {todo['id']}: {todo['title']}")

    print(f"[서버 시작] {len(samples)}개의 샘플 Todo 생성 완료")
    yield {"repo": repo}
    print("[서버 종료] Todo 저장소 정리 완료")


# ============================================================
# 서버 설정
# ============================================================

mcp = FastMCP(
    name="Todo API Server",
    lifespan=repo_lifespan,
)

# 미들웨어 적용
mcp.add_middleware(LoggingMiddleware())
mcp.add_middleware(TimingMiddleware())


# ============================================================
# Tools - CRUD 도구
# ============================================================

@mcp.tool()
async def create_todo(request: CreateTodoRequest, ctx: Context) -> dict:
    """
    새로운 할 일을 생성합니다.

    Args:
        request: 생성할 할 일 정보 (title, description, priority, tags, due_date)

    Returns:
        생성된 할 일 (ID 포함)
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]

    await ctx.info(f"할 일 생성: '{request.title}'")
    todo = repo.create(request)
    await ctx.info(f"할 일 생성 완료: ID={todo['id']}")

    return todo


@mcp.tool()
async def get_todo(todo_id: str, ctx: Context) -> dict:
    """
    특정 할 일을 조회합니다.

    Args:
        todo_id: 조회할 할 일의 ID (예: "ABC12345")

    Returns:
        할 일 상세 정보
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]

    todo = repo.get(todo_id)
    if not todo:
        raise ValueError(
            f"할 일을 찾을 수 없습니다: '{todo_id}'\n"
            f"존재하는 ID 목록은 list_todos 도구로 확인하세요."
        )

    return todo


@mcp.tool()
async def list_todos(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    tag: Optional[str] = None,
    ctx: Context = None,
) -> dict:
    """
    할 일 목록을 조회합니다. 필터 조건을 지정할 수 있습니다.

    Args:
        status: 상태 필터 (pending, in_progress, completed, cancelled)
        priority: 우선순위 필터 (low, medium, high, urgent)
        tag: 태그 필터 (해당 태그가 있는 항목만)

    Returns:
        필터된 할 일 목록과 총 개수
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]

    # 유효한 값 검사
    valid_statuses = [s.value for s in TodoStatus]
    valid_priorities = [p.value for p in Priority]

    if status and status not in valid_statuses:
        raise ValueError(
            f"유효하지 않은 상태: '{status}'\n"
            f"유효한 값: {', '.join(valid_statuses)}"
        )

    if priority and priority not in valid_priorities:
        raise ValueError(
            f"유효하지 않은 우선순위: '{priority}'\n"
            f"유효한 값: {', '.join(valid_priorities)}"
        )

    todos = repo.list(status=status, priority=priority, tag=tag)
    await ctx.info(f"할 일 목록 조회: {len(todos)}개 (필터: status={status}, priority={priority}, tag={tag})")

    return {
        "total": len(todos),
        "filters": {
            "status": status,
            "priority": priority,
            "tag": tag,
        },
        "todos": todos,
    }


@mcp.tool()
async def update_todo(todo_id: str, update: UpdateTodoRequest, ctx: Context) -> dict:
    """
    할 일을 수정합니다. 제공된 필드만 업데이트됩니다.

    Args:
        todo_id: 수정할 할 일의 ID
        update: 업데이트할 필드들 (title, description, priority, status, tags, due_date)

    Returns:
        업데이트된 할 일 정보
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]

    # 존재 확인
    if not repo.get(todo_id):
        raise ValueError(f"할 일을 찾을 수 없습니다: '{todo_id}'")

    await ctx.info(f"할 일 업데이트: {todo_id}")
    todo = repo.update(todo_id, update)

    if not todo:
        raise RuntimeError(f"할 일 업데이트 실패: '{todo_id}'")

    await ctx.info(f"업데이트 완료: {todo_id}")
    return todo


@mcp.tool()
async def delete_todo(todo_id: str, ctx: Context) -> dict:
    """
    할 일을 삭제합니다.

    Args:
        todo_id: 삭제할 할 일의 ID

    Returns:
        삭제 결과
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]

    # 삭제 전 존재 확인
    todo = repo.get(todo_id)
    if not todo:
        raise ValueError(f"할 일을 찾을 수 없습니다: '{todo_id}'")

    title = todo["title"]
    success = repo.delete(todo_id)

    if success:
        await ctx.info(f"할 일 삭제 완료: {todo_id} - '{title}'")
        return {"success": True, "deleted_id": todo_id, "deleted_title": title}
    else:
        raise RuntimeError(f"할 일 삭제 실패: '{todo_id}'")


@mcp.tool()
async def complete_todo(todo_id: str, ctx: Context) -> dict:
    """
    할 일을 완료 상태로 변경합니다.

    Args:
        todo_id: 완료 처리할 할 일의 ID

    Returns:
        업데이트된 할 일 정보
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]

    todo = repo.get(todo_id)
    if not todo:
        raise ValueError(f"할 일을 찾을 수 없습니다: '{todo_id}'")

    if todo["status"] == TodoStatus.COMPLETED.value:
        return {**todo, "message": "이미 완료된 항목입니다."}

    if todo["status"] == TodoStatus.CANCELLED.value:
        raise ValueError(
            f"취소된 할 일은 완료 처리할 수 없습니다: '{todo_id}'\n"
            f"먼저 상태를 'pending' 또는 'in_progress'로 변경하세요."
        )

    update = UpdateTodoRequest(status=TodoStatus.COMPLETED)
    updated = repo.update(todo_id, update)
    await ctx.info(f"할 일 완료 처리: '{updated['title']}'")
    return updated


@mcp.tool()
async def get_stats(ctx: Context) -> dict:
    """
    Todo 저장소의 통계를 반환합니다.

    Returns:
        총 개수, 상태별 개수, 우선순위별 개수, 작업 이력 수
    """
    repo: TodoRepository = ctx.lifespan_context["repo"]
    stats = repo.get_stats()
    await ctx.info("통계 조회 완료")
    return stats


# ============================================================
# Resources - 읽기 전용 데이터
# ============================================================

@mcp.resource("todos://all")
async def all_todos_resource() -> list[dict]:
    """모든 할 일 리소스 (읽기 전용)"""
    # 리소스에서는 Context를 통해 lifespan_context에 접근하는 방법이 제한됨
    # 실제 환경에서는 전역 변수나 의존성 주입 패턴 사용
    return []


@mcp.resource("todos://stats")
def todo_stats_resource() -> dict:
    """Todo 통계 리소스"""
    return {"message": "get_stats 도구를 사용하여 실시간 통계를 확인하세요."}


# ============================================================
# Prompts - AI 작업 지원
# ============================================================

@mcp.prompt()
def todo_planning_prompt(
    goal: str,
    deadline: str,
    constraints: str = "없음",
) -> list[UserMessage]:
    """
    목표를 달성하기 위한 할 일 계획을 세우는 프롬프트.

    Args:
        goal: 달성하고 싶은 목표
        deadline: 목표 달성 기한 (예: "2024-12-31")
        constraints: 제약 조건 (예: "하루 2시간만 작업 가능")

    Returns:
        할 일 계획 수립을 위한 프롬프트
    """
    return [
        UserMessage(
            f"""다음 목표를 달성하기 위한 구체적인 할 일 목록을 만들어주세요.

**목표:** {goal}
**기한:** {deadline}
**제약 조건:** {constraints}

요청사항:
1. 목표를 달성하기 위한 구체적인 할 일 5~10개를 제안해주세요
2. 각 할 일의 우선순위를 결정해주세요 (low/medium/high/urgent)
3. 순서와 의존관계를 고려해주세요
4. 마감일이 있는 경우 적절한 일정을 제안해주세요

이후 `create_todo` 도구를 사용하여 각 항목을 실제로 생성해주세요."""
        )
    ]


@mcp.prompt()
def daily_review_prompt() -> str:
    """
    하루 마감 시 완료된 작업과 미완료 작업을 리뷰하는 프롬프트.
    """
    return """오늘의 할 일을 리뷰해주세요.

다음 단계로 진행해주세요:
1. `list_todos` 도구로 전체 목록을 확인하세요
2. `get_stats` 도구로 오늘의 완료율을 확인하세요
3. 완료된 항목: 잘한 점을 칭찬해주세요
4. 미완료 항목: 내일로 이월하거나 우선순위를 조정해주세요
5. 내일을 위한 간단한 계획을 제안해주세요"""


# ============================================================
# 실행
# ============================================================

if __name__ == "__main__":
    print("=" * 55)
    print("  Todo API MCP Server")
    print("=" * 55)
    print("\n사용 가능한 도구:")
    print("  create_todo    - 새 할 일 생성")
    print("  get_todo       - 특정 할 일 조회")
    print("  list_todos     - 할 일 목록 조회 (필터 지원)")
    print("  update_todo    - 할 일 수정")
    print("  delete_todo    - 할 일 삭제")
    print("  complete_todo  - 할 일 완료 처리")
    print("  get_stats      - 통계 조회")
    print("\n사용 가능한 프롬프트:")
    print("  todo_planning_prompt - 할 일 계획 수립")
    print("  daily_review_prompt  - 하루 마감 리뷰")
    print("\n미들웨어:")
    print("  LoggingMiddleware  - 요청/응답 로깅")
    print("  TimingMiddleware   - 실행 시간 측정")
    mcp.run()
