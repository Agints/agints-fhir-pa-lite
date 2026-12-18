FROM python:3.12-slim

WORKDIR /app
RUN useradd -u 10001 -m appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY db.py server.py ./
COPY web ./web

RUN chown -R 10001:10001 /app
USER 10001

EXPOSE 8000
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
