from flask import Flask, render_template_string
import os, socket

app = Flask(__name__)


@app.get("/")
def index():
    return render_template_string(
        """<title>Hello • MiniCloud</title><body style="font:20px system-ui;background:#092c36;color:white;padding:12%">
    <div style="color:#64e0bb">MINICLOUD / WEB APP</div><h1>{{message}}</h1>
    Served by instance <b style="color:#64e0bb">{{host}}</b><p>Refresh to see the next replica.</p>""",
        message=os.getenv("APP_MESSAGE", "Hello from MiniCloud"),
        host=socket.gethostname(),
    )
