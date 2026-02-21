"""
================================================================================
FastMCP 실전 02: 파일 관리 MCP 서버
================================================================================

실제 서비스에서 사용할 수 있는 파일 관리 MCP 서버입니다.

이 예제에서 보여주는 기술:
  - 보안: 경로 탈출(path traversal) 공격 방지
  - Pydantic으로 파일 메타데이터 구조화
  - 도구와 리소스의 효과적인 조합
  - Context를 활용한 상세 로깅
  - 실용적인 에러 처리

보안 주의사항:
  MCP 서버가 파일 시스템에 접근할 때는 반드시 허용된 디렉토리
  안에서만 작업해야 합니다. 이 예제는 안전한 파일 접근 방법을 보여줍니다.

================================================================================
"""

import os
import json
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional
from pydantic import BaseModel, Field
from fastmcp import FastMCP, Context
from fastmcp.exceptions import ResourceError


# ============================================================
# 보안 설정
# ============================================================
# 파일 작업을 허용할 기본 디렉토리
# 실제 환경에서는 환경변수나 설정 파일에서 읽어옵니다
DEFAULT_WORKSPACE = Path("/tmp/mcp_workspace")


def _ensure_workspace(workspace: Path) -> None:
    """작업 공간 디렉토리가 없으면 생성합니다."""
    workspace.mkdir(parents=True, exist_ok=True)
    # 샘플 파일 생성
    sample_files = {
        "hello.txt": "안녕하세요! 이것은 샘플 파일입니다.\nFastMCP 파일 관리 서버에서 생성되었습니다.",
        "config.json": json.dumps({"version": "1.0", "debug": False, "items": [1, 2, 3]}, ensure_ascii=False, indent=2),
        "notes.md": "# 메모\n\n- FastMCP 학습\n- MCP 서버 개발\n- Python 비동기 처리",
    }
    for filename, content in sample_files.items():
        filepath = workspace / filename
        if not filepath.exists():
            filepath.write_text(content, encoding="utf-8")


def _safe_path(workspace: Path, filename: str) -> Path:
    """
    안전한 파일 경로를 반환합니다.

    경로 탈출(path traversal) 공격을 방지합니다.
    예: "../../etc/passwd" 같은 경로를 막습니다.

    Args:
        workspace: 허용된 작업 디렉토리
        filename: 요청된 파일명

    Returns:
        검증된 안전한 절대 경로

    Raises:
        ValueError: 허용된 디렉토리 밖의 경로를 요청한 경우
    """
    # resolve(): 심볼릭 링크와 상대 경로를 실제 절대 경로로 변환
    target = (workspace / filename).resolve()

    # 목표 경로가 workspace 내에 있는지 확인
    if not str(target).startswith(str(workspace.resolve())):
        raise ValueError(
            f"보안 오류: 허용된 디렉토리 밖의 경로입니다: '{filename}'\n"
            f"허용된 디렉토리: {workspace}"
        )

    return target


# ============================================================
# 데이터 모델
# ============================================================

class FileInfo(BaseModel):
    """파일 정보 모델"""
    name: str = Field(description="파일 이름")
    size: int = Field(description="파일 크기 (바이트)")
    extension: str = Field(description="파일 확장자")
    modified: str = Field(description="최종 수정 시간")
    is_text: bool = Field(description="텍스트 파일 여부")


class WriteFileRequest(BaseModel):
    """파일 쓰기 요청 모델"""
    filename: str = Field(
        description="저장할 파일명 (경로 없이 파일명만, 예: 'myfile.txt')",
        min_length=1,
        max_length=255
    )
    content: str = Field(
        description="파일에 저장할 내용",
        max_length=100000  # 최대 100KB
    )
    encoding: str = Field(
        default="utf-8",
        description="파일 인코딩 (기본값: utf-8)"
    )


# ============================================================
# Lifespan
# ============================================================

@asynccontextmanager
async def file_manager_lifespan(server: FastMCP):
    """파일 관리 서버 생명주기"""
    workspace = DEFAULT_WORKSPACE
    _ensure_workspace(workspace)

    print(f"[파일 관리 서버] 작업 공간: {workspace}")
    print(f"[파일 관리 서버] 기존 파일 수: {len(list(workspace.iterdir()))}")

    yield {"workspace": workspace}

    print("[파일 관리 서버] 종료")


# ============================================================
# FastMCP 서버
# ============================================================
mcp = FastMCP(
    name="파일 관리 서버",
    instructions=f"로컬 파일을 안전하게 관리합니다. 작업 공간: {DEFAULT_WORKSPACE}",
    lifespan=file_manager_lifespan
)


# ============================================================
# 도구: 파일 목록 조회
# ============================================================

@mcp.tool()
async def list_files(ctx: Context, extension_filter: Optional[str] = None) -> dict:
    """
    작업 공간의 파일 목록을 조회합니다.

    Args:
        ctx: MCP Context
        extension_filter: 특정 확장자만 필터링 (예: ".txt", ".json", None이면 전체)
    """
    workspace: Path = ctx.lifespan_context["workspace"]

    await ctx.info(f"파일 목록 조회 중 (필터: {extension_filter or '없음'})")

    files = []
    for path in sorted(workspace.iterdir()):
        if not path.is_file():
            continue
        if extension_filter and path.suffix.lower() != extension_filter.lower():
            continue

        stat = path.stat()
        import datetime
        modified = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")

        # 텍스트 파일 여부 판단 (확장자 기반)
        text_extensions = {".txt", ".md", ".json", ".csv", ".yaml", ".yml", ".py", ".js", ".html"}
        is_text = path.suffix.lower() in text_extensions

        files.append({
            "이름": path.name,
            "크기": f"{stat.st_size} bytes",
            "확장자": path.suffix or "(없음)",
            "수정시간": modified,
            "텍스트파일": is_text
        })

    return {
        "작업공간": str(workspace),
        "파일수": len(files),
        "파일목록": files
    }


# ============================================================
# 도구: 파일 읽기
# ============================================================

@mcp.tool()
async def read_file(filename: str, ctx: Context) -> dict:
    """
    파일의 내용을 읽어 반환합니다.

    Args:
        filename: 읽을 파일명 (예: "hello.txt")
        ctx: MCP Context
    """
    workspace: Path = ctx.lifespan_context["workspace"]

    await ctx.debug(f"파일 읽기 요청: '{filename}'")

    # 보안: 안전한 경로 검증
    try:
        file_path = _safe_path(workspace, filename)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if not file_path.exists():
        return {
            "success": False,
            "error": f"파일 '{filename}'을 찾을 수 없습니다",
            "available_files": [f.name for f in workspace.iterdir() if f.is_file()]
        }

    if not file_path.is_file():
        return {"success": False, "error": f"'{filename}'은 파일이 아닙니다"}

    # 파일 크기 확인 (너무 크면 거부)
    file_size = file_path.stat().st_size
    MAX_SIZE = 1024 * 1024  # 1MB
    if file_size > MAX_SIZE:
        return {
            "success": False,
            "error": f"파일이 너무 큽니다 ({file_size:,} bytes). 최대 1MB까지 읽을 수 있습니다."
        }

    # 파일 읽기
    try:
        content = file_path.read_text(encoding="utf-8")
        await ctx.info(f"파일 읽기 완료: '{filename}' ({file_size} bytes)")

        return {
            "success": True,
            "파일명": filename,
            "크기": f"{file_size} bytes",
            "내용": content,
            "줄수": len(content.splitlines())
        }
    except UnicodeDecodeError:
        return {
            "success": False,
            "error": f"'{filename}'은 텍스트 파일이 아니거나 UTF-8로 읽을 수 없습니다"
        }


# ============================================================
# 도구: 파일 쓰기
# ============================================================

@mcp.tool()
async def write_file(request: WriteFileRequest, ctx: Context) -> dict:
    """
    파일에 내용을 씁니다. 파일이 없으면 생성하고, 있으면 덮어씁니다.

    Args:
        request: 파일 쓰기 요청 (파일명, 내용, 인코딩)
        ctx: MCP Context
    """
    workspace: Path = ctx.lifespan_context["workspace"]

    await ctx.info(f"파일 쓰기 요청: '{request.filename}'")

    # 보안: 안전한 경로 검증
    try:
        file_path = _safe_path(workspace, request.filename)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    # 허용된 확장자 검사 (선택사항, 실제 필요에 따라 조정)
    ALLOWED_EXTENSIONS = {".txt", ".md", ".json", ".csv", ".yaml", ".py", ".log"}
    if file_path.suffix and file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return {
            "success": False,
            "error": f"허용되지 않는 파일 형식: '{file_path.suffix}'",
            "allowed": list(ALLOWED_EXTENSIONS)
        }

    # 파일 쓰기
    try:
        file_path.write_text(request.content, encoding=request.encoding)
        size = file_path.stat().st_size

        await ctx.info(f"파일 쓰기 완료: '{request.filename}' ({size} bytes)")

        return {
            "success": True,
            "파일명": request.filename,
            "크기": f"{size} bytes",
            "경로": str(file_path)
        }
    except Exception as e:
        await ctx.error(f"파일 쓰기 실패: {e}")
        return {"success": False, "error": f"파일 쓰기 실패: {str(e)}"}


# ============================================================
# 도구: 파일 검색
# ============================================================

@mcp.tool()
async def search_in_files(
    query: str,
    ctx: Context,
    case_sensitive: bool = False
) -> dict:
    """
    작업 공간의 텍스트 파일에서 특정 내용을 검색합니다.

    Args:
        query: 검색할 텍스트
        ctx: MCP Context
        case_sensitive: 대소문자 구분 여부 (기본값: False)
    """
    workspace: Path = ctx.lifespan_context["workspace"]

    await ctx.info(f"파일 검색 시작: '{query}'")

    if not query.strip():
        return {"success": False, "error": "검색어를 입력해주세요"}

    matches = []
    text_extensions = {".txt", ".md", ".json", ".csv", ".py", ".js", ".yaml"}

    search_query = query if case_sensitive else query.lower()

    for file_path in workspace.iterdir():
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in text_extensions:
            continue

        try:
            content = file_path.read_text(encoding="utf-8")
            search_content = content if case_sensitive else content.lower()

            if search_query in search_content:
                # 일치하는 줄 찾기
                matching_lines = []
                for i, line in enumerate(content.splitlines(), 1):
                    line_check = line if case_sensitive else line.lower()
                    if search_query in line_check:
                        matching_lines.append({
                            "줄번호": i,
                            "내용": line.strip()
                        })

                matches.append({
                    "파일": file_path.name,
                    "일치_줄수": len(matching_lines),
                    "일치_내용": matching_lines[:5]  # 최대 5줄만 표시
                })
        except (UnicodeDecodeError, PermissionError):
            continue

    await ctx.info(f"검색 완료: {len(matches)}개 파일에서 발견")

    return {
        "success": True,
        "검색어": query,
        "대소문자구분": case_sensitive,
        "결과": matches,
        "총_일치_파일수": len(matches)
    }


# ============================================================
# 도구: 파일 삭제
# ============================================================

@mcp.tool()
async def delete_file(filename: str, ctx: Context) -> dict:
    """
    파일을 삭제합니다.

    Args:
        filename: 삭제할 파일명
        ctx: MCP Context
    """
    workspace: Path = ctx.lifespan_context["workspace"]

    await ctx.warning(f"파일 삭제 요청: '{filename}'")

    # 보안: 안전한 경로 검증
    try:
        file_path = _safe_path(workspace, filename)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if not file_path.exists():
        return {"success": False, "error": f"파일 '{filename}'을 찾을 수 없습니다"}

    if not file_path.is_file():
        return {"success": False, "error": f"'{filename}'은 파일이 아닙니다"}

    file_path.unlink()
    await ctx.info(f"파일 삭제 완료: '{filename}'")

    return {"success": True, "message": f"'{filename}'이 삭제되었습니다"}


# ============================================================
# 리소스: 파일을 리소스로 제공
# ============================================================

@mcp.resource("file://{filename}")
async def get_file_as_resource(filename: str, ctx: Context) -> str:
    """
    특정 파일을 MCP 리소스로 제공합니다.
    도구 대신 리소스로 파일에 접근하는 패턴입니다.
    """
    workspace: Path = ctx.lifespan_context["workspace"]

    try:
        file_path = _safe_path(workspace, filename)
    except ValueError as e:
        raise ResourceError(str(e))

    if not file_path.exists():
        raise ResourceError(f"파일 '{filename}'을 찾을 수 없습니다")

    try:
        return file_path.read_text(encoding="utf-8")
    except Exception as e:
        raise ResourceError(f"파일 읽기 실패: {e}")


@mcp.resource("workspace://info")
async def get_workspace_info(ctx: Context) -> dict:
    """작업 공간 정보를 반환합니다."""
    workspace: Path = ctx.lifespan_context["workspace"]

    files = list(workspace.iterdir())
    total_size = sum(f.stat().st_size for f in files if f.is_file())

    return {
        "경로": str(workspace),
        "파일수": len([f for f in files if f.is_file()]),
        "총_크기": f"{total_size:,} bytes",
    }


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("파일 관리 MCP 서버를 시작합니다...")
    print()
    print("제공하는 도구:")
    print("  list_files      - 파일 목록 조회")
    print("  read_file       - 파일 읽기")
    print("  write_file      - 파일 쓰기")
    print("  search_in_files - 파일 내용 검색")
    print("  delete_file     - 파일 삭제")
    print()
    print("제공하는 리소스:")
    print("  file://{filename}  - 파일 내용을 리소스로 제공")
    print("  workspace://info   - 작업 공간 정보")
    mcp.run()
