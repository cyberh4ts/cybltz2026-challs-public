FROM python:3.14-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd -r -u 10001 ctf \
    && mkdir -p /var/lib/port-authority/jobs \
    && chown -R ctf:ctf /app /var/lib/port-authority
COPY --chown=ctf:ctf app.py wsgi_runtime.py upstream_runtime.py .

EXPOSE 9000
USER ctf
CMD ["python", "app.py"]
