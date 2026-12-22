FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "gunicorn>=23,<28"
COPY app.py schema.sql ./
COPY templates/ templates/
COPY static/ static/
RUN chmod -R a+rX,go-w /srv && mkdir /data && chown 10001:10001 /data
ENV APP_DB=/data/tasks.db PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 5000
CMD ["gunicorn","--bind","0.0.0.0:5000","--workers","1","app:app"]
