from langchain_community.document_loaders import PyPDFLoader, TextLoader
import os
 
DATA_DIR = "data"
def load_documents():
    documents = []
    
    for file in os.listdir(DATA_DIR):
        path = os.path.join(DATA_DIR, file)
    
        if file.endswith(".pdf"):
            documents.extend(PyPDFLoader(path).load())
        elif file.endswith(".txt"):
            documents.extend(TextLoader(path).load())
    
    print(f"📄 Loaded {len(documents)} documents")
    
    # -----------------------------
    # 10. SOURCES (PDF NAME + PAGE)
    # -----------------------------
    sources = []

    for doc in documents:
        sources.append(
            f"{os.path.basename(doc.metadata['source'])} (Page {doc.metadata['page']})"
        )
    return documents, sources
