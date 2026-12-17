FROM python:3.12-slim
WORKDIR /service
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chmod=755 analytics ./analytics
USER 65534
CMD ["uvicorn", "analytics.app:app", "--host", "0.0.0.0", "--port", "8000"]
