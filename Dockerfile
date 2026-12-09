FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV RCM_DB=/data/rcm.db
RUN mkdir /data && useradd -m appuser && chown appuser /data
USER appuser
CMD ["python","-m","uvicorn","enterprise:app","--host","0.0.0.0","--port","8000"]
