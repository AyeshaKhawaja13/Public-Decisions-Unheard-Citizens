from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class DocumentRetriever:
    def __init__(self, chunks: list[dict], relevance_threshold: float = 0.08):
        self.chunks = chunks
        self.relevance_threshold = relevance_threshold
        texts = [chunk["text"] for chunk in chunks]
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            max_features=20000,
        )
        self.matrix = self.vectorizer.fit_transform(texts) if texts else None

    def retrieve(self, query: str, top_k: int = 5) -> list[dict]:
        if self.matrix is None:
            return []
        query_vector = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vector, self.matrix).ravel()
        indices = scores.argsort()[::-1][:top_k]
        results = []
        for index in indices:
            if float(scores[index]) < self.relevance_threshold:
                continue
            result = dict(self.chunks[index])
            result["score"] = float(scores[index])
            results.append(result)
        return results
