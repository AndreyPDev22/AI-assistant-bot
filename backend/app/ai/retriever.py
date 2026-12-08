import asyncio
from pathlib import PurePosixPath
from urllib.parse import urlparse

from qdrant_client import QdrantClient, models


class KnowledgeRetriever:
    def __init__(
        self,
        qdrant_url: str,
        qdrant_api_key: str,
        collection_name: str = "polytech_kb",
        embed_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        bm25_model: str = "Qdrant/bm25",
    ):
        self.client = QdrantClient(url=qdrant_url, api_key=qdrant_api_key, timeout=30)
        self.collection_name = collection_name
        self.embed_model = embed_model
        self.bm25_model = bm25_model

    @staticmethod
    def _extract_name(url: str, title: str) -> str:
        filename = PurePosixPath(urlparse(url).path).name
        if "." in filename:
            return filename
        return title or url or "document"

    @staticmethod
    def _rank_score(pt) -> float:
        score = pt.score or 0.0
        url = (pt.payload or {}).get("url", "")
        if "/article/" in url:
            return score * 1.25
        if "/news/" in url:
            return score * 0.70
        return score

    def _build_query_request(self, query: str, limit: int) -> models.QueryRequest:
        return models.QueryRequest(
            prefetch=[
                models.Prefetch(
                    query=models.Document(text=query, model=self.embed_model),
                    using="dense",
                    limit=45,
                ),
                models.Prefetch(
                    query=models.Document(text=query, model=self.bm25_model),
                    using="bm25",
                    limit=45,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=True,
        )

    def _search_sync(self, queries: list[str], limit: int) -> list[dict]:
        clean_queries = [q.strip() for q in queries if q and q.strip()][:3]
        if not clean_queries:
            return []

        per_query_limit = max(12, limit * 2)
        requests = [self._build_query_request(q, per_query_limit) for q in clean_queries]

        batch_results = self.client.query_batch_points(
            collection_name=self.collection_name,
            requests=requests,
        )

        ranked_lists = [
            sorted(res.points, key=self._rank_score, reverse=True)
            for res in batch_results
        ]

        seen_ids = set()
        url_counts: dict[str, int] = {}
        merged_points = []
        max_len = max((len(pts) for pts in ranked_lists), default=0)

        for i in range(max_len):
            for pts in ranked_lists:
                if i < len(pts):
                    pt = pts[i]
                    pid = str(pt.id)
                    url = (pt.payload or {}).get("url", "")
                    if pid not in seen_ids and url_counts.get(url, 0) < 2:
                        seen_ids.add(pid)
                        if url:
                            url_counts[url] = url_counts.get(url, 0) + 1
                        merged_points.append(pt)
                        if len(merged_points) >= limit:
                            break
            if len(merged_points) >= limit:
                break

        results = []
        for h in merged_points:
            p = h.payload or {}
            url = p.get("url", "")
            title = p.get("title", "")
            results.append({
                "id": str(h.id),
                "name": self._extract_name(url, title),
                "title": title,
                "content": p.get("text", ""),
                "source_url": url,
            })
        return results

    async def search(self, query: str | list[str], limit: int = 8) -> list[dict]:
        queries = [query] if isinstance(query, str) else list(query)
        return await asyncio.to_thread(self._search_sync, queries, limit)