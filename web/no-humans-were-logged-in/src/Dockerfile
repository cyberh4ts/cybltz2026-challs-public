FROM node:24-slim

ENV NODE_ENV=production
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY main.mjs server.mjs data.mjs pages.mjs ./

USER ctf
EXPOSE 8080
CMD ["node", "main.mjs"]
