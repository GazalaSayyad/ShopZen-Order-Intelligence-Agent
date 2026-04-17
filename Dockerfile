# ============================================================
# Dockerfile — E-Commerce Order Intelligence Agent Team
# Mirrors the pattern from the Google ADK GKE codelab.
# ============================================================

# Slim Python 3.13 base image
FROM python:3.13-slim

# Set working directory inside the container
WORKDIR /app

# Create a non-root user (security best practice)
RUN adduser --disabled-password --gecos "" appuser

# Install dependencies first — leverages Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all application source code
COPY . .

# Create the directory where ticket reports will be written at runtime
RUN mkdir -p ticket_reports

# Transfer ownership to the non-root user so the app can write files
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Ensure local binaries are on PATH
ENV PATH="/home/appuser/.local/bin:$PATH"

# Start the Uvicorn server — PORT is injected by Kubernetes via env var
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port $PORT"]
