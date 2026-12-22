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


def split_text(text, chunk_size=500):
    """
    Split text into smaller chunks without breaking individual words.

    Args:
        text (str): The input text to split.
        chunk_size (int): Target number of characters per chunk.
                          Defaults to 500.

    Returns:
        list[str]: A list of text chunks.

    Note:
        A chunk may exceed the target size to keep words intact.
    """
    # Store all completed chunks
    chunks = []

    # Temporarily store words for the current chunk
    current_chunk = ""

    # Split the input text into individual words
    for word in text.split():
        # Append the word with a space to maintain word separation
        current_chunk += word + " "

        # Save the chunk once it reaches the target size
        if len(current_chunk) >= chunk_size:
            chunks.append(current_chunk.strip())

            # Reset the current chunk to start building the next one
            current_chunk = ""

    # Save the remaining text if it is smaller than the target size
    if current_chunk:
        chunks.append(current_chunk.strip())

    return chunks
