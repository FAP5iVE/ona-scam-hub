# Frontend versions

Use Node.js 24 LTS. These versions were checked on 22 Dec 2026 with Node.js 24.24.0 and npm 11.21.3. Run `npm ci` in `frontend/` to install from the lockfile.

| Package | Version | Documentation |
|---|---|---|
| `next` | 16.5.3 | [Reference](https://nextjs.org/docs/app) |
| `react` | 19.3.1 | [Reference](https://react.dev/reference/react) |
| `react-dom` | 19.3.1 | [Reference](https://react.dev/reference/react-dom) |
| `typescript` | 6.0.3 | [Reference](https://www.typescriptlang.org/tsconfig/) |
| `@tanstack/react-query` | 5.108.9 | [Reference](https://tanstack.com/query/v5/docs/framework/react/overview) |
| `zod` | 4.6.7 | [Reference](https://zod.dev/api) |
| `tailwindcss` | 4.3.5 | [Reference](https://tailwindcss.com/docs/theme) |
| `server-only` | 0.0.1 | [Reference](https://nextjs.org/docs/app/getting-started/server-and-client-components#preventing-environment-poisoning) |
| `vitest` | 5.1.2 | [Reference](https://vitest.dev/config/) |
| `@testing-library/react` | 16.3.3 | [Reference](https://testing-library.com/docs/react-testing-library/intro/) |
| `@testing-library/user-event` | 14.6.15 | [Reference](https://testing-library.com/docs/user-event/intro/) |
| `jsdom` | 31.3.0 | [Reference](https://github.com/jsdom/jsdom#readme) |
| `@playwright/test` | 1.66.1 | [Reference](https://playwright.dev/docs/intro) |
| `@axe-core/playwright` | 4.14.1 | [Reference](https://playwright.dev/docs/accessibility-testing) |
| `eslint` | 9.39.5 | [Reference](https://eslint.org/docs/v9.x/use/configure/) |
| `prettier` | 3.10.3 | [Reference](https://prettier.io/docs/configuration) |
| `@types/node` | 24.19.5 | [Reference](https://nodejs.org/docs/latest-v24.x/api/) |
| `@types/react` | 19.3.4 | [Reference](https://react.dev/learn/typescript) |
| `@types/react-dom` | 19.3.0 | [Reference](https://react.dev/learn/typescript) |
| `@tailwindcss/postcss` | 4.3.5 | [Reference](https://tailwindcss.com/docs/installation/framework-guides/nextjs) |
| `eslint-config-next` | 16.5.3 | [Reference](https://nextjs.org/docs/app/api-reference/config/eslint) |

Use TypeScript 6.0 with the pinned Next.js ESLint configuration, which requires TypeScript below 6.1. ESLint 9 has reached end of support. The pinned configuration still uses import, accessibility and React plugins whose peer ranges end at ESLint 9. Recheck those peers when upgrading Next.js.

Next.js 16 uses `src/proxy.ts`. Tailwind 4 reads the theme from `src/app/globals.css`.

Run `npm run typecheck`, `npm run lint`, `npm run format`, `npm test` and `npm run build`. Install Chromium with `npm exec --offline -- playwright install chromium` before the first `npm run e2e`. Playwright starts the production build on loopback port 3446 and the fixture API on 53446. To exercise origin changes, build with `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:3421` before running the suite.
