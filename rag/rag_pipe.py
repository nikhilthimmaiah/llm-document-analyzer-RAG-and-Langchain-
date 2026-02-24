# =========================================================
# 6. Runnable-Based RAG Chain (Stable API)
# =========================================================
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

from rag.loader import load_documents
from rag.chunker import chunk_documents
from rag.vectordb import create_vectorstore
from rag.llm_setup import get_llm

# ================== BUILD PIPELINE ONCE ==================
documents, sources = load_documents()
chunks = chunk_documents(documents)
vectorstore = create_vectorstore(chunks)
llm = get_llm()
 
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