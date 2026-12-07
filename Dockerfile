# Use the official lightweight Python 3.12 slim base image
FROM python:3.12-slim

# Prevent Python from writing .pyc files and ensure logs stream immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production

# Set the working directory inside the container
WORKDIR /app

# Copy and install Python dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the Flask application code, templates, and static assets
COPY app/ ./app/

# Create and switch to a non-root user for container security
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --no-create-home appuser \
    && chown -R appuser:appgroup /app

USER appuser

# Document that the container listens on port 5000
EXPOSE 5000

# Start the Flask app with Gunicorn WSGI server
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "app.app:app"]