Simple To-Do | Python 3.12, Flask and SQLite

Extract the ZIP and open Terminal inside the SimpleTodo folder.
On macOS, run these commands in order.

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py

Open http://127.0.0.1:5052/ in your browser.
Add a task, mark it Done, use Undo to reopen it, or Delete to remove it permanently.
Stop the server with Control+C. To run again, activate the same environment
and run python app.py. The app creates tasks.db next to app.py on first use.
No login, Docker, sample data, or separate database setup is needed.
Keep the app local. It is a single shared list for personal use.
