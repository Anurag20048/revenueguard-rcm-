FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 rcm && mkdir /data && chown rcm:rcm /data
COPY . .
USER rcm
ENV RCM_DB=/data/rcm.db
EXPOSE 8000
CMD ["python","-m","uvicorn","rcm_v2:app","--host","0.0.0.0","--port","8000"]
