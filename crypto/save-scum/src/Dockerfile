FROM node:24-slim AS deps
RUN npm install -g pnpm@12.15.0
WORKDIR /app
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile --prod

FROM node:24-slim
ENV NODE_ENV=production
RUN useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY package.json server.mjs app.mjs ./
COPY lib ./lib
COPY public ./public

USER ctf
EXPOSE 8080
CMD ["node", "server.mjs"]
