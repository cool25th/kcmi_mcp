# 📊 KCMI MCP Server

> **자본시장연구원(Korea Capital Market Institute)** 의 연구자료를 AI 에이전트에서 조회할 수 있는 MCP 서버

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://python.org)
[![FastMCP](https://img.shields.io/badge/FastMCP-2.14-green)](https://gofastmcp.com)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

---

## 💡 소개

KCMI MCP Server는 [자본시장연구원](https://www.kcmi.re.kr/) 웹사이트의 보고서, 정기간행물, 세미나 자료를 **Model Context Protocol (MCP)** 도구를 통해 조회하는 서버입니다.

AI 에이전트가 한국 자본시장의 최신 연구자료에 직접 접근할 수 있어, 금융 분석·리서치 워크플로우를 자동화할 수 있습니다.

---

## 🛠 제공 도구 (10 MCP Tools)

### 보고서

| Tool | 설명 |
|---|---|
| `report_list` | 보고서 목록 조회 (유형·주제·페이지 필터링) |
| `report_get` | 개별 보고서 상세 (제목, 저자, 초록, 키워드, 다운로드 링크) |

**보고서 유형**: 연구총서 · 연구보고서 · 조사보고서 · 이슈보고서 · 종간  
**연구 주제**: 자본시장 · 금융산업 · 자산운용/연금 · 거시금융 · 기업재무 · 기타

### 정기간행물

| Tool | 설명 |
|---|---|
| `publication_list` | 자본시장포커스 목록 |
| `policy_trend_list` | 자본시장 제도동향 목록 |
| `digital_asset_trend_list` | 디지털자산시장 제도 동향 목록 |
| `publication_get` | 개별 정기간행물 상세 (초록, 다운로드 링크) |

### 세미나

| Tool | 설명 |
|---|---|
| `seminar_list` | 세미나·정책세미나·정책심포지엄 목록 |
| `seminar_get` | 세미나 상세 프로그램 및 발표자료 |

### 검색 & 서버

| Tool | 설명 |
|---|---|
| `search` | KCMI 통합 키워드 검색 (보고서+간행물+세미나) |
| `server_info` | 서버 상태 및 버전 정보 |

---

## ⚡ 설치

```bash
# 프로젝트 디렉토리로 이동
cd /path/to/kcmi_mcp

# 가상환경 생성 및 패키지 설치
uv venv && source .venv/bin/activate
uv pip install -e .
```

### 의존성

- **[FastMCP](https://gofastmcp.com)** — MCP 서버 프레임워크
- **[httpx](https://www.python-httpx.org/)** — 비동기 HTTP 클라이언트
- **[BeautifulSoup4](https://beautiful-soup-4.readthedocs.io/) + lxml** — HTML 파싱

---

## 🚀 실행

```bash
# stdio 모드 (기본, MCP 클라이언트 연동)
kcmi-mcp

# HTTP 모드 (웹 API로 접근)
kcmi-mcp --transport http --port 8000

# SSE 모드
kcmi-mcp --transport sse --port 8000

# 디버그 로그 활성화
kcmi-mcp --debug
```

---

## 🔌 IDE 연동

### Antigravity IDE

`~/.gemini/antigravity/mcp_config.json`에 추가:

```json
{
  "mcpServers": {
    "kcmi-mcp": {
      "command": "/path/to/kcmi_mcp/.venv/bin/kcmi-mcp",
      "disabled": false
    }
  }
}
```

### Claude Desktop

`claude_desktop_config.json`에 추가:

```json
{
  "mcpServers": {
    "kcmi-mcp": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/kcmi_mcp", "kcmi-mcp"]
    }
  }
}
```

---

## 📌 사용 예시

```python
# 최신 보고서 목록
report_list()

# 이슈보고서만 필터링
report_list(report_type="이슈보고서")

# 금융산업 주제 보고서
report_list(subject="금융산업")

# 특정 보고서 상세 조회
report_get(report_no="2249")

# 자본시장포커스 간행물
publication_list()

# 제도동향 간행물
policy_trend_list()

# 디지털자산시장 동향
digital_asset_trend_list()

# 세미나 목록
seminar_list()

# 세미나 상세 (발표자료 포함)
seminar_get(syear="2026", eno="311")

# 키워드 통합 검색
search(keyword="AI")
search(keyword="ETF")
```

---

## 📁 프로젝트 구조

```
kcmi_mcp/
├── pyproject.toml              # 프로젝트 설정 및 의존성
├── mcp_config.json             # MCP 클라이언트 설정 예시
├── README.md
├── .tool-versions              # asdf 런타임 버전
└── src/kcmi_mcp/
    ├── __init__.py              # 패키지 버전 (0.1.0)
    ├── scraper.py               # KCMIClient — 비동기 웹 스크래퍼
    └── server.py                # FastMCP 서버 (10개 도구 등록)
```

---

## 📝 라이선스

MIT License
