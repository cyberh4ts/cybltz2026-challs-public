FROM node:24-slim

ENV NODE_ENV=production
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ctf \
    && mkdir -p /var/lib/port-authority/uploads \
    && chown -R ctf:ctf /var/lib/port-authority

WORKDIR /app
COPY main.mjs server.mjs ./

USER ctf
EXPOSE 8080
CMD ["node", "main.mjs"]
