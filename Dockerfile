FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PRESENZA_DATA=/app/data
WORKDIR /app
ARG VISION=off
COPY requirements*.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt 'psycopg[binary]>=3.2,<4' && \
    if [ "$VISION" = on ]; then python -m pip install --no-cache-dir -r requirements-vision.txt; fi
RUN useradd --uid 10001 --create-home app && mkdir data models && chown app:app data models
COPY backend backend
COPY frontend frontend
COPY database database
COPY ai_engine ai_engine
COPY scripts scripts
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "from urllib.request import urlopen; import os; urlopen(__import__('urllib.request').request.Request('http://127.0.0.1:8000/health',headers={'Host':os.getenv('PRESENZA_ORIGIN','http://127.0.0.1:8000').split('//')[1]}),timeout=3)"
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
