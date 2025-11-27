# Base image: Ubuntu 24.04 (Noble Numbat)
FROM ubuntu:24.04

# Prevent interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on \
    PIP_DEFAULT_TIMEOUT=100

# Update and install system dependencies
# - python3, pip, venv: Core python
# - tesseract-ocr: For OCR tasks
# - unixodbc-dev, libpq-dev: Database drivers (MSSQL, Postgres)
# - libgl1: For OpenCV
# - wget, curl, gnupg, ca-certificates: For downloading external repos (Chrome, MSSQL)
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-venv \
    python3-dev \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-spa \
    unixodbc \
    unixodbc-dev \
    libpq-dev \
    libgl1 \
    wget \
    curl \
    gnupg \
    ca-certificates \
    unzip \
    && rm -rf /var/lib/apt/lists/*

# Install Google Chrome (Stable)
RUN wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add - \
    && echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google.list \
    && apt-get update && apt-get install -y google-chrome-stable \
    && rm -rf /var/lib/apt/lists/*

# Install Microsoft ODBC Driver for SQL Server (for django-mssql-backend / pyodbc)
# Ubuntu 24.04 might not have a specific entry yet in MS repo, but 22.04 usually works or we check for noble.
# As of late 2024/2025, check if noble exists. If not, fallback to jammy (22.04) which is often compatible.
# We will try to use the generic approach or 'noble' if available.
# Create a virtual environment
# It is recommended to use a venv even in Docker on newer Ubuntu versions to avoid PEP 668 issues
ENV VIRTUAL_ENV=/opt/venv
RUN python3 -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Set working directory
WORKDIR /app

# Copy requirements first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Copy the rest of the application
COPY . .
RUN python manage.py collectstatic --noinput
# Expose port 8000
EXPOSE 8000

# Command to run the application using Gunicorn
# Adjust the module name 'ProyectoSIMS.wsgi' if your project name is different
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "ProyectoSIMS.wsgi:application"]
