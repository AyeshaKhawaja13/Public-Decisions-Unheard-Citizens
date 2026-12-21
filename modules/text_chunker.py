class TextChunker:
    def __init__(self, chunk_size: int = 1800, overlap: int = 220):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, source_name: str, page_results: list[dict]) -> list[dict]:
        chunks = []
        for page in page_results:
            text = " ".join(page["text"].split())
            if not text:
                continue
            start = 0
            while start < len(text):
                end = min(start + self.chunk_size, len(text))
                chunks.append(
                    {
                        "source": source_name,
                        "page": page.get("page"),
                        "reference_type": page.get(
                            "reference_type",
                            "Page" if page.get("page") is not None else "Reference",
                        ),
                        "reference_value": page.get(
                            "reference_value", page.get("page")
                        ),
                        "text": text[start:end].strip(),
                    }
                )
                if end == len(text):
                    break
                start = end - self.overlap
        return chunks
