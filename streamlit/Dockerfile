FROM python:3.11-slim

# Install system libs needed by PyMuPDF + Streamlit rendering
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libglib2.0-0 \
    libgl1 \
    libxrender1 \
    libxext6 \
    libx11-6 \
    libfreetype6 \
    libjpeg62-turbo \
 && rm -rf /var/lib/apt/lists/*

ENV PIP_DEFAULT_TIMEOUT=600 \
    PIP_RETRIES=20 \
    PIP_PROGRESS_BAR=off

WORKDIR /app

RUN pip install --prefer-binary "mysql-connector-python==9.0.0"


COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py
COPY .streamlit /app/.streamlit

CMD ["streamlit", "run", "app.py", "--server.port", "8501", "--server.address", "0.0.0.0"]
