
from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager, login_required, UserMixin, current_user

from database.db import get_db_connection
from rag.rag_pipe import run_rag



import os
import pandas as pd
from werkzeug.utils import secure_filename
from utils.excel_utils import parse_excel_questions
from models.users import User

from flask import session


app = Flask(__name__)
app.secret_key = "healthcare_secret_key"

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)

        
@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username FROM users_login WHERE id = ?",
        user_id
    )
    row = cursor.fetchone()
    conn.close()

    if row:
        return User(row.id, row.username)
    return None



from routes.auth_routes import register_auth_routes
register_auth_routes(app)

from routes.ask_routes import register_ask_routes
register_ask_routes(app)


from routes.excel_routes import register_excel_routes
register_excel_routes(app)

from routes.history_routes import register_history_routes
register_history_routes(app)




if __name__ == "__main__":
    app.run(debug=True)
