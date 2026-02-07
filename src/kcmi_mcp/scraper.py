"""KCMI Website Scraper.

This module provides async HTTP client + HTML parsing
to extract reports, publications, seminars, and search results
from https://www.kcmi.re.kr/
"""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urljoin, urlencode, parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

BASE_URL = "https://www.kcmi.re.kr"

# Report type codes used in KCMI URL parameters
REPORT_TYPES = {
    "all": "",
    "연구총서": "002002002012",
    "연구보고서": "002002002001",
    "조사보고서": "002002002002",
    "이슈보고서": "002002002013",
    "종간": "002002002003",
}

# Report subject (research topic) codes
REPORT_SUBJECTS = {
    "전체": "",
    "자본시장": "002002001001",
    "금융산업": "002002001010",
    "자산운용/연금": "002002001003",
    "거시금융": "002002001006",
    "기업재무": "002002001004",
    "기타": "002002001005",
}


class KCMIClient:
    """Async client for scraping KCMI website."""

    def __init__(self, timeout: float = 30.0):
        self._timeout = timeout
        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        }

    def _make_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=BASE_URL,
            headers=self._headers,
            timeout=self._timeout,
            follow_redirects=True,
        )

    def _soup(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    # =========================================================================
    # Reports (보고서)
    # =========================================================================

    async def list_reports(
        self,
        report_type: str = "all",
        subject: str = "전체",
        page: int = 1,
    ) -> dict[str, Any]:
        """List reports from KCMI.

        Args:
            report_type: One of 'all', '연구총서', '연구보고서', '조사보고서', '이슈보고서', '종간'
            subject: Research subject filter
            page: Page number (1-based)

        Returns:
            Dictionary with 'reports' list and 'total_count'.
        """
        params: dict[str, str] = {}
        type_code = REPORT_TYPES.get(report_type, "")
        if type_code:
            params["s_report_type"] = type_code
        subj_code = REPORT_SUBJECTS.get(subject, "")
        if subj_code:
            params["s_report_subject"] = subj_code
        if page > 1:
            params["pg"] = str(page)

        async with self._make_client() as client:
            resp = await client.get("/report/report_list", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        reports = self._parse_report_list(soup)

        # Extract total count from "총 649 건" text
        total_text = soup.find(string=re.compile(r"총\s*\d+\s*건"))
        total_count = 0
        if total_text:
            m = re.search(r"총\s*(\d+)\s*건", str(total_text))
            if m:
                total_count = int(m.group(1))

        return {
            "reports": reports,
            "total_count": total_count,
            "page": page,
            "report_type": report_type,
            "subject": subject,
        }

    def _parse_report_list(self, soup: BeautifulSoup) -> list[dict[str, Any]]:
        """Parse report list page HTML.

        KCMI structure:
          <div class="list" id="rsidx_XXXX">
            <div class="sign_guide">
              <div class="link">
                <div class="rpt_title">
                  <strong>Title</strong>
                  <em>Author <span>Date</span></em>
                </div>
                <div class="init_tag">
                  <a href="/community/search_basic?topkey=AI">#AI</a>
                </div>
                <p class="txt">Abstract...</p>
              </div>
              <a onclick="viewpage(XXXX,...)">클릭하면 게시물로 이동합니다.</a>
            </div>
            <div class="init_btns">
              <a href="/flexer/view?..." class="viewBodoList">바로보기</a>
              <a href="/common/downloadw?..." class="down">다운로드</a>
            </div>
          </div>
        """
        reports: list[dict[str, Any]] = []

        for div in soup.find_all("div", class_="list", id=re.compile(r"^rsidx_\d+")):
            report_id = div.get("id", "").replace("rsidx_", "")
            if not report_id:
                continue

            report: dict[str, Any] = {
                "report_no": report_id,
                "url": f"{BASE_URL}/report/report_view?report_no={report_id}",
            }

            # Also check viewpage onclick for the true report_no
            viewpage_link = div.find("a", onclick=re.compile(r"viewpage\(\d+"))
            if viewpage_link:
                vp_match = re.search(r"viewpage\((\d+)", viewpage_link.get("onclick", ""))
                if vp_match:
                    report["report_no"] = vp_match.group(1)
                    report["url"] = f"{BASE_URL}/report/report_view?report_no={vp_match.group(1)}"

            # Title
            title_tag = div.find("strong")
            if title_tag:
                report["title"] = title_tag.get_text(strip=True)

            # Author and date from <em>
            em_tag = div.find("em")
            if em_tag:
                date_span = em_tag.find("span")
                if date_span:
                    report["date"] = date_span.get_text(strip=True)
                # Author is the text in <em> minus the date <span>
                author_text = em_tag.get_text(strip=True)
                if "date" in report:
                    author_text = author_text.replace(report["date"], "").strip()
                if author_text:
                    report["authors"] = author_text

            # Keywords / tags
            tag_div = div.find("div", class_="init_tag")
            if tag_div:
                keywords = []
                for tag_a in tag_div.find_all("a"):
                    tag_text = tag_a.get_text(strip=True).lstrip("#")
                    if tag_text:
                        keywords.append(tag_text)
                if keywords:
                    report["keywords"] = keywords

            # Abstract
            txt_p = div.find("p", class_="txt")
            if txt_p:
                abstract = txt_p.get_text(strip=True)
                if abstract:
                    report["abstract"] = abstract[:500]

            # Download link
            dl_link = div.find("a", class_="down")
            if dl_link:
                report["download_url"] = urljoin(BASE_URL, dl_link.get("href", ""))

            # Card news / PDF view link
            view_link = div.find("a", class_="viewBodoList")
            if view_link:
                report["card_news_url"] = urljoin(BASE_URL, view_link.get("href", ""))

            pdf_link = div.find("a", class_="view")
            if pdf_link:
                report["pdf_view_url"] = urljoin(BASE_URL, pdf_link.get("href", ""))

            # Cover image
            img_tag = div.find("img")
            if img_tag and img_tag.get("src"):
                report["cover_image"] = urljoin(BASE_URL, img_tag.get("src", ""))

            reports.append(report)

        return reports

    async def get_report(self, report_no: str) -> dict[str, Any]:
        """Get detailed information about a specific report.

        Args:
            report_no: The report number (e.g., "2249")

        Returns:
            Report details including title, authors, abstract, download links.
        """
        async with self._make_client() as client:
            resp = await client.get(
                "/report/report_view",
                params={"report_no": report_no},
            )
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_report_detail(soup, report_no)

    def _parse_report_detail(
        self, soup: BeautifulSoup, report_no: str
    ) -> dict[str, Any]:
        """Parse report detail page HTML."""
        report: dict[str, Any] = {
            "report_no": report_no,
            "url": f"{BASE_URL}/report/report_view?report_no={report_no}",
        }

        # Title from page title
        title_tag = soup.find("title")
        if title_tag:
            full_title = title_tag.get_text(strip=True)
            parts = full_title.split("|")
            if parts:
                report["title"] = parts[0].strip()

        # Abstract from og:description
        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc and isinstance(og_desc, Tag):
            desc = og_desc.get("content", "")
            if desc:
                report["abstract"] = str(desc).strip()

        # Title from rpt_title div
        rpt_title = soup.find("div", class_="rpt_title")
        if rpt_title:
            strong = rpt_title.find("strong")
            if strong:
                report["title"] = strong.get_text(strip=True)
            em = rpt_title.find("em")
            if em:
                date_span = em.find("span")
                if date_span:
                    report["date"] = date_span.get_text(strip=True)
                author_text = em.get_text(strip=True)
                if "date" in report:
                    author_text = author_text.replace(report["date"], "").strip()
                if author_text:
                    report["authors_str"] = author_text

        # Research topic
        topic_link = soup.find("a", href=re.compile(r"s_report_subject="))
        if topic_link:
            report["subject"] = topic_link.get_text(strip=True)

        # Page count 
        text_content = soup.get_text()
        page_match = re.search(r"(\d+)\s*Page", text_content)
        if page_match:
            report["pages"] = int(page_match.group(1))

        # Authors (from expert links)
        authors = []
        for author_link in soup.find_all("a", onclick=re.compile(r"fnGoExpertView")):
            name = author_link.get_text(strip=True)
            if name and name != "다른 보고서":
                authors.append(name)
        if authors:
            report["authors"] = authors

        # Keywords / tags
        keywords = []
        for tag_a in soup.find_all("a", href=re.compile(r"search_basic\?topkey=")):
            tag_text = tag_a.get_text(strip=True).lstrip("#")
            if tag_text:
                keywords.append(tag_text)
        if keywords:
            report["keywords"] = list(dict.fromkeys(keywords))

        # Download links
        download_links = []
        for dl_a in soup.find_all("a", class_="down"):
            href = dl_a.get("href", "")
            if "downloadw" in href:
                download_links.append(urljoin(BASE_URL, href))
        if not download_links:
            for dl_a in soup.find_all("a", href=re.compile(r"downloadw\?fid=")):
                download_links.append(urljoin(BASE_URL, dl_a.get("href", "")))
        if download_links:
            report["download_urls"] = list(dict.fromkeys(download_links))

        # View links 
        view_links = []
        for view_a in soup.find_all("a", href=re.compile(r"flexer/view\?fid=")):
            view_links.append(urljoin(BASE_URL, view_a.get("href", "")))
        if view_links:
            report["view_urls"] = list(dict.fromkeys(view_links))

        # Related reports
        related = []
        for rel_a in soup.find_all("a", href=re.compile(r"report_view\?report_no=")):
            rel_href = rel_a.get("href", "")
            rel_no_match = re.search(r"report_no=(\d+)", rel_href)
            rel_title = rel_a.get_text(strip=True)
            if rel_no_match and rel_title and rel_no_match.group(1) != report_no:
                related.append({
                    "report_no": rel_no_match.group(1),
                    "title": rel_title,
                    "url": f"{BASE_URL}/report/report_view?report_no={rel_no_match.group(1)}",
                })
        if related:
            seen = set()
            unique = []
            for r in related:
                if r["report_no"] not in seen:
                    seen.add(r["report_no"])
                    unique.append(r)
            report["related_reports"] = unique

        return report

    # =========================================================================
    # Publications (정기간행물)
    # =========================================================================

    async def list_publications(self, page: int = 1) -> dict[str, Any]:
        """List 자본시장포커스 publications."""
        params: dict[str, str] = {}
        if page > 1:
            params["pg"] = str(page)

        async with self._make_client() as client:
            resp = await client.get("/publications/publications_list", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_publications(soup, page, "자본시장포커스")

    async def list_policy_trends(self, page: int = 1) -> dict[str, Any]:
        """List 자본시장 제도동향 publications."""
        params: dict[str, str] = {}
        if page > 1:
            params["pg"] = str(page)

        async with self._make_client() as client:
            resp = await client.get("/publications/publications3_list", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_publications(soup, page, "자본시장 제도동향")

    async def list_digital_asset_trends(self, page: int = 1) -> dict[str, Any]:
        """List 디지털자산시장 제도 동향 publications."""
        params: dict[str, str] = {}
        if page > 1:
            params["pg"] = str(page)

        async with self._make_client() as client:
            resp = await client.get("/publications/publications_da_list", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_publications(soup, page, "디지털자산시장 제도 동향")

    def _parse_publications(
        self, soup: BeautifulSoup, page: int, pub_type: str
    ) -> dict[str, Any]:
        """Parse publication list page HTML.

        KCMI structure (publications):
          <div class="other_box">
            <a href="pub_detail_view?syear=2026&zcd=...&zno=...&cno=...">
              <strong>Title</strong>
              <b>Author / Department</b>
              <span>Abstract...</span>
            </a>
            ...
          </div>

        Also has download links:
          <a href="/common/downloadw?fid=...&fgu=...&fty=..." class="down">다운로드</a>
        """
        items: list[dict[str, Any]] = []

        for link in soup.find_all("a", href=re.compile(r"pub_detail_view\?")):
            href = link.get("href", "")
            parsed = urlparse(href)
            qs = parse_qs(parsed.query)

            item: dict[str, Any] = {
                "url": urljoin(BASE_URL, f"/publications/{href}" if not href.startswith("/") else href),
            }

            if "syear" in qs:
                item["year"] = qs["syear"][0]
            if "zcd" in qs:
                item["zcd"] = qs["zcd"][0]
            if "zno" in qs:
                item["zno"] = qs["zno"][0]
            if "cno" in qs:
                item["cno"] = qs["cno"][0]

            # Title from <strong>
            strong = link.find("strong")
            if strong:
                item["title"] = strong.get_text(strip=True)

            # Author from <b>
            b_tag = link.find("b")
            if b_tag:
                item["author"] = b_tag.get_text(strip=True)

            # Abstract from <span>
            span = link.find("span")
            if span:
                abstract = span.get_text(strip=True)
                if abstract:
                    item["abstract"] = abstract[:500]

            # Dedupe by cno
            dedup_key = item.get("cno", "")
            if dedup_key and any(i.get("cno") == dedup_key for i in items):
                continue

            if "title" in item:
                items.append(item)

        return {
            "publications": items,
            "count": len(items),
            "page": page,
            "type": pub_type,
        }

    async def get_publication(
        self, syear: str, zcd: str, zno: str, cno: str
    ) -> dict[str, Any]:
        """Get detailed information about a specific publication."""
        params = {"syear": syear, "zcd": zcd, "zno": zno, "cno": cno}

        async with self._make_client() as client:
            resp = await client.get("/publications/pub_detail_view", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_publication_detail(soup, params)

    def _parse_publication_detail(
        self, soup: BeautifulSoup, params: dict[str, str]
    ) -> dict[str, Any]:
        """Parse publication detail page."""
        pub: dict[str, Any] = {
            "url": f"{BASE_URL}/publications/pub_detail_view?{urlencode(params)}",
            **params,
        }

        title_tag = soup.find("title")
        if title_tag:
            full_title = title_tag.get_text(strip=True)
            parts = full_title.split("|")
            if parts:
                pub["title"] = parts[0].strip()

        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc and isinstance(og_desc, Tag):
            desc = og_desc.get("content", "")
            if desc:
                main_desc = desc.split(" | ")[0] if " | " in desc else desc
                pub["abstract"] = main_desc.strip()

        # Download/view links
        download_links = []
        for dl_a in soup.find_all("a", href=re.compile(r"downloadw\?fid=")):
            download_links.append(urljoin(BASE_URL, dl_a.get("href", "")))
        if download_links:
            pub["download_urls"] = list(dict.fromkeys(download_links))

        view_links = []
        for view_a in soup.find_all("a", href=re.compile(r"flexer/view\?fid=")):
            view_links.append(urljoin(BASE_URL, view_a.get("href", "")))
        if view_links:
            pub["view_urls"] = list(dict.fromkeys(view_links))

        return pub

    # =========================================================================
    # Seminars (세미나)
    # =========================================================================

    async def list_seminars(self, page: int = 1) -> dict[str, Any]:
        """List seminars from KCMI."""
        params: dict[str, str] = {}
        if page > 1:
            params["pg"] = str(page)

        async with self._make_client() as client:
            resp = await client.get("/seminar/seminar_list", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_seminar_list(soup, page)

    def _parse_seminar_list(
        self, soup: BeautifulSoup, page: int
    ) -> dict[str, Any]:
        """Parse seminar list page HTML.

        KCMI structure (seminars):
          <div class="month_item-seminar">
            <div class="month_item-title">
              <strong>Title</strong>
              <em>Speaker <span>Date</span></em>
            </div>
            <p>Description...</p>
            <div class="init_btns-mid">
              <button onclick="viewpage(311,'./seminar_program','syear=2026&smonth=');">
                프로그램
              </button>
              <button onclick="viewpage(311,'./seminar_presentation','syear=2026&...');">
                발표자료
              </button>
            </div>
          </div>

        Also parsed from onclick: viewpage(eno, './seminar_program', 'syear=XXXX&smonth=')
        """
        seminars: list[dict[str, Any]] = []

        # Parse from viewpage onclick buttons
        for btn in soup.find_all("button", onclick=re.compile(r"viewpage\(\d+.*seminar_program")):
            onclick = btn.get("onclick", "")
            match = re.search(
                r"viewpage\((\d+),\s*'[^']*seminar_program',\s*'syear=(\d+)",
                onclick,
            )
            if not match:
                continue

            eno = match.group(1)
            syear = match.group(2)

            # Dedupe
            if any(s.get("eno") == eno for s in seminars):
                continue

            seminar: dict[str, Any] = {
                "eno": eno,
                "year": syear,
                "url": f"{BASE_URL}/seminar/seminar_program?syear={syear}&eno={eno}",
            }

            # Navigate up to get the parent container
            # Prefer 'link_right' div (has the title), not 'month_item-seminar'
            # (which has a calendar day number in <strong>)
            parent = btn.find_parent("div", class_="link_right")
            if not parent:
                parent = btn.find_parent("div", class_=re.compile(r"month_item"))
            if not parent:
                parent = btn.find_parent("div")

            if parent:
                # Title from <strong>
                strong = parent.find("strong")
                if strong:
                    seminar["title"] = strong.get_text(strip=True)

                # Speaker and date from <em>
                em = parent.find("em")
                if em:
                    date_span = em.find("span")
                    if date_span:
                        seminar["date"] = date_span.get_text(strip=True)
                    speaker_text = em.get_text(strip=True)
                    if "date" in seminar:
                        speaker_text = speaker_text.replace(seminar["date"], "").strip()
                    if speaker_text:
                        seminar["speaker"] = speaker_text

                # Type from <span class="type"> or similar
                type_span = parent.find("span", class_="type")
                if type_span:
                    seminar["type"] = type_span.get_text(strip=True)

                # Description from <p>
                desc_p = parent.find("p")
                if desc_p:
                    desc = desc_p.get_text(strip=True)
                    if desc:
                        seminar["description"] = desc[:500]

                # Check for presentation materials button
                pres_btn = parent.find("button", onclick=re.compile(r"seminar_presentation"))
                if pres_btn:
                    seminar["has_materials"] = True

            if "title" in seminar:
                seminars.append(seminar)

        return {
            "seminars": seminars,
            "count": len(seminars),
            "page": page,
        }

    async def get_seminar(self, syear: str, eno: str) -> dict[str, Any]:
        """Get detailed information about a specific seminar."""
        params = {"syear": syear, "eno": eno}

        async with self._make_client() as client:
            resp = await client.get("/seminar/seminar_program", params=params)
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_seminar_detail(soup, params)

    def _parse_seminar_detail(
        self, soup: BeautifulSoup, params: dict[str, str]
    ) -> dict[str, Any]:
        """Parse seminar detail page."""
        seminar: dict[str, Any] = {
            "url": f"{BASE_URL}/seminar/seminar_program?{urlencode(params)}",
            **params,
        }

        title_tag = soup.find("title")
        if title_tag:
            full_title = title_tag.get_text(strip=True)
            parts = full_title.split("|")
            if parts:
                seminar["title"] = parts[0].strip()

        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc and isinstance(og_desc, Tag):
            desc = og_desc.get("content", "")
            if desc:
                seminar["description"] = desc.strip()

        # Download links for materials
        download_links = []
        for dl_a in soup.find_all("a", href=re.compile(r"downloadw\?fid=")):
            dl_text = dl_a.get_text(strip=True) or "자료"
            download_links.append({
                "title": dl_text,
                "url": urljoin(BASE_URL, dl_a.get("href", "")),
            })
        if download_links:
            seminar["materials"] = download_links

        view_links = []
        for view_a in soup.find_all("a", href=re.compile(r"flexer/view\?fid=")):
            view_links.append(urljoin(BASE_URL, view_a.get("href", "")))
        if view_links:
            seminar["view_urls"] = list(dict.fromkeys(view_links))

        return seminar

    # =========================================================================
    # Search (통합 검색)
    # =========================================================================

    async def search(self, keyword: str) -> dict[str, Any]:
        """Search across all KCMI content."""
        async with self._make_client() as client:
            resp = await client.get(
                "/community/search_basic",
                params={"topkey": keyword},
            )
            resp.raise_for_status()

        soup = self._soup(resp.text)
        return self._parse_search_results(soup, keyword)

    def _parse_search_results(
        self, soup: BeautifulSoup, keyword: str
    ) -> dict[str, Any]:
        """Parse search results page.

        Search results use different structures for each type:
        - Reports: onclick="viewpage(XXX, './report_view', ...)" or link patterns
        - Publications: <a href="pub_detail_view?...">
        - Seminars: onclick="viewpage(XXX, './seminar_program', ...)"
        """
        results: dict[str, list[dict[str, Any]]] = {
            "reports": [],
            "publications": [],
            "seminars": [],
        }

        # Reports from viewpage(..., report_view, ...)
        for elem in soup.find_all(onclick=re.compile(r"report_view")):
            onclick = elem.get("onclick", "")
            match = re.search(r"viewpage\((\d+)", onclick)
            if not match:
                continue
            report_no = match.group(1)
            if any(r["report_no"] == report_no for r in results["reports"]):
                continue

            # Get title from parent context
            parent = elem.find_parent("div")
            title = ""
            if parent:
                strong = parent.find("strong")
                if strong:
                    title = strong.get_text(strip=True)
            if not title:
                title = elem.get_text(strip=True)

            item: dict[str, Any] = {
                "report_no": report_no,
                "title": title,
                "url": f"{BASE_URL}/report/report_view?report_no={report_no}",
            }
            if title:
                results["reports"].append(item)

        # Also try direct report_view links (in search results they may differ)
        for link in soup.find_all("a", href=re.compile(r"report_view\?.*report_no=")):
            href = link.get("href", "")
            no_match = re.search(r"report_no=(\d+)", href)
            if not no_match:
                continue
            report_no = no_match.group(1)
            if any(r["report_no"] == report_no for r in results["reports"]):
                continue
            text = link.get_text(strip=True)
            if text and len(text) > 3:
                results["reports"].append({
                    "report_no": report_no,
                    "title": text.split("\n")[0].strip(),
                    "url": urljoin(BASE_URL, href),
                })

        # Publications
        for link in soup.find_all("a", href=re.compile(r"pub_detail_view\?")):
            href = link.get("href", "")
            parsed = urlparse(href)
            qs = parse_qs(parsed.query)

            strong = link.find("strong")
            title = strong.get_text(strip=True) if strong else link.get_text(strip=True)
            if not title or len(title) < 3:
                continue

            item = {
                "title": title,
                "url": urljoin(BASE_URL, f"/publications/{href}" if not href.startswith("/") else href),
            }
            if "cno" in qs:
                item["cno"] = qs["cno"][0]

            b_tag = link.find("b")
            if b_tag:
                item["author"] = b_tag.get_text(strip=True)

            dedup_key = item.get("cno") or title
            if any((p.get("cno") or p.get("title", "")) == dedup_key for p in results["publications"]):
                continue

            results["publications"].append(item)

        # Seminars
        for elem in soup.find_all(onclick=re.compile(r"seminar_program")):
            onclick = elem.get("onclick", "")
            match = re.search(r"viewpage\((\d+).*syear=(\d+)", onclick)
            if not match:
                continue
            eno = match.group(1)
            syear = match.group(2)
            if any(s.get("eno") == eno for s in results["seminars"]):
                continue

            parent = elem.find_parent("div")
            title = ""
            if parent:
                strong = parent.find("strong")
                if strong:
                    title = strong.get_text(strip=True)

            if title:
                results["seminars"].append({
                    "eno": eno,
                    "title": title,
                    "year": syear,
                    "url": f"{BASE_URL}/seminar/seminar_program?syear={syear}&eno={eno}",
                })

        # Also look for seminar_program direct links
        for link in soup.find_all("a", href=re.compile(r"seminar_program\?")):
            href = link.get("href", "")
            parsed = urlparse(href)
            qs = parse_qs(parsed.query)
            eno = qs.get("eno", [""])[0]
            if eno and any(s.get("eno") == eno for s in results["seminars"]):
                continue
            text = link.get_text(strip=True)
            if text and eno:
                results["seminars"].append({
                    "eno": eno,
                    "title": text,
                    "url": urljoin(BASE_URL, href),
                })

        total = sum(len(v) for v in results.values())

        return {
            "keyword": keyword,
            "total_results": total,
            **results,
        }
