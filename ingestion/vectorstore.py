from pathlib import Path
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from dotenv import load_dotenv

from ingestion.chunker import text_splitter
from ingestion.loader import load_file
from rag.retriever import ChromaRetriever

load_dotenv()

PUBLIC_DOCUMENTS = ("techshop_faq.md", "techshop_refund_policy.md")

if __name__ == "__main__":
    # Load documents from a file
    folder_path = Path("./data")
    all_documents = []

    for filename in PUBLIC_DOCUMENTS:
        documents = load_file(str(folder_path / filename))
        all_documents.extend(documents)
        print(f"Loaded {len(documents)} documents from {filename}")
    
    # Split the documents into chunks
    all_chunks = []

    for doc in all_documents:
        chunks = text_splitter(doc.page_content)
        for chunk in chunks:
            chunk.metadata.update(doc.metadata)  # Preserve original metadata
            all_chunks.append(chunk)

    if not all_chunks:
        print("No chunks were created from the documents.")
    else:
        print(f"Created {len(all_chunks)} chunks from the documents.")
        model_kwargs = {
            "device": "cpu" 
        }
        encode_kwargs = {
            "normalize_embeddings": True,
            "batch_size": 32
        }
        model_name = ChromaRetriever.DEFAULT_MODEL
        # Embed the document chunks
        embedding_function = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs=model_kwargs,
            encode_kwargs=encode_kwargs
            )
        # Create a vector store and add the embedded documents
        vector_store = Chroma(
            collection_name=ChromaRetriever.DEFAULT_COLLECTION,
            embedding_function=embedding_function,
            persist_directory=ChromaRetriever.DEFAULT_PERSIST_DIR,
            )
        vector_store.add_documents(all_chunks, ids=[f"policy-{i}" for i in range(len(all_chunks))])
        print(f"Added {len(all_chunks)} chunks to the vector store.")
