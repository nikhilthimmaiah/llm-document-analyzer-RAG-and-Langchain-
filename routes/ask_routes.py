from flask import request, jsonify, render_template
from flask_login import login_required, current_user

from database.db import get_db_connection
from rag.rag_pipe import run_rag
from services.history_service import (
    get_cached_answer,
    get_sources_for_answer
)


def register_ask_routes(app):

    @app.route("/ask")
    @login_required
    def ask():
        return render_template("ask.html")


    @app.route("/api/ask", methods=["POST"])
    @login_required
    def api_ask():
        data = request.get_json()
        question_text = data.get("question")

        # 🔍 0. LOOKUP FIRST (NEW)
        cached = get_cached_answer(current_user.id, question_text)
        is_cached = cached is not None

        if is_cached:
            return jsonify({
                "status": "from_history",
                "answer": cached["answer"],
                "confidence": cached["confidence"],
                "confidence_level": cached["confidence_level"],
                "confidence_color": cached["confidence_color"],
                "sources": get_sources_for_answer(cached["answer_id"]),
                "cached": True
            })
            # 🔒 WRITE GUARD STARTS HERE
        if not is_cached:

                # ⬇️ BELOW THIS: YOUR ORIGINAL CODE (UNCHANGED)
                conn = get_db_connection()
                cursor = conn.cursor()

                # 1. Save question
                cursor.execute(
                    "INSERT INTO questions (user_id, question_text) OUTPUT INSERTED.id VALUES (?, ?)",
                    current_user.id,
                    question_text
                )
                question_id = cursor.fetchone()[0]

                # 2. Run RAG pipeline
                rag_result = run_rag(question_text)

                answer_text = rag_result["answer"]
                confidence = rag_result["confidence"]
                confidence_level = rag_result["confidence_level"]
                confidence_color = rag_result["confidence_color"]

                # 3. Save answer
                cursor.execute(
                    """
                    INSERT INTO answers (question_id, answer_text, confidence, confidence_level, confidence_color, answer_source)
                    OUTPUT INSERTED.id
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    question_id,
                    answer_text,
                    confidence,
                    confidence_level,
                    confidence_color,
                    "AI"
                )
                answer_id = cursor.fetchone()[0]

                # 4. Save answer sources
                for src in rag_result.get("sources", []):
                    cursor.execute("""
                        INSERT INTO answer_sources (answer_id, document_name, page_number, score)
                        VALUES (?, ?, ?, ?)
                    """,
                    answer_id,
                    src.get("file"),
                    src.get("page"),
                    src.get("score")
                    )

                conn.commit()
                conn.close()

                return jsonify({
                    "status": "from_rag",
                    "answer_id": answer_id,
                    "answer": answer_text,
                    "confidence": confidence,
                    "confidence_level": confidence_level,
                    "confidence_color": confidence_color,
                    "sources": rag_result.get("sources", []),
                    "cached": False
                })

    @app.route("/api/answer/update", methods=["POST"])
    @login_required
    def update_answer():
        data = request.get_json()

        answer_id = data.get("answer_id")      # original AI answer id
        updated_text = data.get("answer_text")

        conn = get_db_connection()
        cursor = conn.cursor()

        # 1️⃣ Get original answer's question_id
        cursor.execute(
            "SELECT question_id FROM answers WHERE id = ?",
            answer_id
        )
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({"error": "Original answer not found"}), 404

        question_id = row[0]

        # 2️⃣ INSERT new corrected answer (NOT UPDATE)
        cursor.execute(
            """
            INSERT INTO answers (
                question_id,
                answer_text,
                confidence,
                confidence_level,
                confidence_color,
                answer_source,
                parent_answer_id
            )
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            question_id,
            updated_text,
            100,            # 🔥 confidence = 100%
            "HIGH",
            "green",
            "USER",
            answer_id
        )

        new_answer_id = cursor.fetchone()[0]

        # 3️⃣ COPY sources from original AI answer → USER answer
        cursor.execute(
            """
            INSERT INTO answer_sources (answer_id, document_name, page_number, score)
            SELECT ?, document_name, page_number, score
            FROM answer_sources
            WHERE answer_id = ?
            """,
            new_answer_id,   # USER answer
            answer_id        # original AI answer
        )

        conn.commit()
        conn.close()

        return jsonify({
            "status": "corrected_answer_saved",
            "answer_id": new_answer_id
        })
