import sys
from opensearchpy import OpenSearch
from sentence_transformers import SentenceTransformer

INDEX_NAME = "tech-blog-index"

print("🧠 검색용 SentenceTransformer 모델 로드 중...")
model = SentenceTransformer("all-MiniLM-L6-v2")

client = OpenSearch(
    hosts=[{"host": "localhost", "port": 9200}],
    use_ssl=False,
    verify_certs=False,
)


def hybrid_search(query_text: str, category_filter: str = None, top_k: int = 5):
    """
    카테고리 필터 + BM25 키워드 + k-NN 벡터 하이브리드 검색기 (should 구조)
    """
    # 1. 검색어를 384차원 Vector로 변환
    query_vector = model.encode(query_text, convert_to_tensor=True).cpu().tolist()

    # 2. should (OR) 절을 사용하여 키워드 일치 OR 의미적 유사도 중 하나만 만족해도 스코어링 반영
    should_clause = [
        # BM25 키워드 검색 (제목 가중치 3배)
        {
            "multi_match": {
                "query": query_text,
                "fields": ["title^3", "content"],
                "boost": 1.0
            }
        },
        # k-NN 의미(Semantic) 벡터 검색
        {
            "knn": {
                "vector": {
                    "vector": query_vector,
                    "k": top_k * 2
                }
            }
        }
    ]

    filter_clause = []
    # 카테고리 필터가 지정된 경우 Exact Match 필터 적용
    if category_filter and category_filter != "전체":
        filter_clause.append({"term": {"category": category_filter}})

    # 최종 OpenSearch 쿼리 작성 (minimum_should_match=1)
    search_body = {
        "size": top_k,
        "query": {
            "bool": {
                "should": should_clause,
                "minimum_should_match": 1,  # BM25 또는 Vector 중 최소 1개 이상 매칭되면 검색 결과에 포함
                "filter": filter_clause
            }
        },
        "_source": ["id", "title", "category", "url", "date", "source"]
    }

    response = client.search(index=INDEX_NAME, body=search_body)
    hits = response["hits"]["hits"]

    print(f"\n🔍 검색어: '{query_text}' | 카테고리 필터: [{category_filter or '전체'}]")
    print(f"📊 검색 결과: 총 {len(hits)}건\n" + "-" * 60)

    for idx, hit in enumerate(hits, 1):
        source = hit["_source"]
        score = hit["_score"]
        print(f"[{idx}] {source['title']}")
        print(f"    - 출처/카테고리: {source['source']} | {source['category']}")
        print(f"    - 작성일자: {source['date']}")
        print(f"    - 링크: {source['url']}")
        print(f"    - Score: {score:.4f}")
        print("-" * 60)


def hybrid_search_api(query_text: str, category_filter: str = None, top_k: int = 5):
    """
        FastAPI 서버 연결용 검색 함수 (List[dict] 반환)
        """
    query_vector = model.encode(query_text, convert_to_tensor=True).cpu().tolist()

    should_clause = [
        {"multi_match": {"query": query_text, "fields": ["title^3", "content"], "boost": 1.0}},
        {"knn": {"vector": {"vector": query_vector, "k": top_k * 2}}}
    ]

    filter_clause = []
    if category_filter and category_filter != "전체":
        filter_clause.append({"term": {"category": category_filter}})

    search_body = {
        "size": top_k,
        "query": {
            "bool": {
                "should": should_clause,
                "minimum_should_match": 1,
                "filter": filter_clause
            }
        },
        "_source": ["id", "title", "category", "url", "date", "source"]
    }

    response = client.search(index=INDEX_NAME, body=search_body)
    hits = response["hits"]["hits"]

    results = []
    for hit in hits:
        source = hit["_source"]
        results.append({
            "id": source.get("id", 0),
            "title": source.get("title") or "제목 없음",
            "category": source.get("category") or "IT/기술",
            "url": source.get("url") or "#",
            "date": source.get("date") if source.get("date") is not None else "",  # None 완전 방어
            "source": source.get("source") or "기타",
            "score": round(hit["_score"], 4) if hit.get("_score") else 0.0
        })

    return results


if __name__ == "__main__":
    print("=== 🚀 기술 블로그 하이브리드 검색 테스트 ===")

    # Test 1: 전체 카테고리 대상 하이브리드 검색
    hybrid_search(query_text="AI", category_filter="전체")

    # Test 2: 실제 존재하는 카테고리명('IT/기술') 필터 적용 검색
    hybrid_search(query_text="백엔드", category_filter="IT/기술")
