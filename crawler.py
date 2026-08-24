from datetime import datetime
import json
import re
import requests
from bs4 import BeautifulSoup


def clean_text(text):
    """HTML 태그 제거 후 공백 정리"""
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_date(raw_date_str):
    """다양한 날짜 포맷을 'YYYY-MM-DD' 표준 형식으로 변환"""
    if not raw_date_str:
        return ""

    raw_date_str = clean_text(raw_date_str)

    # 1. '2026.07.21' 또는 '2026-07-21' 형태
    match = re.search(r"(\d{4})[\.\-](\d{2})[\.\-](\d{2})", raw_date_str)
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"

    # 2. 'Jul.21.2026' 또는 'Jul 21, 2026' 영문 날짜 형태 처리
    try:
        # 마침표/쉼표 제거 후 공백 정리 (예: 'Jul.21.2026' -> 'Jul 21 2026')
        cleaned_date = re.sub(r"[\.\,]", " ", raw_date_str)
        cleaned_date = " ".join(cleaned_date.split())

        # 영문 월 포함 3가지 패턴 매칭 시도
        for fmt in ("%b %d %Y", "%B %d %Y", "%d %b %Y"):
            try:
                parsed = datetime.strptime(cleaned_date, fmt)
                return parsed.strftime("%Y-%m-%d")
            except ValueError:
                continue
    except Exception:
        pass

    return raw_date_str


def crawl_woowahan_blog(max_pages=2):
    """우아한형제들 기술블로그 아티클 크롤링"""
    base_url = "https://techblog.woowahan.com"
    articles = []

    print(f"🚀 우아한형제들 기술블로그 수집 시작 (최대 {max_pages} 페이지)...")

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }

    for page in range(1, max_pages + 1):
        target_url = f"{base_url}/page/{page}/" if page > 1 else f"{base_url}/"

        try:
            response = requests.get(target_url, headers=headers, timeout=10)
            if response.status_code != 200:
                print(f"❌ {page}페이지 요청 실패 (Status Code: {response.status_code})")
                continue

            soup = BeautifulSoup(response.text, "html.parser")
            posts = soup.select("div.posts > div.post-item, div.post-item")

            for post in posts:
                try:
                    # 1. 제목 및 링크
                    title_tag = post.select_one("h2.post-title, h2")
                    link_tag = post.select_one("a")

                    if not title_tag or not link_tag:
                        continue

                    title = clean_text(title_tag.text)
                    url = link_tag.get("href", "")

                    if not title or not url or "/author/" in url:
                        continue

                    # 2. 작성일자 파싱 (YYYY-MM-DD 표준화)
                    author_date_tag = post.select_one(".post-author-date, .post-date, .date")
                    raw_author_date = author_date_tag.text if author_date_tag else ""
                    date = parse_date(raw_author_date)

                    # 3. 카테고리
                    category_tag = post.select_one("span.post-category, .category")
                    category = clean_text(category_tag.text) if category_tag else "IT/기술"

                    # 4. 본문 요약 (1~2줄 Excerpt)
                    excerpt_tag = post.select_one("p.post-excerpt, div.post-excerpt")

                    if excerpt_tag:
                        content = clean_text(excerpt_tag.text)
                    else:
                        p_tags = post.find_all("p")
                        content_candidates = [clean_text(p.text) for p in p_tags if len(clean_text(p.text)) > 20]
                        content = content_candidates[0] if content_candidates else title

                    # 중복 URL 체크 후 추가
                    if not any(a["url"] == url for a in articles):
                        articles.append({
                            "id": len(articles) + 1,
                            "title": title,
                            "content": content,
                            "category": category,
                            "url": url,
                            "date": date,
                            "source": "우아한형제들"
                        })

                except Exception as e:
                    continue

            print(f"  - {page}페이지 수집 완료 (누적 {len(articles)}개 아티클)")

        except Exception as e:
            print(f"⚠️ {page}페이지 수집 중 에러: {e}")

    return articles


def crawl_naver_d2():
    """네이버 D2 기술블로그 아티클 수집"""
    url = "https://d2.naver.com/api/v1/articles?page=0&size=10"
    articles = []

    print("🚀 [네이버 D2] 기술블로그 API 수집 시작...")

    # 브라우저 요청을 더 완벽하게 모사하는 헤더 보강
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://d2.naver.com/",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            print(f"❌ 네이버 D2 요청 실패 (Status Code: {response.status_code})")
            return articles

        # 응답 내용이 HTML로 시작하는지 체크 (봇 차단 페이지 대응)
        if response.text.strip().startswith("<"):
            print("⚠️ 네이버 D2 서버가 JSON 대신 HTML 응답을 반환했습니다. (접근 차단)")
            return articles

        data = response.json()
        content_list = data.get("content", [])

        for item in content_list:
            post_id = item.get("id")
            title = clean_text(item.get("postTitle", ""))
            post_url = f"https://d2.naver.com/helloworld/{post_id}"

            # HTML 태그가 포함되어 올 수 있으므로 BeautifulSoup으로 텍스트 세척
            raw_html_content = item.get("postHtml", "") or item.get("postCaption", "")
            content_text = BeautifulSoup(raw_html_content, "html.parser").get_text()
            content = clean_text(content_text)[:150] if content_text else title

            # Epoch timestamp -> YYYY-MM-DD
            pub_time = item.get("postPublishedAt")
            date_str = ""
            if pub_time:
                date_str = datetime.fromtimestamp(pub_time / 1000).strftime("%Y-%m-%d")

            articles.append({
                "title": title,
                "content": content,
                "category": "IT/기술",
                "url": post_url,
                "date": date_str,
                "source": "네이버 D2"
            })
    except Exception as e:
        print(f"⚠️ 네이버 D2 수집 중 에러: {e}")

    return articles


def crawl_daangn_blog():
    """당근 기술 블로그 수집 (파이썬 기본 html.parser 사용)"""
    url = "https://medium.com/feed/daangn"
    articles = []

    print("🚀 [당근 Tech] 기술블로그 RSS 수집 시작...")

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            print(f"❌ 당근 블로그 요청 실패 (Status Code: {response.status_code})")
            return articles

        # 파이썬 기본 내장 파서인 'html.parser' 사용 (별도 라이브러리 설치 불필요)
        soup = BeautifulSoup(response.content, "xml")
        items = soup.find_all("item")

        for item in items:
            title_tag = item.find("title")
            link_tag = item.find("link")

            title = clean_text(title_tag.text) if title_tag else ""

            # XML 내부 link 태그 텍스트 가져오기
            link = clean_text(link_tag.text if link_tag else "")
            if not link and link_tag:
                link = clean_text(link_tag.next_sibling) if link_tag.next_sibling else ""

            # 본문 요약 정제
            raw_html = item.find("description")
            content_text = BeautifulSoup(raw_html.text, "html.parser").get_text() if raw_html else title
            content = clean_text(content_text)[:150] if content_text else title

            # 발행일자 파싱
            pub_date_tag = item.find("pubdate")
            date_str = parse_date(pub_date_tag.text) if pub_date_tag else ""

            if title:
                articles.append({
                    "title": title,
                    "content": content,
                    "category": "IT/기술",
                    "url": link,
                    "date": date_str,
                    "source": "당근"
                })

    except Exception as e:
        print(f"⚠️ 당근 기술 블로그 수집 중 에러: {e}")

    return articles

if __name__ == "__main__":
    woowahan_data = crawl_woowahan_blog(max_pages=2)
    # naver_data = crawl_naver_d2()
    daangn_data = crawl_daangn_blog()

    # 두 수집 데이터 통합 및 ID 재정렬
    all_data = woowahan_data + daangn_data
    for idx, item in enumerate(all_data, 1):
        item["id"] = idx

    with open("raw_articles.json", "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    # print(f"\n✅ 수집 완료! 총 {len(all_data)}개(우아한형제들 {len(woowahan_data)}개 + 네이버 D2 {len(naver_data)}개)의 아티클이 [raw_articles.json]에 저장되었습니다.")
    print(f"\n✅ 수집 완료! 총 {len(all_data)}개(우아한형제들 {len(woowahan_data)}개 + 당근 {len(daangn_data)}개)의 아티클이 [raw_articles.json]에 저장되었습니다.")
