FROM python:3.12-slim

WORKDIR /app
COPY prototype/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY prototype/dengue_alerts /app/dengue_alerts

ENV DENGUE_ALERTS_DB=/data/dengue_alerts.sqlite
VOLUME ["/data"]
EXPOSE 8000
USER nobody
CMD ["uvicorn", "dengue_alerts.api:app", "--host", "0.0.0.0", "--port", "8000"]
