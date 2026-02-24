import os
import torch
import numpy as np
import os
 
# =========================================================
# 1. Load Local Documents (PDF / TXT)
# =========================================================
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
 
DATA_DIR = "data"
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
# =========================================================
# 2. Chunking
# =========================================================
splitter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=50
)
 
chunks = splitter.split_documents(documents)
print(f"✂️ Created {len(chunks)} chunks")
 
# =========================================================
# 3. Embeddings (MiniLM – CPU Friendly)
# =========================================================
from langchain_community.embeddings import HuggingFaceEmbeddings
 
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)
 
# =========================================================
# 4. Vector Store (ChromaDB)
# =========================================================
from langchain_community.vectorstores import Chroma
 
vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    persist_directory="./chroma_db"
)
 
vectorstore.persist()
print("📦 Stored embeddings in ChromaDB")
 
# =========================================================
# 5. LLM — Using Ollama (phi3:mini)
# =========================================================

from langchain_community.llms import Ollama

llm = Ollama(
    model="phi3:mini",    # ⬅️ NEW LLM (fast + accurate)
    temperature=0.1
)

print("🧠 Phi-3 Mini loaded via Ollama")


# =========================================================
# OPTIONAL: Groq API (COMMENTED)
# =========================================================

# To enable Groq later:
# pip install groq langchain_groq
'''
from langchain_groq import ChatGroq

use_groq = True  # <--- keep as True for now

if use_groq:
    import os
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")

    llm = ChatGroq(
        groq_api_key=os.environ["GROQ_API_KEY"],
        model_name="llama-3.1-8b-instant",   # <--- FIXED MODEL
        temperature=0.2
    )
    print("🧠 Using Groq LLM")
else:
    from langchain_community.llms import Ollama
    llm = Ollama(model="phi3.5:mini", temperature=0.2)
    print("🧠 Using Local Ollama Model")

'''


# =========================================================
# 6. Runnable-Based RAG Chain (Stable API)
# =========================================================
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
 
retriever = vectorstore.as_retriever(search_kwargs={"k": 3})

 
prompt = ChatPromptTemplate.from_template(
    """Answer the question using only the context below.
 
Context:
{context}
 
Question:
{question}
 
Answer:"""
)
 
def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)
 
rag_chain = (
    {
        "context": retriever | format_docs,
        "question": RunnablePassthrough(),
    }
    | prompt
    | llm
    | StrOutputParser()
)
#=================Actualu Rag chain for history and DB================================#


def run_rag(question: str):
    # ---- Retrieval ----
    results = vectorstore.similarity_search_with_score(question, k=7)
    '''results = vectorstore.max_marginal_relevance_search_with_score(
    question,
    k=3,        # number of sources you WANT to show
    fetch_k=15, # candidates to choose from
    lambda_mult=0.7

)'''
    for doc, score in results:
      print("source:", doc.metadata.get("source"), "score:", round(score, 4))

    if not results:
        return {
            "question": question,
            "answer": "No relevant information found.",
            "confidence": 0.0,
            "confidence_level": "LOW",
            "confidence_color": "red",
            "is_relevant": False,
            "sources": []
        }

    scores = [score for _, score in results]

    # ---- Generate answer ----
    answer = rag_chain.invoke(question)

    confidence_level = "LOW"
    confidence_color = "red"

    # ---- Confidence (top-3 avg, NOT fake) ----
    best_score = min(scores)  # lowest distance = best match
    confidence = round((1 - best_score) * 100, 2)

    if best_score > 0.85:
        answer = "The answer is not found in the uploaded documents."
        confidence = 0.0
        
        #confidence_level = "LOW"
        #confidence_color = "red"
    else:

        if confidence >= 60:
            confidence_level = "HIGH"
            confidence_color = "green"
        elif confidence >= 40:
            confidence_level = "MEDIUM"
            confidence_color = "yellow"
        else:
            confidence_level = "LOW"
            confidence_color = "red"

    is_relevant = best_score <= 0.8

    # ---- SOURCE COLLECTION (MULTI-PDF, GUARANTEED) ----
    source_map = {}

    for doc, score in results:
        file = doc.metadata.get("source")
        page = doc.metadata.get("page", 0) + 1
        
        

        if file not in source_map:
            source_map[file] = {
                "file": file,
                "page": page,
                "best_score": score
            }

    MAX_SOURCES = 3

    sources = sorted(
    source_map.values(),
    key=lambda x: x["best_score"]
    )[:MAX_SOURCES] 

    sources = [
        {
            "file": s["file"],
            "page": s["page"],
            "score": round(s["best_score"], 4)
        }
        for s in sources
    
    ]

    if not is_relevant:
      sources = []

    return {
        "question": question,
        "answer": answer,
        "confidence": confidence,
        "confidence_level": confidence_level,
        "confidence_color": confidence_color,
        "is_relevant": is_relevant,
        "sources": sources
    }
# =========================================================
# 7. Query Loop
# =========================================================


def ask_question():
    while True:
        question = input("\n❓ Ask a question (type 'exit' to quit): ")
        if question.lower() == "exit":
            break

        result = run_rag(question)

        print("\n🧠 Answer:\n", result["answer"])
        print(
            f"\n📊 Confidence ({result['confidence_level']}): "
            f"{result['confidence']}%"
        )

        if result["is_relevant"] and result["sources"]:
            print("\n📚 Sources:")
            for i, s in enumerate(result["sources"], 1):
                print(f"Source {i}:")
                print(f"  File : {s['file']}")
                print(f"  Page : {s['page']}")
                print(f"  Score: {s['score']}")
        else:
            print("\n📚 Sources: None (low relevance)")


# run
if __name__ == "__main__":
    ask_question() 
    