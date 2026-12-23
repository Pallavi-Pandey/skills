# Deploy on Render (free, ~5 minutes)
1. Make a free GitHub account, create a new repo, upload all files in this folder.
2. Sign in at render.com with GitHub.
3. New + > Blueprint > choose your repo > Apply. Render reads render.yaml, installs requirements and starts gunicorn.
4. Open the URL Render shows (https://todo-app-xxxx.onrender.com).
Notes: free services sleep after ~15 min idle (open the URL a minute before the demo). The free tier's disk is
temporary, so tasks reset when the service restarts; for permanent data use a hosted database (e.g. Render Postgres).
Alternative: any VM with Docker:  docker build -t todo . && docker run -p 5000:5000 todo
