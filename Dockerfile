FROM python:3.12-slim

# Tesseract (OCR français et arabe) et Poppler (conversion des pages en images)
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY ledgerlens ./ledgerlens
RUN pip install --no-cache-dir ".[postgres]"

RUN useradd --create-home app
USER app
EXPOSE 8000
CMD ["uvicorn", "ledgerlens.interfaces.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
