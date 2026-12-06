FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf \
    && mkdir /data \
    && chown ctf:ctf /data

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY admin.py app.py codes.py db.py limits.py persona.py teams.txt ./
COPY static ./static

USER ctf
EXPOSE 8080
# One worker: the queue, quota and in-flight checks live in this process.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
