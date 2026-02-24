from flask import jsonify, render_template
from flask_login import login_required, current_user

from database.db import get_db_connection
from rag.rag_pipe import run_rag


def register_history_routes(app):
    @app.route("/history")
    def history():
      return render_template("history.html")
    

    #======History Details Page =======#
    @app.route("/api/history", methods=["GET"])
    @login_required
    def get_history():
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                q.id,
                q.question_text,
                q.created_at,
                a.id AS answer_id,
                a.answer_text,
                a.confidence,
                a.confidence_level,
                a.confidence_color,
                a.answer_source
                FROM questions q
                JOIN answers a ON q.id = a.question_id
                WHERE q.user_id = ?
                ORDER BY q.created_at DESC


        """, current_user.id)

        rows = cursor.fetchall()
        history = []

        for row in rows:
            question_id, question_text, created_at, answer_id, answer_text, confidence, confidence_level, confidence_color, answer_source = row

            cursor.execute("""
                SELECT document_name, page_number
                FROM answer_sources
                WHERE answer_id = ?
            """, answer_id)

            sources = [
                {"file": s[0], "page": s[1]}
                for s in cursor.fetchall()
            ]

            history.append({
                "question": question_text,
                "answer": answer_text,
                "confidence": confidence,
                "confidence_level": confidence_level,   # ✅ from DB
                "confidence_color": confidence_color,   # ✅ from DB
                "source": answer_source,
                
                "created_at": created_at.strftime("%Y-%m-%d %H:%M"),
                "sources": sources
            })

        conn.close()
        return jsonify(history)
    

    @app.route("/api/user/documents", methods=["GET"])
    @login_required
    def get_user_documents():
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT file_name
            FROM documents
            WHERE user_id = ?
            ORDER BY uploaded_at DESC
        """, current_user.id)

        docs = [row[0] for row in cursor.fetchall()]
        conn.close()

        return jsonify(docs)
    

