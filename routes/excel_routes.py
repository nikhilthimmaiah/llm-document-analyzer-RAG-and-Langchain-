from flask import request, jsonify, render_template
from flask_login import login_required, current_user
from flask import request, redirect, flash, url_for


from database.db import get_db_connection
from werkzeug.utils import secure_filename
from utils.excel_utils import parse_excel_questions
from models.users import User
from rag.rag_pipe import run_rag

import os
import pandas as pd
from services.history_service import (
    get_cached_excel_answer,
    get_excel_sources_for_answer,
    derive_confidence_meta
)


def register_excel_routes(app):

    # =========================
    # UPLOAD UI
    # =========================
    @app.route("/upload")
    @login_required
    def upload():
        return render_template("upload.html")


    # =========================
    # API: UPLOAD EXCEL (AJAX)
    # =========================
    UPLOAD_FOLDER_EXCEL = "uploads"
    os.makedirs(UPLOAD_FOLDER_EXCEL, exist_ok=True)

    @app.route("/api/upload-excel", methods=["POST"])
    def upload_excel():
        if "file" not in request.files:
            return jsonify({"error": "No file uploaded"}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"error": "Empty filename"}), 400

        file_path = os.path.join(UPLOAD_FOLDER_EXCEL, file.filename)
        file.save(file_path)

        df = pd.read_excel(file_path)

        if "question" not in df.columns:
            return jsonify({"error": "Excel must contain 'question' column"}), 400

        questions = (
            df["question"]
            .dropna()
            .astype(str)
            .tolist()
        )

        return jsonify({
            "status": "ok",
            "filename": file.filename,
            "total_questions": len(questions),
            "questions": questions
        })


    # =========================
    # UPLOAD FILES (PDF + EXCEL)
    # =========================
    UPLOAD_FOLDER = "data"
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    @app.route("/upload", methods=["POST"])
    @login_required
    def upload_files():
        pdf_files = request.files.getlist("pdf_file")
        excel_files = request.files.getlist("excel_file")

        if not pdf_files and not excel_files:
            flash("No files selected", "error")
            return redirect("/upload")

        conn = get_db_connection()
        cursor = conn.cursor()

        # ===== PDF FILES =====
        for pdf in pdf_files:
            if pdf and pdf.filename:
                filename = secure_filename(pdf.filename)
                pdf.save(os.path.join("data", filename))

                cursor.execute(
                    """
                    IF NOT EXISTS (
                        SELECT 1 FROM documents
                        WHERE user_id = ? AND file_name = ?
                    )
                    INSERT INTO documents (user_id, file_name)
                    VALUES (?, ?)
                    """,
                    current_user.id,
                    filename,
                    current_user.id,
                    filename
                )

        # ===== EXCEL FILES =====
        cursor.execute("""
            UPDATE excel_files
            SET is_active = 0
            WHERE user_id = ?
        """, current_user.id)

        for excel in excel_files:
            if excel and excel.filename:
                filename = secure_filename(excel.filename)
                excel.save(os.path.join("data", filename))

                cursor.execute(
                    """
                    IF EXISTS (
                        SELECT 1 FROM excel_files
                        WHERE user_id = ? AND filename = ?
                    )
                    BEGIN
                        UPDATE excel_files
                        SET is_active = 1
                        WHERE user_id = ? AND filename = ?
                    END
                    ELSE
                    BEGIN
                        INSERT INTO excel_files (user_id, filename, is_active)
                        VALUES (?, ?, 1)
                    END
                    """,
                    current_user.id, filename,
                    current_user.id, filename,
                    current_user.id, filename
                )

        conn.commit()
        conn.close()

        flash("Files uploaded successfully", "success")
        return redirect("/upload")

    @app.route("/excel-qa")
    def excel_qa():
        return render_template("excel_qa.html")
    

    @app.route("/api/user/excel-files", methods=["GET"])
    @login_required
    def get_user_excel_files_history():
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT filename
            FROM excel_files
            WHERE user_id = ?
            ORDER BY uploaded_at DESC
        """, current_user.id)

        files = [row[0] for row in cursor.fetchall()]
        conn.close()

        return jsonify(files)
    

    @app.route("/history/excel")
    @login_required
    def excel_history_page():
        return render_template("history_excel.html")
    
    # ====== Excel History Details Page ======= #


    @app.route("/api/history/excel", methods=["GET"])
    @login_required
    def get_excel_history():
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                q.id AS question_id,
                q.question_text,
                q.created_at,
                a.id AS answer_id,
                a.answer_text,
                a.confidence,
                a.answer_source
            FROM excel_files f
            JOIN excel_questions q ON f.id = q.excel_file_id
            JOIN excel_answers a ON q.id = a.excel_question_id
            WHERE f.user_id = ?
            AND a.status IN ('saved', 'edited')
            ORDER BY q.created_at DESC
        """, current_user.id)

        rows = cursor.fetchall()
        history = []

        for row in rows:
            (
                question_id,
                question_text,
                created_at,
                answer_id,
                answer_text,
                confidence,
                answer_source
            ) = row

            cursor.execute("""
                SELECT document_name, page_number
                FROM excel_answer_sources
                WHERE excel_answer_id = ?
            """, answer_id)

            sources = [
                {"file": s[0], "page": s[1]}
                for s in cursor.fetchall()
            ]

            level, color = derive_confidence_meta(confidence)

            history.append({
            "question": question_text,
            "answer": answer_text,
            "confidence": confidence,
            "confidence_level": level,        # ✅ derived
            "confidence_color": color,        # ✅ derived
            "source": answer_source,
            "created_at": created_at.isoformat(),
            "sources": sources
        })

        conn.close()
        return jsonify(history)
    

    #======Excel Debug Endpoint( temporary fix)=======#
    @app.route("/api/excel/debug", methods=["GET"])
    @login_required
    def excel_debug():
        files = os.listdir("data")
        return jsonify(files)
        

    #======Excel Answer Update Endpoint =======#

    @app.route("/api/excel/update", methods=["POST"])
    @login_required
    def update_excel_answer():
        data = request.get_json()

        excel_question_id = data.get("excel_question_id")
        updated_text = data.get("answer")

        if not excel_question_id or not updated_text:
            return jsonify({"error": "Missing data"}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # 1️⃣ Get latest AI answer for this question
        cursor.execute("""
            SELECT TOP 1 id
            FROM excel_answers
            WHERE excel_question_id = ?
            AND answer_source = 'AI'
            ORDER BY updated_at DESC
        """, excel_question_id)

        row = cursor.fetchone()
        if not row:
            conn.close()
            return jsonify({"error": "AI answer not found"}), 404

        ai_answer_id = row[0]

        # 2️⃣ Insert USER edited answer
        cursor.execute("""
            INSERT INTO excel_answers (
                excel_question_id,
                answer_text,
                confidence,
                status,
                answer_source,
                updated_at
            )
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, GETDATE())
        """,
            excel_question_id,
            updated_text,
            100,
            "edited",
            "USER"
        )

        new_answer_id = cursor.fetchone()[0]

        # 3️⃣ COPY sources from AI answer
        cursor.execute("""
            INSERT INTO excel_answer_sources (
                excel_answer_id,
                document_name,
                page_number
            )
            SELECT ?, document_name, page_number
            FROM excel_answer_sources
            WHERE excel_answer_id = ?
        """,
            new_answer_id,
            ai_answer_id
        )

        conn.commit()
        conn.close()

        return jsonify({"status": "corrected_saved"})
    

    #====saving excel into databsase====#
    from flask_login import current_user
    @app.route("/api/excel/save", methods=["POST"])
    @login_required
    def excel_save():
        data = request.get_json()
        print(">>> SAVE API HIT <<<")
        print("PAYLOAD:", data)
        question_text = data.get("question")

        cached = get_cached_excel_answer(current_user.id, question_text)
        if cached:
            print("⚠️ Cached answer detected (DB) — skipping save")
            return jsonify({"status": "skipped"})
        

        excel_file = data.get("excel_file")
        question_text = data.get("question")
        answer_text = data.get("answer")
        confidence = data.get("confidence")
        
        sources = data.get("sources", [])

        conn = get_db_connection()
        cursor = conn.cursor()
        # 1️⃣ Ensure excel file exists
        cursor.execute(
            """
            SELECT id FROM excel_files
            WHERE user_id = ? AND filename = ?
            """,
            current_user.id,
            excel_file
        )
        row = cursor.fetchone()

        if row:
            excel_file_id = row[0]
        else:
            cursor.execute(
                """
                INSERT INTO excel_files (user_id, filename)
                OUTPUT INSERTED.id
                VALUES (?, ?)
                """,
                current_user.id,
                excel_file
            )
            excel_file_id = cursor.fetchone()[0]
        # 2️⃣ Insert question
        cursor.execute(
            """
            INSERT INTO excel_questions (excel_file_id, question_text)
            OUTPUT INSERTED.id
            VALUES (?, ?)
            """,
            excel_file_id,
            question_text
        )
        excel_question_id = cursor.fetchone()[0]
        # 3️⃣ Insert answer
        cursor.execute(
            """
            INSERT INTO excel_answers (excel_question_id, answer_text, confidence,  status , answer_source , parent_answer_id)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            excel_question_id,
            answer_text,
            confidence,
            
            
            "saved",
            "AI",  # answer_source
            None  # parent_answer_id
        )
        excel_answer_id = cursor.fetchone()[0]
        # 4️⃣ Insert sources
        for src in sources:
            cursor.execute(
                """
                INSERT INTO excel_answer_sources
                (excel_answer_id, document_name, page_number)
                VALUES (?, ?, ?)
                """,
                excel_answer_id,
                src.get("file"),
                src.get("page")
            )
        conn.commit()
        conn.close()
        return jsonify({
            "status": "saved",
            "excel_answer_id": excel_answer_id,
            "excel_question_id": excel_question_id
    
        })
    

    #======correction in getting user specific excel files(wed) =======#
    @app.route("/api/excel/files", methods=["GET"])
    @login_required
    def get_user_excel_files():
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT filename
            FROM excel_files
            WHERE user_id = ? AND is_active = 1
            ORDER BY uploaded_at DESC
        """, current_user.id)

        files = [row[0] for row in cursor.fetchall()]
        conn.close()

        return jsonify(files)
    
    #===this is a new route added to process excel questions===#
    
    @app.route("/api/excel/process", methods=["POST"])
    @login_required
    def excel_process():
        data = request.get_json()
        filename = data.get("file")

        if not filename:
            return jsonify({"error": "No file provided"}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # ✅ Check ownership
        cursor.execute(
            """
            SELECT id FROM excel_files
            WHERE user_id = ? AND filename = ? AND is_active = 1
            """,
            current_user.id,
            filename
        )
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({"error": "Unauthorized or file not found"}), 403

        # Safe to proceed
        file_path = os.path.join("data", filename)

        if not os.path.exists(file_path):
            conn.close()
            return jsonify({"error": "File missing on server"}), 404

        questions = parse_excel_questions(file_path)

        results = []
        for q in questions:
            cached = get_cached_excel_answer(current_user.id, q)
            if cached:
                results.append({
                "question": q,
                "answer": cached["answer"],
                "confidence": cached["confidence"],
                "confidence_level": cached["confidence_level"],
                "confidence_color": cached["confidence_color"],
                "sources": get_excel_sources_for_answer(cached["excel_answer_id"]),
                "cached": True
            })
            else:

                rag_result = run_rag(q)
                results.append({

                    "question": q,
                    "answer": rag_result.get("answer"),
                    "confidence": rag_result.get("confidence"),
                    "sources": rag_result.get("sources", [])
                })

        conn.close()

        return jsonify({
            "status": "ok",
            "results": results,
            "cached": False
        })




                

