FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py doors.py timelock.py ./
COPY static ./static

USER ctf
EXPOSE 5000
CMD ["python", "app.py"]
