# LLM Metrics Exporter Dockerfile
# Author: Deepak Soni
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir \
    prometheus-client==0.19.0 \
    requests==2.31.0

# Copy exporter script
COPY llm_exporter.py /app/

# Expose metrics port
EXPOSE 9101

# Run exporter
CMD ["python", "-u", "llm_exporter.py"]
