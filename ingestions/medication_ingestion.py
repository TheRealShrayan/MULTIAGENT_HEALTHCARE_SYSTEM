import os
from langchain_community.document_loaders import PyMuPDFLoader
# 1. Update Import
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import  MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

def run_ingestion():
    source_dir = "docs/medication_agent_docs"
    output_path = "indexes/medication_index"

    if not os.path.exists(source_dir):
        print(f"Error: {source_dir} not found.")
        return

    print(f"Ingesting PDFs from {source_dir}...")

    all_docs = []
    for filename in os.listdir(source_dir):
        if filename.endswith(".pdf"):
            file_path = os.path.join(source_dir, filename)
            try:
                loader = PyMuPDFLoader(file_path)
                all_docs.extend(loader.load())
                print(f"Successfully loaded: {filename}")
            except Exception as e:
                print(f"Skipping {filename} due to error: {e}")

    if not all_docs:
        print("No documents were loaded. Check your PDF files.")
        return

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        separators=["\n\n\n", "\n\n", "\n", " ", ""]
    )
    splits = splitter.split_documents(all_docs)
    total_splits = len(splits)
    print(f"Total text chunks created: {total_splits}")

    # 2. Setup HuggingFace Embeddings
    # Using a popular, efficient model: all-MiniLM-L6-v2
    print("Loading HuggingFace embeddings model...")
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

    # 3. Initialize FAISS
    print("Initializing FAISS Vector Store...")
    batch_size = 100
    first_batch_end = min(batch_size, total_splits)
    vectorstore = FAISS.from_documents(splits[:first_batch_end], embeddings)

    # 4. Add remaining chunks in batches
    print(f"Generating embeddings in batches of {batch_size}...")
    for i in range(first_batch_end, total_splits, batch_size):
        batch = splits[i:i + batch_size]
        vectorstore.add_documents(batch)
        print(f"Processed chunks {i} to {min(i + batch_size, total_splits)} of {total_splits}")

    os.makedirs(output_path, exist_ok=True)
    vectorstore.save_local(output_path)

    print(f"\nSuccess! Medication index saved at '{output_path}'.")

if __name__ == "__main__":
    run_ingestion()