# NewsLens web app

## Run locally

Use Node 24 (tested with 24.13.1), pnpm 11.25.0 and the [backend prerequisites](../backend/README.md), including the frozen artifacts. From the repository root in one terminal run

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

In a second terminal from the repository root run

```powershell
Set-Location frontend
pnpm install --frozen-lockfile
pnpm dev
```

Open [NewsLens](http://localhost:5173). Select Article or Claim, paste text or try an editable synthetic example, then choose Analyse text. The backend must serve [model metadata](http://127.0.0.1:8000/v1/models) before analysis is available. The research pages work independently.

The default API origin is `http://127.0.0.1:8000`. To change it, copy [apps/web/.env.example](apps/web/.env.example) to `apps/web/.env.local`, set the public origin without a path and restart Vite. Never put secrets in Vite variables. Allow the exact web origin in `NEWSLENS_CORS_ORIGINS`. Both localhost and 127.0.0.1 on port 5173 are allowed by default.

## Checks from this directory

```powershell
pnpm typecheck
pnpm lint
pnpm test
pnpm build
$env:PLAYWRIGHT_BROWSERS_PATH="$PWD\.browsers"
pnpm exec playwright install chromium firefox webkit
pnpm test:e2e
```

Leave ports 5174 and 8011 free. Playwright starts a separate Vite server and the real Python API with an exact test origin and synthetic submissions only. The regular development servers can stay running. The tests compare live payloads with [OpenAPI](../docs/openapi.json), verify both input modes, and exercise retries, navigation and responsive layouts. Screenshots are limited to synthetic inputs in ignored test output.

To inspect a production build run `pnpm preview` on port 5173. For hosting, build with the HTTPS API origin, publish only `apps/web/dist`, and rewrite website navigation to `index.html` while preserving asset and API responses.

## Code boundaries

- `apps/web/src` holds the website shell, context/reducer, pages and Tailwind theme. Native form, dialog and disclosure elements cover the current controls without a shadcn registry dependency. UI and tokens stay in the web app until another client needs them.
- `packages/api-client` shares transport, errors, validators and inferred types. No raw text goes into URLs or persistent client storage. Refreshing the report returns to the form.
- `apps/web/vite.config.ts` selects aggregate values from the frozen test metrics during build. It never opens datasets or prediction rows.
- The Extension page describes future work. There is no extension build, URL ingestion or history feature.
