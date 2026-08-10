import os
from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter

def run_ingestion():
    source_dir = "docs/heart_agent_docs"
    output_path = "indexes/heart_index"
    
    if not os.path.exists(source_dir):
        print(f"Error: {source_dir} not found.")
        return

    print(f"Ingesting PDFs from {source_dir}...")
    loader = PyPDFDirectoryLoader(source_dir)
    docs = loader.load()
    
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    splits = splitter.split_documents(docs)
    total_splits = len(splits)

    # Use HuggingFace local embeddings
    print("Loading HuggingFace embeddings model...")
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    
    # Process in batches to prevent memory crashes
    print(f"Creating FAISS index with {total_splits} chunks...")
    batch_size = 100
    
    # Initialize with the first batch
    vectorstore = FAISS.from_documents(splits[:batch_size], embeddings)
    
    # Add remaining batches
    for i in range(batch_size, total_splits, batch_size):
        batch = splits[i:i + batch_size]
        vectorstore.add_documents(batch)
        print(f"Processed chunks {i} to {min(i + batch_size, total_splits)} of {total_splits}")
    
    os.makedirs(output_path, exist_ok=True)
    vectorstore.save_local(output_path)
    print(f"\nSuccess! Heart index ready with {len(docs)} documents and {total_splits} chunks.")

if __name__ == "__main__":
    run_ingestion()