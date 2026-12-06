FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY app.py answers.json ./
COPY static ./static
COPY flag.txt /flag.txt

USER ctf
EXPOSE 8080
CMD ["python", "app.py"]
