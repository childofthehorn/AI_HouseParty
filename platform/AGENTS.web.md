# AGENTS.web.md — Web Platform (HTML, CSS, DOM, Performance, Security, Accessibility)

Additive to `../AGENTS.md` and `AGENTS.typescript.md`. Applies to browser-facing
HTML, CSS, DOM/Web APIs, Core Web Vitals, browser security, and web accessibility
— whether vanilla JS/TS, Web Components, or rendered by a framework (see
`AGENTS.react.md` for React specifics).

## Build and check

```bash
<pm> run lint               # ESLint, style/a11y lint rules
<pm> run typecheck          # tsc --noEmit
<pm> run build              # confirm bundle size and tree-shaking
<pm> test                   # unit, DOM, and axe accessibility checks
```

Keep `browserslist` current so builds target supported browsers instead of
shipping legacy polyfills. For user-facing changes, verify with Playwright,
Lighthouse / Core Web Vitals checks, and a keyboard-only pass.

## Web platform rules

- **Semantic HTML first.** Use `<button>`, `<a href>`, `<nav>`, `<main>`,
  `<header>`, `<footer>`, `<dialog>`, `<details>`, `<form>`, and `<label>`. ARIA
  only fills genuine gaps — never `<div onClick>`.
- **WCAG 2.2 AA is the floor.** Every interactive flow is keyboard-operable with
  visible focus states (never `outline: 0` without a clear replacement), meets AA
  color contrast, works at 200% zoom/text scale without clipping, honors
  `prefers-reduced-motion`, and never signals state by color alone.
- **Native Web APIs before dependencies.** Use `fetch`, `AbortController`, `URL`,
  `URLSearchParams`, `FormData`, `Intl.*`, `structuredClone`, `crypto.subtle`,
  `IntersectionObserver`, `ResizeObserver`, and `MutationObserver` before adding
  a library.
- **No string-to-code or unsanitized HTML.** Never use `eval`, `new Function`,
  `setTimeout(string)`, or pass untrusted data to `innerHTML` /
  `insertAdjacentHTML`. Use `textContent`, DOM APIs, or sanitize with DOMPurify.
- **No secrets in browser storage.** Never store auth tokens or secrets in
  `localStorage` or `sessionStorage`; use `HttpOnly`, `SameSite`, `Secure` cookies.
- **Validate `postMessage` origins.** Every `window.postMessage` listener checks
  `event.origin` before reading `event.data`.
- **Clean up browser resources.** Pass `{ signal }` (`AbortController`) to
  `addEventListener` and disconnect observers/timers on teardown.

## Best practices

### Semantic HTML and landmarks

- Structure documents with landmarks (`<header>`, `<nav>`, `<main>`, `<aside>`,
  `<footer>`, `<article>`, `<section>`) and a logical heading hierarchy.
- Use real `<form>` elements with native input types (`email`, `tel`, `date`,
  `number`, `search`), `autocomplete`, `inputmode`, `<fieldset>`/`<legend>`,
  `<label for>`, `aria-invalid`, and `aria-describedby` for inline errors.
- Reach for `<dialog>` and `<details>`/`<summary>` before building custom JS
  modals or disclosures.
- Implement every UI state — default, hover, focus, active, disabled, loading,
  error, and empty — and handle edge content (zero items, 1,000 items, very long
  strings, missing optional fields).

### Modern CSS and responsive layout

- Use CSS Grid for 2D layouts and Flexbox for 1D; use container queries for
  component-local responsiveness and hybrid fluid/adaptive page layouts.
- Prefer logical properties (`margin-inline`, `padding-block`) for RTL/i18n,
  `aspect-ratio` for reserved space, `clamp()` for fluid sizing, and intrinsic
  sizing (`min-content`, `max-content`, `fit-content`, `minmax()`) over magic
  pixel widths.
- Express theme tokens as CSS custom properties (`--color-*`, `--space-*`,
  `--radius-*`); support `prefers-color-scheme` and `prefers-contrast` by
  swapping token values rather than per-element classes.
- Stick to one CSS architecture per app (Tailwind, CSS Modules, vanilla-extract,
  or plain CSS with custom properties); never introduce a second.
- Keep body measure to 45–75 characters; prefer system fonts or subsetted,
  preloaded variable fonts with `font-display: swap`.
- Prefer GPU-accelerated `transform`/`opacity` and CSS `animation-timeline` over
  per-frame JS layout reads.

### DOM, Web APIs, storage, and networking

- Pass `{ passive, once, signal }` to `addEventListener`. Use event delegation on
  a shared parent with `closest(selector)` (checking `event.target` vs
  `event.currentTarget`) instead of attaching listeners to hundreds of children.
- Use `classList` and `HTMLElement.dataset` over raw class/attribute string
  manipulation; use `<template>` + `content.cloneNode(true)` for repeated markup
  in hot paths.
- Use Custom Elements and Shadow DOM for reusable, framework-agnostic UI
  primitives that require style encapsulation.
- Use `IntersectionObserver` for visibility/lazy-loading (never raw scroll
  listeners), `ResizeObserver` for element-size reactions, `MutationObserver` for
  external DOM changes, `requestAnimationFrame` for visual frames, and
  `requestIdleCallback` for non-urgent work.
- Build URLs with `URL` / `URLSearchParams`, multipart/form payloads with
  `FormData`, locale formatting with `Intl.*`, and UUIDs/hashing with
  `crypto.randomUUID()` / `crypto.subtle`.
- Reserve `localStorage`/`sessionStorage` for small synchronous strings; use
  IndexedDB (`idb`) for large or structured client data.
- On `fetch(url, { signal })`: check `response.ok`, read the body once with the
  matching method (or stream via `response.body.getReader()`), use
  `AbortSignal.timeout(ms)`, retry idempotent calls with capped exponential
  backoff respecting `Retry-After`, and deduplicate concurrent identical requests.
  Fix CORS on the server — never work around it client-side.

### Core Web Vitals and performance

- Measure before optimizing (DevTools Performance, Lighthouse, RUM). Budgets:
  - **LCP < 2.5s:** preload hero images (`fetchpriority="high"`), inline critical
    CSS, defer non-critical JS.
  - **INP < 200ms:** break up long tasks, debounce/throttle input handlers,
    offload CPU-heavy work (parsing, crypto, image processing) to Web Workers
    using Transferable objects (`ArrayBuffer`, `MessageChannel`).
  - **CLS < 0.1:** set explicit `width`/`height` or `aspect-ratio` on media and
    reserve space for late-loading embeds/fonts.
- Bundle budgets: < 100 KB JS for marketing pages, < 300 KB initial route for
  apps. Split routes and heavy modals via dynamic `import()`, verify tree-shaking,
  and virtualize long lists.
- Prefer SSG > ISR > SSR > SPA for TTFB, matched to how dynamic the content is.
- Serve modern image formats (AVIF → WebP → JPEG) with `srcset`/`sizes` and
  `loading="lazy"` below the fold. Load third-party/analytics scripts async and
  consent-gated. Set CDN `Cache-Control: immutable` on hashed assets and short
  TTLs on HTML.

### Build, tooling, and deployment

- Vite for new browser projects (esbuild/SWC for transforms, Rollup for the final
  bundle). Do not hand-tune webpack.
- Source maps on for debugging; upload them to error monitoring with PII scrubbed
  from user context. ESLint (`@typescript-eslint`, framework plugins) plus
  Prettier; let Prettier decide style.
- Verify tree-shaking by inspecting the bundle. Barrel files and CommonJS deps
  break it silently.
- Debounce/throttle input handlers (`lodash-es` or a ten-line helper). Compute
  lazily, cache, invalidate explicitly.
- Build-time env vars bake into the bundle; runtime env exists only for SSR/edge.
  Never put a secret in either browser-visible form. Gate analytics (Plausible,
  PostHog, GA4) behind consent; use RUM for real Core Web Vitals and Lighthouse
  CI for regressions.
- CI gates: typecheck, lint, test, build, bundle-size budget, axe, Lighthouse CI
  on key pages. Hooks (Husky, lefthook) are optional and never replace CI.

### Browser security

- Enforce a strict Content Security Policy (nonces/hashes for inline scripts,
  tight `script-src`/`style-src`) and Subresource Integrity (SRI) on CDN scripts.
- Escape data for its exact output context (HTML entities, URL encoding, JSON
  serialization).
- Protect cookie-authenticated mutations against CSRF; scrub PII before sending
  client errors to monitoring (Sentry, Rollbar).

### Accessibility (WCAG 2.2 AA)

- Guarantee full keyboard navigation: logical Tab order, Enter/Space activation,
  `Esc` to close dialogs/popovers, arrow keys for menus/tabs/listboxes.
- Manage focus programmatically on SPA route changes, modal open/close, and form
  error summaries.
- Use `aria-live` sparingly for dynamic status/error updates; ensure `aria-*`
  attributes are accurate (a wrong label is worse than none).
- Provide captions/transcripts for audio/video; verify dark mode assets, RTL
  mirroring, and +30% text expansion for localization.

## Testing

- Use Playwright for end-to-end browser tests, keyboard-only journeys, and
  throttled 3G / 4x CPU checks across Chrome, Safari, and Firefox.
- Use `@testing-library/dom` with `happy-dom`/`jsdom` for user-centric DOM unit
  tests and MSW to mock HTTP at the network boundary.
- Run automated `axe` / `jest-axe` checks in CI, paired with manual keyboard and
  screen-reader passes (VoiceOver, NVDA, TalkBack) — automation catches only
  roughly half of real a11y issues.
- Test with property-based `fast-check` for pure data transforms. Test behavior,
  not implementation.
- Gate regressions with Lighthouse CI, RUM Core Web Vitals, and bundle-size
  budgets.

## Anti-patterns seen in this repo

<!-- FILL IN from your web platform PRs. -->

- Clickable `<div onClick>` or `<span class="button">` instead of `<button>` / `<a>`.
- Listeners or observers without `AbortSignal`/cleanup in long-lived SPAs, or raw
  `scroll` listeners where `IntersectionObserver` belongs.
- Storing auth tokens in `localStorage`/`sessionStorage`, or writing untrusted
  HTML via `innerHTML`.
- Synchronous XHR (`xhr.open(..., false)`), leaking state onto `window.*`, or
  adding jQuery / Moment.js / monolithic `lodash` for tasks native APIs solve.
- Polyfilling for browsers outside `browserslist`, or a custom virtual DOM / state
  library where the platform or a small tool covers it.
- Bundling a whole library (`import _ from 'lodash'`) instead of a subpath import or
  a native API.
- Hiding focus indicators (`outline: none`) without a visible focus-visible style.
