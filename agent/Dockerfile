FROM python:3.13-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY mcp_server ./mcp_server
COPY agent ./agent
COPY evaluations ./evaluations
COPY data ./data

CMD ["python", "evaluations/run_evals.py", "--limit", "40"]
