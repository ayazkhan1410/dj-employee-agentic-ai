import chromadb

from chromadb.utils.embedding_functions import (
    DefaultEmbeddingFunction
)

# initializing chromadb
client = chromadb.PersistentClient(path="./chroma_db")
embedding_func = DefaultEmbeddingFunction()

# get or create collection - just like table in regular db
collection = client.get_or_create_collection(
    name="brightcart_docs",
    embedding_function=embedding_func
)
