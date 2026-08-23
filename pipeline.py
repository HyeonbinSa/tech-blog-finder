import json
import pandas as pd
from opensearchpy import OpenSearch
from sentence_transformers import SentenceTransformer

INDEX_NAME = "tech-blog-index"


def get_opensearch_client():
    """OpenSearch 클라이언트 연결"""
    return OpenSearch(
        hosts=[{"host": "localhost", "port": 9200}],
        use_ssl=False,
        verify_certs=False,
    )


def create_index_if_not_exists(client):
    """OpenSearch 인덱스 스키마 정의 및 생성"""
    if client.indices.exists(index=INDEX_NAME):
        print(f"🗑️ 기존 인덱스 [{INDEX_NAME}] 삭제 후 재생성합니다...")
        client.indices.delete(index=INDEX_NAME)

    # 384차원 HNSW k-NN 벡터 스키마 및 메타데이터 필드 정의
    index_body = {
        "settings": {
            "index": {
                "knn": True,
                "number_of_shards": 1,
                "number_of_replicas": 0
            }
        },
        "mappings": {
            "properties": {
                "id": {"type": "integer"},
                "title": {"type": "text"},
                "content": {"type": "text"},
                "category": {"type": "keyword"},  # 카테고리 필터링용 (Exact Match)
                "url": {"type": "keyword"},  # 원본 링크
                "date": {"type": "date", "format": "yyyy-MM-dd||yyyy-MM-dd'T'HH:mm:ss||epoch_millis"},  # 날짜 정렬/범위 검색용
                "source": {"type": "keyword"},
                "vector": {  # 384차원 의미 벡터
                    "type": "knn_vector",
                    "dimension": 384,
                    "method": {
                        "name": "hnsw",
                        "space_type": "cosinesimil",
                        "engine": "nmslib",
                    },
                },
            }
        },
    }

    client.indices.create(index=INDEX_NAME, body=index_body)
    print(f"✅ OpenSearch 인덱스 [{INDEX_NAME}] 스키마 생성 완료!")


def run_pipeline():
    """임베딩 및 인덱싱 ETL 파이프라인 메인 실행 함수"""
    # 1. 크롤링 데이터 읽기
    try:
        with open("raw_articles.json", "r", encoding="utf-8") as f:
            raw_data = json.load(f)
    except FileNotFoundError:
        print("❌ 'raw_articles.json' 파일이 없습니다. 'python crawler.py'를 먼저 실행해 주세요!")
        return

    print(f"📦 총 {len(raw_data)}개의 기술블로그 아티클 데이터를 읽어왔습니다.")

    df = pd.DataFrame(raw_data)

    # 2. 임베딩 모델 로드 및 Vector 생성
    print("🧠 SentenceTransformer (all-MiniLM-L6-v2) 모델 로드 중...")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    # 검색 품질 극대화를 위해 제목(title)과 본문 요약(content)을 결합하여 임베딩
    df["text_for_embedding"] = df["title"] + " " + df["content"]

    print("⚡ 텍스트 ➔ 384차원 Vector 임베딩 변환 수행 중...")
    embeddings = model.encode(df["text_for_embedding"].tolist())
    df["vector"] = [vec.tolist() for vec in embeddings]

    # 3. OpenSearch 적재
    client = get_opensearch_client()
    create_index_if_not_exists(client)

    print("🚀 OpenSearch에 데이터 적재(Indexing) 중...")
    success_count = 0

    for _, row in df.iterrows():
        doc = {
            "id": int(row["id"]),
            "title": row["title"],
            "content": row["content"],
            "category": row["category"],
            "url": row["url"],
            "date": row["date"] if row["date"] else None,
            "source": row["source"],
            "vector": row["vector"],
        }
        client.index(index=INDEX_NAME, id=row["id"], body=doc)
        success_count += 1

    client.indices.refresh(index=INDEX_NAME)
    print(f"\n🎉 성공! 총 {success_count}개 아티클이 [{INDEX_NAME}] 인덱스에 저장되었습니다.")


if __name__ == "__main__":
    run_pipeline()