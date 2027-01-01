FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir streamlit==1.45.1 "psycopg[binary]==3.3.11" pandas==2.3.3

COPY app.py .

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health')"

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
