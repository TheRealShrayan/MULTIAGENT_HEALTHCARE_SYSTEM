import os
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

def get_medication_retriever():
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    index_path = "indexes/medication_index"
    faiss_file = os.path.join(index_path, "index.faiss")

    if os.path.exists(index_path) and os.path.exists(faiss_file):
        vectorstore = FAISS.load_local(
            index_path, 
            embeddings, 
            allow_dangerous_deserialization=True
        )
    else:
        os.makedirs(index_path, exist_ok=True)
        default_text = "Clinical pharmacology guidelines: Aspirin 325mg chewable for acute cardiac triage if no contraindications. Monitor drug interactions."
        vectorstore = FAISS.from_texts([default_text], embeddings)
        vectorstore.save_local(index_path)

    return vectorstore.as_retriever(search_kwargs={"k": 3})