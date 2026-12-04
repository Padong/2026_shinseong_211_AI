#!/usr/bin/env python3
"""
README.md -> index.html 빌드 스크립트

README.md 규칙:
- 맨 위 프런트매터(title) 유지
- <details> 블록 여러 개 사용 가능. 요약(summary) 글자로 역할을 구분합니다:
    · summary에 '가이드'가 들어가면 -> 맨 아래 README 가이드 아코디언
    · summary에 '기말'이 들어가면   -> '기말고사 대비' 섹션 (맨 위에 표시)
    · 그 외                         -> '수업 자료' 섹션
- 수업 자료 링크는 마크다운 리스트로 작성:
    - [카드 제목](링크)              <- 카드 하나 생성 (기본 버튼)
      - <a href="링크" download>파일명</a>   <- 같은 카드 안에 보조 버튼으로 추가 (2칸 들여쓰기)
  즉, 하위(들여쓰기)로 넣은 링크는 같은 카드 안 "추가 자료" 버튼이 됩니다.
"""
import html as htmllib
import re
import sys
from pathlib import Path

try:
    import markdown
except ImportError:
    sys.exit("markdown 패키지가 필요합니다: pip install markdown")

try:
    from bs4 import BeautifulSoup
except ImportError:
    sys.exit("beautifulsoup4 패키지가 필요합니다: pip install beautifulsoup4")

ROOT = Path(__file__).parent
README = ROOT / "README.md"
OUT = ROOT / "index.html"

SITE_TITLE = "신성여고 정보과학 수업 자료실"
SITE_LEDE = "수업에서 쓰는 자료와 실습 파일을 여기서 받아가세요."
EYEBROW = "2026 · 정보과학 · 인공지능 기초"
REPO_URL = "https://github.com/Padong/2026_shinseong_AI_Class"

LABELS = ["P₁", "P₂", "P₃", "P₄", "P₅", "P₆", "P₇", "P₈"]


def strip_front_matter(text: str):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def extract_details_blocks(text: str):
    pattern = re.compile(r"<details[^>]*>\s*<summary>(.*?)</summary>(.*?)</details>", re.DOTALL)
    return [(m.group(1).strip(), m.group(2).strip()) for m in pattern.finditer(text)]


def action_button(href: str, text: str, is_download: bool, primary: bool) -> str:
    if is_download:
        cls = "btn btn-signal" if primary else "btn btn-signal btn-sm"
        extra = f'\n        <a class="card-link" href="{href}" target="_blank" rel="noopener">웹에서 바로 열기 →</a>'
        return f'<a class="{cls}" href="{href}" download>{text} ↓</a>{extra if primary else ""}'
    cls = "btn btn-primary" if primary else "btn btn-primary btn-sm"
    return f'<a class="{cls}" href="{href}" target="_blank" rel="noopener">{text} ↗</a>'


def build_material_cards(materials_md: str, tag_prefix: str = "", tag_text: str = "자료") -> str:
    html = markdown.markdown(materials_md, extensions=["fenced_code", "sane_lists"])
    soup = BeautifulSoup(html, "html.parser")
    top_ul = soup.find("ul")
    if top_ul is None:
        return ""

    cards = []
    for i, li in enumerate(top_ul.find_all("li", recursive=False)):
        # 이 li 바로 아래(중첩 목록 제외)에 있는 첫 번째 <a> = 카드의 주 링크/제목
        nested_ul = li.find("ul")
        # 중첩 목록(nested_ul) 안이 아닌, 이 항목 자체의 첫 번째 링크만 주 링크로 사용
        direct_a = None
        for a in li.find_all("a"):
            if nested_ul is not None and nested_ul in a.parents:
                continue
            direct_a = a
            break

        label = tag_prefix + (LABELS[i] if i < len(LABELS) else f"P{i+1}")
        buttons = []

        if direct_a is not None:
            title = direct_a.get_text(strip=True)
            href = direct_a.get("href", "#")
            is_dl = direct_a.has_attr("download")
            buttons.append(action_button(href, "다운로드" if is_dl else "자료 열기", is_dl, primary=True))
        else:
            # 링크 없는 항목 = 제목만 있는 카드 (하위 링크들이 전부 버튼이 됨)
            title = "".join(
                str(c) if isinstance(c, str) else c.get_text()
                for c in li.contents if getattr(c, "name", None) != "ul"
            ).strip()
            if not title or nested_ul is None:
                continue

        def sub_button(sub_a):
            return action_button(
                sub_a.get("href", "#"),
                htmllib.escape(sub_a.get_text(strip=True)),
                sub_a.has_attr("download"),
                primary=False,
            )

        if nested_ul:
            for sub_li in nested_ul.find_all("li", recursive=False):
                inner_ul = sub_li.find("ul")
                if inner_ul is not None:
                    # 링크 없는 하위 항목 + 그 아래 목록 = 버튼을 한 줄(btn-row)로 묶기
                    row = [sub_button(a) for a in inner_ul.find_all("a")]
                    if row:
                        buttons.append('<div class="btn-row">' + " ".join(row) + "</div>")
                else:
                    for sub_a in sub_li.find_all("a"):
                        buttons.append(sub_button(sub_a))

        title = htmllib.escape(title)
        buttons_html = "\n        ".join(buttons)
        cards.append(f'''      <div class="card">
        <div class="tag">{label} · {tag_text}</div>
        <h3>{title}</h3>
        {buttons_html}
      </div>''')

    return "\n\n".join(cards)


def fix_checklists(html: str) -> str:
    return re.sub(
        r"<li>\[ \] (.*?)</li>",
        r'<li class="checklist"><input type="checkbox" disabled> \1</li>',
        html,
    )


def build_guide_html(guide_md: str) -> str:
    html = markdown.markdown(guide_md, extensions=["fenced_code", "tables", "sane_lists"])
    return fix_checklists(html)


CSS = (ROOT / "template_style.css").read_text(encoding="utf-8")

HERO_SYMBOLS = """
      <span style="top:12%; left:8%; font-size:44px;">∧</span>
      <span style="top:60%; left:4%; font-size:30px;">¬</span>
      <span style="top:22%; left:88%; font-size:38px;">→</span>
      <span style="top:70%; left:90%; font-size:26px;">∨</span>
      <span style="top:82%; left:20%; font-size:24px;">⊢</span>
      <span style="top:10%; left:48%; font-size:22px;">∴</span>
"""


def main():
    raw = README.read_text(encoding="utf-8")
    meta, body = strip_front_matter(raw)
    blocks = extract_details_blocks(body)

    guide_block = next((b for b in blocks if "가이드" in b[0]), None)
    if guide_block is None:
        sys.exit("README.md에 summary에 '가이드'가 들어간 <details> 블록이 필요합니다.")
    guide_summary, guide_md = guide_block
    guide_html = build_guide_html(guide_md)

    sections_html = ""
    for summary, md in blocks:
        if "가이드" in summary:
            break  # 가이드 안의 예시 <details>는 무시 (가이드는 항상 맨 마지막 블록)
        if "기말" in summary:
            cards = build_material_cards(md, tag_prefix="", tag_text="기말고사 대비")
            label, extra = "기말고사 대비", " exam"
        else:
            cards = build_material_cards(md)
            label, extra = "수업 자료", ""
        sections_html += f"""
  <section class="section{extra}">
    <div class="section-label">{label}</div>
    <div class="cards">
{cards}
    </div>
  </section>
"""

    page_title = meta.get("title", SITE_TITLE)

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{page_title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=IBM+Plex+Sans+KR:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
{CSS}
</style>
</head>
<body>

  <header class="hero">
    <div class="hero-symbols">{HERO_SYMBOLS}</div>
    <div class="hero-inner">
      <div class="eyebrow">{EYEBROW}</div>
      <h1>{SITE_TITLE}</h1>
      <p class="lede">{SITE_LEDE}</p>
    </div>
  </header>

{sections_html}
  <div class="divider">
    <span class="glyph">⊢</span>
    <span class="label">부록 · GITHUB 사용법</span>
  </div>

  <section class="guide-shell" style="padding-top: 24px;">
    <details class="guide">
      <summary>
        <span class="marker">▸</span>
        {guide_summary}
        <span class="sub">학생용 참고 자료</span>
      </summary>
      <div class="guide-body">
{guide_html}
      </div>
    </details>
  </section>

  <footer>
    2026_shinseong_AI_Class · <a href="{REPO_URL}" target="_blank" rel="noopener">저장소 바로가기</a>
  </footer>

</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"빌드 완료: {OUT} ({len(html)} bytes)")


if __name__ == "__main__":
    main()
