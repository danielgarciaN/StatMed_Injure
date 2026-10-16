FROM python:3.14-slim
WORKDIR /app
COPY requirements.lock ./requirements.lock
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt -c requirements.lock \
    && useradd --create-home appuser
COPY backend ./backend
COPY data/samples ./data/samples
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
