import os
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secure-production-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///todo_advanced.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    tasks = db.relationship('Task', backref='owner', lazy=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), default='General')
    priority = db.Column(db.String(20), default='Medium') # Low, Medium, High
    start_time = db.Column(db.DateTime, nullable=True)
    due_date = db.Column(db.DateTime, nullable=True)
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Auth Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password.', 'danger')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Username already exists.', 'warning')
            return redirect(url_for('register'))
            
        hashed_password = generate_password_hash(password, method='scrypt')
        new_user = User(username=username, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Account created successfully! Please log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# Dashboard & Task CRUD Routes
@app.route('/')
@login_required
def index():
    status_filter = request.args.get('status')
    priority_filter = request.args.get('priority')
    search_query = request.args.get('search')

    query = Task.query.filter_by(user_id=current_user.id)

    if status_filter == 'completed':
        query = query.filter_by(completed=True)
    elif status_filter == 'pending':
        query = query.filter_by(completed=False)

    if priority_filter in ['Low', 'Medium', 'High']:
        query = query.filter_by(priority=priority_filter)

    if search_query:
        query = query.filter(Task.title.ilike(f'%{search_query}%'))

    tasks = query.order_by(Task.start_time.asc().nulls_last(), Task.due_date.asc().nulls_last()).all()

    # Dashboard Statistics
    all_user_tasks = Task.query.filter_by(user_id=current_user.id).all()
    stats = {
        'total': len(all_user_tasks),
        'completed': sum(1 for t in all_user_tasks if t.completed),
        'pending': sum(1 for t in all_user_tasks if not t.completed),
        'high_priority': sum(1 for t in all_user_tasks if t.priority == 'High' and not t.completed)
    }

    return render_template('index.html', tasks=tasks, stats=stats)

@app.route('/add', methods=['POST'])
@login_required
def add_task():
    title = request.form.get('title')
    category = request.form.get('category', 'General')
    priority = request.form.get('priority', 'Medium')
    start_time_str = request.form.get('start_time')
    due_date_str = request.form.get('due_date')

    start_time = datetime.strptime(start_time_str, '%Y-%m-%dT%H:%M') if start_time_str else None
    due_date = datetime.strptime(due_date_str, '%Y-%m-%dT%H:%M') if due_date_str else None

    if title:
        new_task = Task(
            title=title,
            category=category,
            priority=priority,
            start_time=start_time,
            due_date=due_date,
            user_id=current_user.id
        )
        db.session.add(new_task)
        db.session.commit()
        flash('Task created successfully!', 'success')
    return redirect(url_for('index'))

@app.route('/toggle/<int:task_id>')
@login_required
def toggle_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id == current_user.id:
        task.completed = not task.completed
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/delete/<int:task_id>')
@login_required
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id == current_user.id:
        db.session.delete(task)
        db.session.commit()
        flash('Task deleted.', 'info')
    return redirect(url_for('index'))

# JSON REST API Endpoint
@app.route('/api/tasks', methods=['GET'])
@login_required
def get_tasks_api():
    tasks = Task.query.filter_by(user_id=current_user.id).all()
    tasks_data = [{
        'id': t.id,
        'title': t.title,
        'category': t.category,
        'priority': t.priority,
        'start_time': t.start_time.isoformat() if t.start_time else None,
        'due_date': t.due_date.isoformat() if t.due_date else None,
        'completed': t.completed
    } for t in tasks]
    return jsonify({'user': current_user.username, 'tasks': tasks_data})

# Initialize DB with fresh schema file todo_advanced.db
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)