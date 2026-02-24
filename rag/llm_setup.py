# =========================================================
# 5. LLM — Using Ollama (phi3:mini)
# =========================================================

from langchain_community.llms import Ollama

llm = Ollama(
    model="phi3:mini",    
    temperature=0.1
)

print("🧠 Phi-3 Mini loaded via Ollama")


# =========================================================
# OPTIONAL: Groq API
# =========================================================
'''
# To enable Groq later:
# pip install groq langchain_groq

from langchain_groq import ChatGroq

use_groq = True  #change to false when you are not using it

if use_groq:
    import os
    
    

# read key safely from environment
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


def get_llm():
    return llm