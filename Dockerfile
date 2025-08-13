# Use official Python runtime as base image
FROM python:3.11-slim

# Set working directory in container
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY tag_files.py .
COPY test_ollama_connection.py .

# Create directory for output files
RUN mkdir -p /app/output

# Create directory for input files to be mounted
RUN mkdir -p /app/input

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV OLLAMA_HOST=http://host.docker.internal:11434

# Default command - can be overridden
CMD ["python", "tag_files.py", "/app/input", "--out", "/app/output/tagged_files.json", "--summary-out", "/app/output/tag_summary.json"]