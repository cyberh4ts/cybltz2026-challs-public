FROM node:24-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:24-slim

ENV NODE_ENV=production \
    HOME=/tmp/wrangler/home \
    XDG_CONFIG_HOME=/tmp/wrangler/config \
    XDG_CACHE_HOME=/tmp/wrangler/cache \
    WRANGLER_SEND_METRICS=false \
    WRANGLER_WRITE_LOGS=false \
    WRANGLER_LOG_PATH=/tmp/wrangler/logs \
    MINIFLARE_REGISTRY_PATH=/tmp/wrangler/registry
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY package.json package-lock.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY flag.txt /flag.txt

USER ctf
EXPOSE 8080
CMD ["sh", "-c", "FLAG=\"${FLAG:-$(cat /flag.txt)}\" exec npm run start"]
