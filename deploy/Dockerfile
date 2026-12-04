# Web server image. Build from the project root:
#   docker build -f deploy/Dockerfile .
FROM python:3.14-slim

WORKDIR /app
RUN pip install --no-cache-dir \
    openpyxl==3.1.5 \
    starlette==1.10.0 \
    uvicorn==0.55.0 \
    websockets==17.4

COPY cards.xlsx ./
COPY src ./src

# cards.py finds cards.xlsx two folders above src/faraway/ -> /app/cards.xlsx
ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    FARAWAY_DATA=/data

# The statistics live in a volume (see docker-compose.yml), so they survive a deploy.
RUN mkdir /data && chown nobody /data

USER nobody
EXPOSE 8095
# One process only: rooms live in memory.
CMD ["python", "-m", "faraway.web", "--host", "0.0.0.0", "--port", "8095"]
