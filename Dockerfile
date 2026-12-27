FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1
RUN useradd --create-home app
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app backend/app ./app
COPY data /app/data
COPY --from=web /web/dist /app/web/dist
RUN chown app /app
USER app
# Genie calls this same server's /mcp, so its URL follows the port.
CMD ["sh", "-c", "export PORT=${PORT:-8000}; export MCP_URL=http://127.0.0.1:$PORT/mcp; export PUBLIC_URL=${PUBLIC_URL:-${RENDER_EXTERNAL_URL:-http://localhost:$PORT}}; exec uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
