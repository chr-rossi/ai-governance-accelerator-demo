FROM python:3.12.8-slim-bookworm

# non-root runtime user
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY chemprop_lite chemprop_lite
COPY config config
USER app

ENV CHEMPROP_LITE_PREDICTIONS_ENABLED=true
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "chemprop_lite.api"]
