"""Build the chat's knowledge base from data/documents/. Run again when a document changes.

    python build_index.py
"""
from app import config, rag

if __name__ == "__main__":
    chunks = rag.build_index()
    print(f"Indexed {len(chunks)} chunks with {config.EMBEDDING_MODEL} into {config.INDEX_DIR}")
    print("Restart the backend if it is running.")
