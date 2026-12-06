# tessera-docs

Public docs for Tessera, built with [VitePress](https://vitepress.dev). Pages are Markdown in `docs/`. The built site is served at the edge by a Cloudflare Worker that reads it from a private B2 bucket.

This repo moved here from GitHub, so PR numbers like (#12) in older commit messages refer to the old repo.

## Write

```sh
bun install
bun run docs:dev
```

## Publish

```sh
bun run docs:build
bun run sync      # upload the build to the bucket
bun run deploy    # only needed when the worker changes
```

`wrangler dev` reads the B2 credentials from `.dev.vars` (`B2_KEY_ID`, `B2_APP_KEY`). Ask in #eng for the read-only docs key.
