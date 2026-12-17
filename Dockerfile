# One image for a simple deployment: builds the web app and serves it from the API.
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.14-slim
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./
COPY --from=web /web/dist ./static
ENV MEDFLOW_STATIC_DIR=/srv/static
RUN useradd --system medflow
USER medflow
EXPOSE 8000
CMD ["python", "start.py"]
