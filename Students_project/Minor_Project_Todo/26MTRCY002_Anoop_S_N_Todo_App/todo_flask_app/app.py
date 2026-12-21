from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path


# --------------------------------------------------
# Flask application setup
# --------------------------------------------------

app = Flask(__name__)

# Secret key is required by Flask-Login and sessions.
# For production, store this in an environment variable.
app.config["SECRET_KEY"] = "change-this-secret-key"

# Store SQLite database inside Flask's instance folder.
BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)

app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"sqlite:///{INSTANCE_DIR / 'todo.db'}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# --------------------------------------------------
# Initialize extensions
# --------------------------------------------------

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access your dashboard."


# --------------------------------------------------
# Database models
# --------------------------------------------------

class User(UserMixin, db.Model):
    """
    Represents a registered user.
    """

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    # One user can have many tasks.
    tasks = db.relationship(
        "Task",
        backref="owner",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def set_password(self, password):
        """
        Securely hash the user's password.
        """
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """
        Check a password against the stored hash.
        """
        return check_password_hash(
            self.password_hash,
            password
        )


class Task(db.Model):
    """
    Represents a to-do task.
    """

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(
        db.String(200),
        nullable=False
    )

    completed = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    # Connect every task to the user who owns it.
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )


# --------------------------------------------------
# Flask-Login user loader
# --------------------------------------------------

@login_manager.user_loader
def load_user(user_id):
    """
    Flask-Login uses this function to load the
    currently logged-in user.
    """

    return db.session.get(User, int(user_id))


# --------------------------------------------------
# Create database tables
# --------------------------------------------------

with app.app_context():
    db.create_all()


# --------------------------------------------------
# Home page
# --------------------------------------------------

@app.route("/")
def index():
    """
    Redirect users to the appropriate page.
    """

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# --------------------------------------------------
# Register
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Basic validation
        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("register.html")

        if len(username) < 3:
            flash("Username must contain at least 3 characters.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        # Check whether username already exists
        existing_user = db.session.scalar(
            db.select(User).where(User.username == username)
        )

        if existing_user:
            flash("That username is already registered.", "error")
            return render_template("register.html")

        # Create user
        user = User(username=username)
        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash("Registration successful. Please log in.", "success")

        return redirect(url_for("login"))

    return render_template("register.html")


# --------------------------------------------------
# Login
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.session.scalar(
            db.select(User).where(User.username == username)
        )

        if user and user.check_password(password):

            login_user(user)

            # If the user was redirected to login from
            # a protected page, send them back there.
            next_page = request.args.get("next")

            if next_page and next_page.startswith("/"):
                return redirect(next_page)

            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


# --------------------------------------------------
# Logout
# --------------------------------------------------

@app.route("/logout")
@login_required
def logout():

    logout_user()

    flash("You have been logged out.", "success")

    return redirect(url_for("login"))


# --------------------------------------------------
# Dashboard
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    # IMPORTANT:
    # Only retrieve tasks belonging to the logged-in user.
    tasks = db.session.scalars(
        db.select(Task)
        .where(Task.user_id == current_user.id)
        .order_by(Task.id.desc())
    ).all()

    return render_template(
        "dashboard.html",
        tasks=tasks
    )


# --------------------------------------------------
# Add task
# --------------------------------------------------

@app.route("/task/add", methods=["POST"])
@login_required
def add_task():

    title = request.form.get("title", "").strip()

    if not title:
        flash("Task title cannot be empty.", "error")
        return redirect(url_for("dashboard"))

    if len(title) > 200:
        flash("Task title cannot exceed 200 characters.", "error")
        return redirect(url_for("dashboard"))

    task = Task(
        title=title,
        user_id=current_user.id
    )

    db.session.add(task)
    db.session.commit()

    flash("Task added.", "success")

    return redirect(url_for("dashboard"))

# --------------------------------------------------
# Edit task
# --------------------------------------------------

@app.route("/task/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):

    task = db.session.get(Task, task_id)

    # Make sure the task exists and belongs to the
    # currently logged-in user.
    if task is None or task.user_id != current_user.id:
        flash("Task not found.", "error")
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()

        if not title:
            flash("Task title cannot be empty.", "error")
            return render_template(
                "edit_task.html",
                task=task
            )

        if len(title) > 200:
            flash("Task title cannot exceed 200 characters.", "error")
            return render_template(
                "edit_task.html",
                task=task
            )

        # Update the task
        task.title = title

        db.session.commit()

        flash("Task updated successfully.", "success")

        return redirect(url_for("dashboard"))

    return render_template(
        "edit_task.html",
        task=task
    )


# --------------------------------------------------
# Toggle task
# --------------------------------------------------

@app.route("/task/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id):

    task = db.session.get(Task, task_id)

    # Do not allow access to another user's task.
    if task is None or task.user_id != current_user.id:
        flash("Task not found.", "error")
        return redirect(url_for("dashboard"))

    task.completed = not task.completed

    db.session.commit()

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# Delete task
# --------------------------------------------------

@app.route("/task/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):

    task = db.session.get(Task, task_id)

    # Do not allow access to another user's task.
    if task is None or task.user_id != current_user.id:
        flash("Task not found.", "error")
        return redirect(url_for("dashboard"))

    db.session.delete(task)
    db.session.commit()

    flash("Task deleted.", "success")

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# Run application
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)