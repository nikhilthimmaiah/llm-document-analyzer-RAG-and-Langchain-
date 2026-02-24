from database.db import get_db_connection

'''
def get_cached_answer(user_id, question_text):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP 1
            a.id,
            a.answer_text,
            a.confidence,
            a.confidence_level,
            a.confidence_color
        FROM questions q
        JOIN answers a ON a.question_id = q.id
        WHERE q.user_id = ?
          AND LOWER(q.question_text) = LOWER(?)
        ORDER BY
            CASE 
                WHEN a.answer_source = 'USER' THEN 1
                ELSE 2
            END,
            a.id DESC
    """, user_id, question_text.strip())

    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "answer_id": row[0],
            "answer": row[1],
            "confidence": row[2],
            "confidence_level": row[3],
            "confidence_color": row[4]
        }

    return None
'''
def get_cached_answer(user_id, question_text):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP 1
            a.id,
            a.answer_text,
            a.confidence,
            a.confidence_level,
            a.confidence_color
        FROM questions q
        JOIN answers a ON a.question_id = q.id
        WHERE q.user_id = ?
          AND LOWER(q.question_text) = LOWER(?)
        ORDER BY
            CASE 
                WHEN a.answer_source = 'USER' THEN 0
                ELSE 1
            END,
            a.created_at DESC
    """, user_id, question_text.strip())

    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "answer_id": row[0],
            "answer": row[1],
            "confidence": row[2],
            "confidence_level": row[3],
            "confidence_color": row[4],
        }

    return None


'''
def get_cached_answer(user_id: int, question_text: str):
    """
    Lookup: return latest answer if same user asked same question before
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP 1
            a.id AS answer_id,
            a.answer_text,
            a.confidence,
            a.answer_source
        FROM questions q
        JOIN answers a ON a.question_id = q.id
        WHERE
            q.user_id = ?
            AND LOWER(q.question_text) = LOWER(?)
        ORDER BY q.created_at DESC
    """, user_id, question_text.strip())

    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "answer_id": row[0],
            "answer": row[1],
            "confidence": row[2],
            "answer_source": row[3]
        }

    return None


'''




def get_sources_for_answer(answer_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1️⃣ Try sources for THIS answer
    cursor.execute("""
        SELECT document_name, page_number, score
        FROM answer_sources
        WHERE answer_id = ?
    """, answer_id)

    rows = cursor.fetchall()

    if rows:
        conn.close()
        return [
            {"file": r[0], "page": r[1], "score": r[2]}
            for r in rows
        ]

    # 2️⃣ No sources → check parent_answer_id
    cursor.execute("""
        SELECT parent_answer_id
        FROM answers
        WHERE id = ?
    """, answer_id)

    parent = cursor.fetchone()

    if parent and parent[0]:
        cursor.execute("""
            SELECT document_name, page_number, score
            FROM answer_sources
            WHERE answer_id = ?
        """, parent[0])

        rows = cursor.fetchall()
        conn.close()

        return [
            {"file": r[0], "page": r[1], "score": r[2]}
            for r in rows
        ]

    conn.close()
    return []

'''
def get_cached_excel_answer(user_id, question_text):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP 1
            ea.id,
            ea.answer_text,
            ea.confidence,
            ea.confidence_level,
            ea.confidence_color
        FROM excel_questions eq
        JOIN excel_answers ea ON ea.excel_question_id = eq.id
        JOIN excel_files ef ON eq.excel_file_id = ef.id
        WHERE ef.user_id = ?
          AND LOWER(eq.question_text) = LOWER(?)
          AND ea.status IN ('saved', 'edited')
        ORDER BY ea.id DESC
    """, user_id, question_text.strip())

    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "answer_id": row[0],              # ✅ SAME AS MANUAL ASK
            "answer": row[1],
            "confidence": row[2],
            "confidence_level": row[3],
            "confidence_color": row[4],
            "source": "DB"
        }

    return None

'''

def derive_confidence_meta(confidence):
    if confidence is None:
        return "LOW", "red"

    if confidence >= 60:
        return "HIGH", "green"
    elif confidence >= 40:
        return "MEDIUM", "#FFC107"  # amber
    else:
        return "LOW", "red"
    
def get_cached_excel_answer(user_id, question_text):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP 1
            ea.id,
            ea.answer_text,
            ea.confidence
        FROM excel_questions eq
        JOIN excel_answers ea 
            ON ea.excel_question_id = eq.id
        JOIN excel_files ef
            ON ef.id = eq.excel_file_id
        WHERE ef.user_id = ?
          AND LOWER(CAST(eq.question_text AS NVARCHAR(MAX))) = LOWER(?)
        ORDER BY
            CASE WHEN ea.answer_source = 'USER' THEN 0 ELSE 1 END,
            ea.id DESC
    """, user_id, question_text.strip())

    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    excel_answer_id, answer_text, confidence = row

    #  ALWAYS derive here (single source of truth)
    confidence_level, confidence_color = derive_confidence_meta(confidence)

    return {
        "excel_answer_id": excel_answer_id,
        "answer": answer_text,
        "confidence": confidence,
        "confidence_level": confidence_level,
        "confidence_color": confidence_color
    }





'''
def get_cached_excel_answer(user_id, question_text):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP 1
            ea.id,
            ea.answer_text,
            ea.confidence,
            ea.confidence_level,
            ea.confidence_color
        FROM excel_questions eq
        JOIN excel_answers ea 
            ON ea.excel_question_id = eq.id
        JOIN excel_files ef
            ON ef.id = eq.excel_file_id
        WHERE ef.user_id = ?
           AND LOWER(CAST(eq.question_text AS NVARCHAR(MAX))) = LOWER(?)

        ORDER BY
    CASE
        WHEN ea.answer_source = 'USER' THEN 1
        ELSE 2
    END,
    ea.updated_at DESC
    """, user_id, question_text.strip())

    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "excel_answer_id": row[0],
            "answer": row[1],
            "confidence": row[2],
            "confidence_level": row[3],
            "confidence_color": row[4],
        }

    return None
'''

def get_excel_sources_for_answer(excel_answer_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT document_name, page_number
        FROM excel_answer_sources
        WHERE excel_answer_id = ?
    """, excel_answer_id)

    rows = cursor.fetchall()
    conn.close()

    return [
        {"file": r[0], "page": r[1]}
        for r in rows
    ]
