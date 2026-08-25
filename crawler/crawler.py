from abc import ABC, abstractmethod
from datetime import datetime
import json
import re
from typing import Dict, List
from bs4 import BeautifulSoup
import requests


# --- 1. 최상위 크롤러 추상 클래스 ---
class BaseCrawler(ABC):
    @property
    @abstractmethod
    def source_name(self) -> str:
        pass

    @abstractmethod
    def fetch_articles(self) -> List[Dict]:
        pass

    @staticmethod
    @staticmethod
    def clean_text(text: str) -> str:
        """HTML 태그 및 CDATA 포맷 제거 후 공백 정제 유틸리티"""
        if not text:
            return ""

        # 1. CDATA 패턴 제거 (<![CDATA[ 텍스트 ]]> -> 텍스트)
        text = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", text, flags=re.DOTALL)

        # 2. 잔여 HTML 태그 제거 및 공백 정제
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    @staticmethod
    def parse_date(raw_date_str: str) -> str:
        if not raw_date_str:
            return ""

        cleaned = re.sub(r"\s+", " ", raw_date_str).strip()

        # 1. YYYY.MM.DD 또는 YYYY-MM-DD
        match = re.search(r"(\d{4})[\.\-](\d{2})[\.\-](\d{2})", cleaned)
        if match:
            return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"

        # 2. RFC 822 / 영문 날짜 (예: Mon, 15 Jan 2026 00:00:00 GMT)
        try:
            cleaned_date = re.sub(r"[\.\,]", " ", cleaned)
            cleaned_date = " ".join(cleaned_date.split())
            for fmt in ("%a %d %b %Y %H:%M:%S %Z", "%a %d %b %Y %H:%M:%S", "%b %d %Y", "%d %b %Y"):
                try:
                    parsed = datetime.strptime(cleaned_date[:25].strip(), fmt)
                    return parsed.strftime("%Y-%m-%d")
                except ValueError:
                    continue
        except Exception:
            pass

        return cleaned


# --- 2. 공통 RSS 수집기 추상 클래스 (Generic RSS Crawler) ---
class RssBaseCrawler(BaseCrawler):
    @property
    @abstractmethod
    def rss_url(self) -> str:
        """각 블로그의 RSS 피드 URL"""
        pass

    def fetch_articles(self) -> List[Dict]:
        articles = []
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }

        print(f"🚀 [{self.source_name}] RSS 수집 시작 ({self.rss_url})...")

        try:
            response = requests.get(self.rss_url, headers=headers, timeout=10)
            if response.status_code != 200:
                print(f"❌ [{self.source_name}] 요청 실패 (Status: {response.status_code})")
                return articles

            # XML/HTML 파싱
            soup = BeautifulSoup(response.text, "html.parser")
            items = soup.find_all("item")

            for item in items:
                title_tag = item.find("title")
                link_tag = item.find("link")

                title = self.clean_text(title_tag.text) if title_tag else ""
                link = self.clean_text(link_tag.text) if link_tag else ""
                if not link and link_tag and link_tag.next_sibling:
                    link = self.clean_text(link_tag.next_sibling)

                # 본문 요약 정제 (content:encoded 또는 description 추출)
                content_tag = item.find("content:encoded") or item.find("description")
                raw_html = content_tag.text if content_tag else ""
                content_text = BeautifulSoup(raw_html, "html.parser").get_text() if raw_html else title
                content = self.clean_text(content_text)[:150] if content_text else title

                # 발행일자 파싱 (pubdate 태그)
                pub_date_tag = item.find("pubdate") or item.find("dc:date")
                date = self.parse_date(pub_date_tag.text) if pub_date_tag else ""

                if title and link:
                    articles.append({
                        "title": title,
                        "content": content,
                        "category": "IT/기술",
                        "url": link,
                        "date": date,
                        "source": self.source_name
                    })

        except Exception as e:
            print(f"⚠️ [{self.source_name}] RSS 수집 중 에러: {e}")

        return articles


# --- 3. 개별 블로그 구현체 (URL과 이름만 지정하면 끝!) ---

class WoowahanCrawler(RssBaseCrawler):
    @property
    def source_name(self) -> str:
        return "우아한형제들"

    @property
    def rss_url(self) -> str:
        return "https://techblog.woowahan.com/feed/"  # 우아한형제들 공식 RSS


class DaangnCrawler(RssBaseCrawler):
    @property
    def source_name(self) -> str:
        return "당근"

    @property
    def rss_url(self) -> str:
        return "https://medium.com/feed/daangn"  # 당근 공식 RSS


# --- 4. 통합 크롤링 매니저 ---
class BlogCrawlManager:
    def __init__(self, crawlers: List[BaseCrawler]):
        self.crawlers = crawlers

    def run_all(self) -> List[Dict]:
        all_articles = []
        for crawler in self.crawlers:
            try:
                result = crawler.fetch_articles()
                print(f"  └─ {crawler.source_name}: {len(result)}개 수집 성공")
                all_articles.extend(result)
            except Exception as e:
                print(f"❌ {crawler.source_name} 수집 실패: {e}")

        for idx, item in enumerate(all_articles, 1):
            item["id"] = idx

        return all_articles


if __name__ == "__main__":
    # RSS 피드를 제공하는 신규 블로그 추가 시 클래스 인스턴스만 추가하면 끝!
    active_crawlers: List[BaseCrawler] = [
        WoowahanCrawler(),
        DaangnCrawler(),
    ]

    manager = BlogCrawlManager(crawlers=active_crawlers)
    total_data = manager.run_all()

    with open("raw_articles.json", "w", encoding="utf-8") as f:
        json.dump(total_data, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 통합 RSS 수집 완료! 총 {len(total_data)}개 아티클이 [raw_articles.json]에 저장되었습니다.")