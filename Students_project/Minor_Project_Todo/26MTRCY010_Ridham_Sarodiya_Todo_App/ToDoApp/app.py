from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
import os
import re
import time

app = Flask(__name__)

# --------------------------------------------------
# APP CONFIGURATION
# --------------------------------------------------

app.config["SECRET_KEY"] = os.environ.get("TODO_SECRET_KEY") or os.urandom(32)

database_path = os.path.join(app.root_path, "credentials.db")

app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + database_path.replace("\\", "/")
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# --------------------------------------------------
# LOGIN MANAGER
# --------------------------------------------------

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# --------------------------------------------------
# LOGIN COOLDOWN
# --------------------------------------------------

logout_times = {}
LOGIN_COOLDOWN = 10


# --------------------------------------------------
# USER MODEL
# --------------------------------------------------

class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(255),
        nullable=False
    )

    todos = db.relationship(
        "Todo",
        backref="owner",
        lazy=True,
        cascade="all, delete-orphan"
    )


# --------------------------------------------------
# TODO MODEL
# --------------------------------------------------

class Todo(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    title = db.Column(
        db.String(200),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=True
    )

    completed = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )


# --------------------------------------------------
# LOAD USER
# --------------------------------------------------

@login_manager.user_loader
def load_user(user_id):

    return db.session.get(
        User,
        int(user_id)
    )


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.route("/")
def home():

    return render_template("home.html")


# --------------------------------------------------
# REGISTER
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]

        # Password validation
        password_pattern = (
            r"^(?=.*[a-z])"
            r"(?=.*[A-Z])"
            r"(?=.*\d)"
            r"(?=.*[^A-Za-z0-9])"
            r"[^\s]{8,16}$"
        )

        if not re.match(password_pattern, password):

            error_message = (
                "Password must be 8-16 characters and contain "
                "one lowercase letter, one uppercase letter, "
                "one number, one special character, and no spaces."
            )

            return render_template(
                "register.html",
                error_message=error_message
            )

        # Check username
        existing_username = User.query.filter_by(
            username=username
        ).first()

        if existing_username:

            return render_template(
                "register.html",
                error_message="Username already exists."
            )

        # Check email
        existing_email = User.query.filter_by(
            email=email
        ).first()

        if existing_email:

            return render_template(
                "register.html",
                error_message="Email already exists."
            )

        # Hash password
        hashed_password = generate_password_hash(
            password
        )

        new_user = User(
            username=username,
            email=email,
            password=hashed_password
        )

        db.session.add(new_user)
        db.session.commit()

        return render_template(
            "register.html",
            registration_success=True
        )

    return render_template("register.html")


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        # Check logout cooldown
        if username in logout_times:

            elapsed_time = time.time() - logout_times[username]

            if elapsed_time < LOGIN_COOLDOWN:

                remaining_time = int(
                    LOGIN_COOLDOWN - elapsed_time
                ) + 1

                error_message = (
                    f"Please wait {remaining_time} seconds "
                    "before logging in again."
                )

                return render_template(
                    "login.html",
                    error_message=error_message,
                    cooldown_remaining=remaining_time
                )

            else:

                del logout_times[username]

        # Find user
        user = User.query.filter_by(
            username=username
        ).first()

        # Check credentials
        if user and check_password_hash(
            user.password,
            password
        ):

            login_user(user)

            return redirect(
                url_for("dashboard")
            )

        error_message = "Invalid username or password."

        return render_template(
            "login.html",
            error_message=error_message
        )

    return render_template("login.html")


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    todos = Todo.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Todo.id.desc()
    ).all()

    return render_template(
        "dashboard.html",
        todos=todos
    )


# --------------------------------------------------
# ADD TODO
# --------------------------------------------------

@app.route("/todo/add", methods=["POST"])
@login_required
def add_todo():

    title = request.form["title"].strip()

    description = request.form["description"].strip()

    if not title:

        todos = Todo.query.filter_by(
            user_id=current_user.id
        ).order_by(
            Todo.id.desc()
        ).all()

        return render_template(
            "dashboard.html",
            todos=todos,
            error_message="Task title cannot be empty."
        )

    new_todo = Todo(
        title=title,
        description=description,
        completed=False,
        user_id=current_user.id
    )

    db.session.add(new_todo)

    db.session.commit()

    return redirect(
        url_for("dashboard")
    )


# --------------------------------------------------
# COMPLETE / UNCOMPLETE TODO
# --------------------------------------------------

@app.route("/todo/toggle/<int:todo_id>", methods=["POST"])
@login_required
def toggle_todo(todo_id):

    todo = Todo.query.filter_by(
        id=todo_id,
        user_id=current_user.id
    ).first_or_404()

    todo.completed = not todo.completed

    db.session.commit()

    return redirect(
        url_for("dashboard")
    )


# --------------------------------------------------
# EDIT TODO
# --------------------------------------------------

@app.route("/todo/edit/<int:todo_id>", methods=["GET", "POST"])
@login_required
def edit_todo(todo_id):

    todo = Todo.query.filter_by(
        id=todo_id,
        user_id=current_user.id
    ).first_or_404()

    if request.method == "POST":

        title = request.form["title"].strip()

        description = request.form["description"].strip()

        if not title:

            return render_template(
                "edit_todo.html",
                todo=todo,
                error_message="Task title cannot be empty."
            )

        todo.title = title

        todo.description = description

        db.session.commit()

        return redirect(
            url_for("dashboard")
        )

    return render_template(
        "edit_todo.html",
        todo=todo
    )


# --------------------------------------------------
# DELETE TODO
# --------------------------------------------------

@app.route("/todo/delete/<int:todo_id>", methods=["POST"])
@login_required
def delete_todo(todo_id):

    todo = Todo.query.filter_by(
        id=todo_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(todo)

    db.session.commit()

    return redirect(
        url_for("dashboard")
    )


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.route("/logout")
@login_required
def logout():

    logout_times[current_user.username] = time.time()

    logout_user()

    return redirect(
        url_for("login")
    )


# --------------------------------------------------
# CREATE DATABASE TABLES
# --------------------------------------------------

with app.app_context():

    db.create_all()


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(host="127.0.0.1", debug=False)