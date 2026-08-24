import requests
import streamlit as st

# 페이지 기본 설정
st.set_page_config(
    page_title="Tech Blog Hybrid Search Engine",
    page_icon="🔍",
    layout="wide"
)

# 백엔드 FastAPI 서버 URL
FASTAPI_SEARCH_URL = "http://localhost:8000/api/v1/search"

# UI 헤더
st.title("🔍 기술 블로그 하이브리드 검색 플랫폼")
st.caption("OpenSearch + BM25 + 384차원 Vector Search 기반 통합 기술 메타 검색 엔진")

# 검색 컨트롤 레이아웃 (검색어 입력창 & 카테고리 필터)
col1, col2, col3 = st.columns([4, 2, 1])

with col1:
    search_query = st.text_input(
        "검색어 입력",
        placeholder="예: 백엔드, AI, 배민, 당근, RAG...",
        label_visibility="collapsed"
    )

with col2:
    category_filter = st.selectbox(
        "카테고리 필터",
        ["전체", "IT/기술"],
        label_visibility="collapsed"
    )

with col3:
    search_button = st.button("검색", type="primary", use_container_width=True)

st.divider()

# 검색 실행 및 결과 시각화
if search_button or search_query:
    if not search_query.strip():
        st.warning("검색어를 입력해 주세요.")
    else:
        try:
            # FastAPI 백엔드 REST API 호출
            with st.spinner("OpenSearch 하이브리드 검색 수행 중..."):
                params = {
                    "q": search_query,
                    "category": category_filter,
                    "size": 10
                }
                response = requests.get(FASTAPI_SEARCH_URL, params=params, timeout=5)

            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])
                total_count = data.get("total_count", 0)

                st.subheader(f"📊 검색 결과 ({total_count}건)")

                if not results:
                    st.info("검색 결과가 없습니다.")
                else:
                    for idx, item in enumerate(results, 1):
                        # 아티클 카드 UI 구성
                        with st.container():
                            col_a, col_b = st.columns([8, 2])

                            with col_a:
                                # 출처 태그 색상 구분
                                source_tag = item['source']
                                badge = "🟧 [당근]" if source_tag == "당근" else "🟦 [우아한형제들]"

                                st.markdown(f"#### [{idx}] [{item['title']}]({item['url']})")
                                st.caption(f"{badge} | 작성일자: {item['date']} | 카테고리: {item['category']}")

                            with col_b:
                                st.metric(label="Search Score", value=f"{item['score']:.4f}")

                            st.divider()

            else:
                st.error(f"❌ API 서버 응답 에러 (Status: {response.status_code})")

        except requests.exceptions.ConnectionError:
            st.error("⚠️ FastAPI 백엔드 서버에 연결할 수 없습니다. (`uvicorn main:app --port 8000`이 켜져 있는지 확인해 주세요)")