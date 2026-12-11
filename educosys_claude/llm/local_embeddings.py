"""Local embedding adapter for the desktop vector-search pipeline."""
from functools import lru_cache
from langchain_core.embeddings import Embeddings


@lru_cache(maxsize=2)
def _model(name):
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=name)


class LocalEmbeddings(Embeddings):
    def __init__(self, model_name="BAAI/bge-small-en-v1.5"):
        self.model_name = model_name

    def embed_documents(self, texts):
        return [vector.tolist() for vector in _model(self.model_name).embed(texts)]

    def embed_query(self, text):
        return self.embed_documents([text])[0]
