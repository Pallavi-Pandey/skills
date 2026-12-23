"""Create the upload archive without private databases or development files."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
files = [
    "app.py",
    "schema.sql",
    "requirements.txt",
    "templates/index.html",
    "templates/error.html",
    "static/style.css",
]
if __name__ == "__main__":
    with ZipFile(root / "TaskFlow-MiniCloud.zip", "w", ZIP_DEFLATED) as z:
        for f in files:
            z.write(root / f, f)
