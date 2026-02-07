"""KCMI MCP Server.

This module provides the MCP server that exposes KCMI (자본시장연구원)
research data to AI agents via the Model Context Protocol.
"""

import logging
import sys
from typing import Any

from fastmcp import FastMCP

from .scraper import KCMIClient, REPORT_TYPES, REPORT_SUBJECTS

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastMCP server
mcp = FastMCP(
    name="kcmi-mcp",
    instructions=(
        "KCMI MCP Server — 자본시장연구원(Korea Capital Market Institute)의 "
        "보고서, 정기간행물, 세미나 자료에 접근하는 MCP 서버입니다. "
        "한국 자본시장의 정책 연구자료, 금융산업 보고서, 자본시장포커스, "
        "제도동향, 디지털자산 동향, 세미나 프로그램 등을 조회할 수 있습니다."
    ),
)

# Global client instance
_client: KCMIClient | None = None


def get_client() -> KCMIClient:
    """Get or create the KCMI scraper client."""
    global _client
    if _client is None:
        _client = KCMIClient()
    return _client


# =============================================================================
# Report Tools (보고서)
# =============================================================================


@mcp.tool()
async def report_list(
    report_type: str = "all",
    subject: str = "전체",
    page: int = 1,
) -> dict[str, Any]:
    """KCMI 보고서 목록을 조회합니다.

    Args:
        report_type: 보고서 유형. 'all'(전체), '연구총서', '연구보고서',
                     '조사보고서', '이슈보고서', '종간' 중 하나.
        subject: 연구주제 필터. '전체', '자본시장', '금융산업',
                 '자산운용/연금', '거시금융', '기업재무', '기타' 중 하나.
        page: 페이지 번호 (1부터 시작).

    Returns:
        보고서 목록 (제목, 저자, 날짜, URL, 키워드), 총 건수, 페이지 정보.
    """
    client = get_client()
    return await client.list_reports(
        report_type=report_type, subject=subject, page=page
    )


@mcp.tool()
async def report_get(report_no: str) -> dict[str, Any]:
    """개별 보고서의 상세 정보를 조회합니다.

    Args:
        report_no: 보고서 번호 (예: "2249").

    Returns:
        보고서 상세정보 — 제목, 저자, 초록, 연구주제, 페이지 수,
        키워드, 다운로드 URL, 관련 보고서 등.
    """
    client = get_client()
    return await client.get_report(report_no)


# =============================================================================
# Publication Tools (정기간행물)
# =============================================================================


@mcp.tool()
async def publication_list(page: int = 1) -> dict[str, Any]:
    """자본시장포커스 목록을 조회합니다.

    자본시장과 금융투자업에 관련된 주요 이슈를 분석하고
    최신 동향을 제공하는 정기간행물입니다.

    Args:
        page: 페이지 번호 (1부터 시작).

    Returns:
        자본시장포커스 간행물 목록.
    """
    client = get_client()
    return await client.list_publications(page=page)


@mcp.tool()
async def policy_trend_list(page: int = 1) -> dict[str, Any]:
    """자본시장 제도동향 목록을 조회합니다.

    국내외 자본시장 제도 및 규제 변화에 대한 분석과
    동향을 정리한 간행물입니다.

    Args:
        page: 페이지 번호 (1부터 시작).

    Returns:
        자본시장 제도동향 간행물 목록.
    """
    client = get_client()
    return await client.list_policy_trends(page=page)


@mcp.tool()
async def digital_asset_trend_list(page: int = 1) -> dict[str, Any]:
    """디지털자산시장 제도 동향 목록을 조회합니다.

    디지털자산(가상자산) 시장의 제도적 변화와
    글로벌 규제 동향을 분석합니다.

    Args:
        page: 페이지 번호 (1부터 시작).

    Returns:
        디지털자산시장 제도 동향 간행물 목록.
    """
    client = get_client()
    return await client.list_digital_asset_trends(page=page)


@mcp.tool()
async def publication_get(
    syear: str, zcd: str, zno: str, cno: str
) -> dict[str, Any]:
    """개별 정기간행물의 상세 내용을 조회합니다.

    Args:
        syear: 발간 연도 (예: "2026").
        zcd: 분류 코드 (예: "002001016").
        zno: 호수 번호 (예: "1897").
        cno: 콘텐츠 번호 (예: "6714").

    Returns:
        정기간행물 상세정보 — 제목, 초록, 다운로드 URL 등.
    """
    client = get_client()
    return await client.get_publication(syear=syear, zcd=zcd, zno=zno, cno=cno)


# =============================================================================
# Seminar Tools (세미나)
# =============================================================================


@mcp.tool()
async def seminar_list(page: int = 1) -> dict[str, Any]:
    """KCMI 세미나 목록을 조회합니다.

    세미나, 정책세미나, 정책심포지엄 등 각종 학술 행사의
    목록과 기본 정보를 돌려줍니다.

    Args:
        page: 페이지 번호 (1부터 시작).

    Returns:
        세미나 목록 — 제목, 유형, 연사, 날짜, URL.
    """
    client = get_client()
    return await client.list_seminars(page=page)


@mcp.tool()
async def seminar_get(syear: str, eno: str) -> dict[str, Any]:
    """개별 세미나의 상세 프로그램과 자료를 조회합니다.

    Args:
        syear: 세미나 연도 (예: "2026").
        eno: 세미나 이벤트 번호 (예: "311").

    Returns:
        세미나 상세정보 — 프로그램, 발표자료 다운로드 링크 등.
    """
    client = get_client()
    return await client.get_seminar(syear=syear, eno=eno)


# =============================================================================
# Search Tool (통합 검색)
# =============================================================================


@mcp.tool()
async def search(keyword: str) -> dict[str, Any]:
    """KCMI 사이트 전체를 키워드로 검색합니다.

    보고서, 정기간행물, 세미나를 대상으로 통합 검색하여
    결과를 카테고리별로 분류하여 돌려줍니다.

    Args:
        keyword: 검색 키워드 (예: "AI", "ETF", "해외증권투자").

    Returns:
        검색 결과 — reports, publications, seminars 카테고리별 목록.
    """
    client = get_client()
    return await client.search(keyword)


# =============================================================================
# Server Info
# =============================================================================


@mcp.tool()
async def server_info() -> dict[str, Any]:
    """KCMI MCP 서버 상태 정보를 조회합니다.

    Returns:
        서버 이름, 버전, 제공 도구 수, 상태.
    """
    from . import __version__
    import inspect

    tools_count = 10  # fallback
    try:
        result = mcp.get_tools()
        if inspect.isawaitable(result):
            result = await result
        tools_count = len(result)
    except Exception:
        pass

    return {
        "name": "kcmi-mcp",
        "version": __version__,
        "description": "KCMI (자본시장연구원) MCP Server",
        "website": "https://www.kcmi.re.kr/",
        "tools_count": tools_count,
        "status": "running",
        "available_report_types": list(REPORT_TYPES.keys()),
        "available_subjects": list(REPORT_SUBJECTS.keys()),
    }


def main():
    """Run the KCMI MCP server."""
    transport = "stdio"
    port = 8000
    debug = False

    for i, arg in enumerate(sys.argv[1:]):
        if arg == "--transport" and i + 1 < len(sys.argv):
            transport = sys.argv[i + 2]
        elif arg == "--port" and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 2])
        elif arg == "--debug":
            debug = True
        elif arg in ("--help", "-h"):
            print("KCMI MCP Server — 자본시장연구원 MCP 서버")
            print()
            print("Usage: kcmi-mcp [OPTIONS]")
            print()
            print("Options:")
            print("  --transport TYPE  Transport type: stdio, http, sse (default: stdio)")
            print("  --port PORT       Port for HTTP/SSE transport (default: 8000)")
            print("  --debug           Enable debug logging")
            print("  --help, -h        Show this help message")
            sys.exit(0)

    if debug:
        logging.getLogger().setLevel(logging.DEBUG)

    logger.info(f"Starting KCMI MCP Server (transport={transport})")

    if transport == "stdio":
        mcp.run()
    elif transport == "http":
        mcp.run(transport="http", port=port)
    elif transport == "sse":
        mcp.run(transport="sse", port=port)
    else:
        logger.error(f"Unknown transport: {transport}")
        sys.exit(1)


if __name__ == "__main__":
    main()
