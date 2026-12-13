FROM python:3.13-slim
RUN pip install --no-cache-dir "psycopg[binary]>=3.2,<3.3" "psycopg-pool>=3.2,<3.3" \
 && useradd --uid 10001 --system --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
# Feature-Sliced Design layers: app, pages, widgets, features, entities, shared
COPY src/ .
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8000
CMD ["python", "-m", "app.main"]
