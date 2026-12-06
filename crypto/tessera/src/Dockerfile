FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py crypto.py ./
COPY templates ./templates
COPY static ./static

USER ctf
EXPOSE 8080
# --preload imports the app once in the master (seeding the DB and generating
# per-instance secrets) before forking workers, so workers never race on init.
CMD ["gunicorn", "--preload", "--workers", "4", "--bind", "0.0.0.0:8080", "app:app"]
