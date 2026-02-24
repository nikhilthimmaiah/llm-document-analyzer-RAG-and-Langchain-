import pandas as pd
import os

def parse_excel_questions(file_path):
    MAX_EXCEL_QUESTIONS = 150 #sfety limit to avoid overload
    df = pd.read_excel(file_path, sheet_name=0).head(MAX_EXCEL_QUESTIONS)

    # Normalize column names
    df.columns = [str(c).strip().lower() for c in df.columns]

    # Case 1: Proper column name
    if "question" in df.columns:
        questions = df["question"].dropna().astype(str).tolist()
    else:
        # Case 2: Lazy Excel (first column)
        first_col = df.columns[0]
        questions = df[first_col].dropna().astype(str).tolist()

    return [q.strip() for q in questions if q.strip()]
