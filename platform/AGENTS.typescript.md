# AGENTS.typescript.md — TypeScript and JavaScript

Additive to `../AGENTS.md`. Applies to every `.ts`, `.tsx`, `.js`, `.jsx`,
`.mjs`, and `.cjs` file — browser or server runtime (Node.js, Deno, Bun, edge).
Browser-facing HTML/CSS/DOM/perf/security/a11y rules live in `AGENTS.web.md`;
React rules live in `AGENTS.react.md`.

## Build and check

```bash
<pm> run lint               # ESLint with --max-warnings=0
<pm> run typecheck          # tsc --noEmit
<pm> run format:check       # prettier --check .
<pm> test
```

`<pm>` is the package manager your lockfile names: `pnpm-lock.yaml`,
`yarn.lock` or `package-lock.json`. One lockfile per package. Never commit a
second one.

## TypeScript rules

- New code is TypeScript with `strict: true`. New `.js` only for config a tool
  requires in JS. The one exception is `docs/assets/site.js`: the website has no
  toolchain on purpose, so it is hand-written JS held to the rules below.
- No `any`. Use `unknown` and narrow. Data from outside (fetch responses, JSON,
  env, `postMessage`, storage) is parsed with the repo's schema validator (Zod,
  Valibot, TypeBox) at the boundary before it gets a type.
- No `@ts-ignore` or `@ts-nocheck`. `@ts-expect-error` with a reason, only where a
  library's types are wrong.
- No non-null `!` to quiet the compiler. Same rule as Kotlin `!!` and Swift `!`.
- `eslint-disable` is line-scoped and carries a `-- reason`.
- Discriminated unions for state (`{ status: 'loading' } | { status: 'ok'; data }`),
  not a pile of booleans. Branded types for identifiers and units.
- No floating promises. `async`/`await` over `.then` chains.
- ESM `import`/`export` only. Named exports, except where a framework requires a
  default export.
- No `console.log` in shipped code. Use the repo's logger.
- Stretch `tsconfig` flags for new packages: `noUncheckedIndexedAccess`,
  `exactOptionalPropertyTypes`, `noImplicitOverride`. Match the target in
  `browserslist` / `build.target` / `engines`: do not use syntax the output
  target cannot run.

## Node rules

- The Node version is pinned in `.nvmrc`; CI reads it. Target active LTS (Node 22+
  or current stable); no new project on Node 18.
- Prefer built-ins on modern Node: `node --test`, `node --watch`,
  `node --env-file`, `node:worker_threads` for CPU work, and `--permission` where
  sandboxing is wanted. Changing the Node major is a deliberate, coordinated
  change: the deploy target decides.
- Environment variables are read and validated once, in one config module.
  Nothing else touches `process.env`.
- Web-standard APIs first: global `fetch`, `Request`, `Response`, `URL`,
  `URLSearchParams`, `AbortController`, `crypto.subtle`, `structuredClone`. No
  second HTTP client (base rule).

## Dependencies

- A `package.json` dependency change ships with its lockfile change, and the
  reverse. The dependency gate checks both.
- No `latest`, no git URLs, no `file:` outside workspace packages. Pin direct
  dependencies; run `npm`/`pnpm audit` regularly.
- A browser dependency answers the bundle-size question in the dependency gate.
  Swap heavy legacy deps (Moment.js, monolithic `lodash`) for native APIs or
  tree-shakeable equivalents (`Intl`, `lodash-es`, `date-fns`).

## Best practices

### TypeScript and ES2022+ idioms

- `const` by default, `let` when reassigning, `var` never.
- Optional chaining (`?.`) and nullish coalescing (`??`) over `||` (which treats
  `0`, `''`, and `false` as missing).
- Prefer `satisfies` to validate conformance while preserving narrower inferred
  types; `as const` for literal tuples/objects; `readonly` on arrays/fields where
  mutation is a bug; utility types (`Partial`, `Pick`, `Omit`, `Record`, `Awaited`)
  to derive types instead of restating them; `import type` for type-only imports.
- Exhaustive `switch` over discriminated unions with an `assertNever(x: never)`
  helper — no catch-all `default` hiding unhandled cases.
- Use `structuredClone` over `JSON.parse(JSON.stringify(...))`, private `#fields`
  over `_field` conventions, template literals over `+` concatenation, and concise
  regex classes (`\w`, not `[a-zA-Z0-9_]`).
- Prefer `for...of` and `.map`/`.filter`/`.reduce` over index loops unless the
  index is required; use iterators/generators for lazy sequences.
- Destructure with defaults (`function f({ bar = 1 } = {})`); spread/rest over
  `Object.assign` / `concat`. Arrow functions for inline callbacks, named
  `function` declarations at top level (hoisting, clearer stack traces).
- `class` only where state and behavior cohere; plain functions and closures
  otherwise. `Symbol` keys only for collision avoidance in library internals.
- Use generic constraints (`<T extends U>`) when the narrower type is needed and
  `never` for impossible branches. Use declaration merging only to extend
  third-party types.
- A short `.then(parse).then(validate)` pipeline is fine; branching logic inside a
  `.then` chain belongs in `async` with `try/catch`.
- Tagged template literals for DSLs (HTML, CSS, SQL builders), never for string
  concatenation of untrusted input.

### Async, concurrency, and cancellation

- Thread `AbortSignal` through every cancellable or long-running async operation
  (fetch, timers, streams, DB queries). Use `AbortSignal.timeout(ms)` for timeouts.
- Use `Promise.all` for fan-out, `Promise.allSettled` when partial failure is
  acceptable, and `Promise.race`/`Promise.any` for timeouts or first-wins.
- Bound fan-out concurrency (`p-limit`, `p-queue`, semaphore). Never launch
  unbounded parallel fetches or queries.
- Keep the event loop unblocked: no sync filesystem IO, sync crypto on large
  payloads, or huge inline `JSON.parse` on request paths. Offload CPU-heavy work
  to `node:worker_threads` or Web Workers; avoid `process.nextTick`/`setImmediate`
  scheduling tricks.

### Error handling

- Pick one error convention per module — typed `Error` subclasses with structured
  fields caught at boundaries, or a `Result<T, E>` discriminated union. Do not mix.
- Validate at system boundaries and trust internal contracts; avoid defensive code
  for impossible states.
- Log and exit on `unhandledRejection` / `uncaughtException` in server runtimes;
  never swallow them.

### ESM and module hygiene

- Set `"type": "module"` in `package.json`. Use explicit `node:` specifiers
  (`import fs from 'node:fs/promises'`) for Node built-ins.
- Avoid wide barrel `index.ts` files that break tree-shaking or cause circular
  imports; mark side-effectful modules in `package.json` `sideEffects`.
- Use dynamic `import()` for lazy code splitting and tsconfig `paths` / package
  subpath exports over deep `../../../../` relative paths.
- Keep helpers in the module that owns the concept; emit `.d.ts` for published
  packages.

### Server and runtime hygiene (Node, Deno, Bun, Edge)

- **Config & secrets:** Read env via the runtime surface (`node --env-file`,
  `Deno.env.get`, `Bun.env`, typed `Env` bindings on Workers). Resolve secrets
  from env/secret stores (SSM, Secret Manager, Vault, CF Secrets), masked and
  server-side only. Revert local-only dev toggles (e.g. `push: false`) before commit.
- **Streams & backpressure:** Prefer promise APIs (`fs/promises`, `stream/promises`,
  `timers/promises`). Compose streams with `pipeline(...)` and consume with
  `for await (const chunk of stream)` (`Bun.file` on Bun) to preserve backpressure.
- **Lifecycle & shutdown:** Long-lived servers handle `SIGTERM` to drain HTTP
  connections, close DB pools, and flush logs; use `process.exit(1)` only on
  unrecoverable startup failures. On edge runtimes (Cloudflare Workers, Vercel
  Edge), keep handlers stateless (`fetch(req, env, ctx)`), use `ctx.waitUntil()`
  for post-response work, use `Uint8Array` (not `Buffer`), and schedule deferred
  work via Cron Triggers, Queues, or Durable Object alarms (never `setTimeout`).
- **HTTP servers & clients:** Validate every request payload with a schema, enforce
  `Content-Length`/body size limits, and set timeouts at every hop (client → proxy
  → server → DB). Expose cheap `/healthz` and dependency-checking `/readyz` routes.
  Use built-in `fetch` (or a shared `undici` `Agent` for connection pooling), check
  `response.ok`, and retry idempotent calls with exponential backoff + jitter
  respecting `Retry-After`.
- **Data layer:** Reuse connection pools (never per-request connections); parameterize
  every SQL query; keep network/HTTP calls outside DB transactions; check in
  forward-only migrations; use HTTP/serverless drivers (Neon, Turso, D1) at the edge.
- **Observability:** Emit structured JSON logs (`pino`), respect log levels, redact
  secrets in logger config, propagate `traceparent` correlation IDs, and record
  OpenTelemetry traces/metrics with low-cardinality labels (never user IDs).
- **Security:** Never `eval`, `new Function`, or unescaped shell interpolation.
  Set explicit narrow CORS (never `*` with credentials), rate-limit auth-adjacent
  routes (`429` + `Retry-After`), set baseline security headers (`Helmet` or manual),
  and grant granular Deno permissions (`--allow-net=host`) — never `--allow-all`
  in production. Containerize Node services with multi-stage non-root images.

### Runtime specifics (Deno, Bun, Edge)

Server-only. None of this applies to browser code (`AGENTS.web.md`).

- **Match the runtime.** Read `package.json`, `deno.json`, `bunfig.toml`,
  `wrangler.toml` and write against that API surface. Never assume `fs`,
  `Buffer`, or long-lived state on Workers/edge.
- **Deno:** `Deno.serve((req) => Response)` for HTTP, `Deno.test` with
  `@std/assert`, `jsr:` for Deno-native packages, `npm:` for interop, aliases in
  `deno.json` `imports` (no long URLs in code), `Deno.env.get` for env. Permissions
  stay granular (`--allow-net=api.example.com:443`, `--allow-read=./data`).
- **Bun:** `Bun.serve({ fetch })`, `Bun.file` for streaming IO, `bun:sqlite`,
  `Bun.password` (argon2id), `bun test` (Jest-compatible), `bun build` for bundles.
  Check native-module and Node-API compatibility for the exact dependency set.
- **Edge (Workers, Vercel/Netlify Edge, Deno Deploy, Fastly):** handler is
  `export default { fetch(request, env, ctx) }`. `env` is the only config surface
  (KV, R2, D1, Durable Objects, Queues, secrets); type it as `interface Env`.
  `caches.default` for Cache API. Respect CPU and memory caps: no large
  `JSON.parse`, no multi-second loops; split big work into Queue batches. Use the
  `nodejs_compat` flag only when a web standard will not do. KV is eventually
  consistent; D1 is transactional; Durable Objects are the strong-consistency
  coordination primitive.
- **Single-binary or container packaging:** `bun build --compile`, `pkg`, or
  `node --experimental-sea-config` for CLIs; multi-stage, distroless/Alpine,
  non-root, `HEALTHCHECK` for services. Bundle small for edge/Lambda cold starts.

### Server defaults (match what the repo already uses)

- HTTP framework: Fastify (schema-first), Hono (cross-runtime, web-standard),
  Express 5, NestJS, or Elysia (Bun). Never add a second framework to a repo.
- Validation: Zod, Valibot, or TypeBox. Logging: `pino`. Metrics: `prom-client`
  or OpenTelemetry.
- Data: `postgres` or `pg` with pools; Drizzle, Kysely, or Prisma as the one ORM
  or builder. Migrations: Drizzle Kit, Prisma Migrate, `node-pg-migrate`, or
  `umzug`.
- Prefer `fetch` over `node-fetch`/`cross-fetch`; keep `axios` only where already
  used. CSRF protection applies to session-cookie apps, not stateless bearer APIs.
- Profile with `perf_hooks`, `--inspect`, `0x`, or `clinic`.

## Testing

- Use the repo's runner (Vitest preferred for Vite projects, Jest, `node --test`,
  `Deno.test`, or `bun test`).
  Test edge handlers with Miniflare / `wrangler dev` using `Request`/`Response`.
- Mock HTTP at the network boundary (`fetch` / MSW), not by mocking your own
  modules. Use fakes over mocks for owned collaborators, Testcontainers for real
  Postgres/Redis integration tests, and `fast-check` for pure transform properties.
- A bug fix lands with a test that fails before the fix. Test names describe
  observable behavior and call the changed symbol directly.
- Coverage informs, it does not dictate: cover business logic tightly, skip
  trivial glue. Use `fast-check` for pure transforms.

## Anti-patterns seen in this repo

<!-- FILL IN from your web style PRs. -->

- `as` casts on parsed JSON instead of validating it.
- Barrel files (`index.ts` re-exporting a whole folder) that break tree-shaking.
- Synchronous IO or blocking crypto/JSON parsing on request paths.
- Unbounded `Promise.all` fan-out or missing timeouts on outbound HTTP/DB calls.
- Per-request DB connections or HTTP client instantiation instead of shared pools.
- `eval` / `new Function` or swallowing `unhandledRejection` events.
- Node-only code (`fs`, `Buffer`, `setTimeout` for deferred work) in an
  edge-targeted project.
- A second HTTP framework, ORM, or logger alongside the established one.
- Credentials in code, logs, or error messages.
