from typing import List, Optional
from fastapi import FastAPI, Query
from pydantic import BaseModel, Field
from search import hybrid_search_api  # search.py에서 검색 로직 로드

app = FastAPI(
    title="Tech Blog Hybrid Search API",
    description="OpenSearch 기반 BM25 + Vector 하이브리드 검색 API 서버",
    version="1.0.0",
)


# --- Response DTO (Pydantic Model) ---
class ArticleResponse(BaseModel):
    id: int
    title: str
    category: str
    url: str
    date: Optional[str] = Field(default="", description="발행일자")  # None이 들어와도 에러 없이 "" 처리
    source: str
    score: float = Field(..., description="OpenSearch 하이브리드 연관도 점수")


class SearchResponse(BaseModel):
    query: str
    category: Optional[str]
    total_count: int
    results: List[ArticleResponse]


# --- Health Check Endpoint ---
@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "message": "Search API Server is running"}


# --- Search API Endpoint (@GetMapping과 동일) ---
@app.get(
    "/api/v1/search",
    response_model=SearchResponse,
    summary="기술 블로그 하이브리드 검색",
    tags=["Search"]
)
def search_articles(
    q: str = Query(..., description="검색할 키워드 또는 문장"),
    category: Optional[str] = Query("전체", description="카테고리 필터 (기본값: 전체)"),
    size: int = Query(5, ge=1, le=20, description="반환할 결과 개수 (1~20)")
):
    """
    - **q**: 검색 키워드 (BM25 + 384차원 Vector 하이브리드 검색 수행)
    - **category**: 특정 카테고리 필터링 (Exact Match)
    - **size**: 가져올 아티클 수
    """
    results = hybrid_search_api(query_text=q, category_filter=category, top_k=size)

    return SearchResponse(
        query=q,
        category=category,
        total_count=len(results),
        results=results
    )