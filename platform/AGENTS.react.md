# AGENTS.react.md — React

Additive to `../AGENTS.md`, `AGENTS.typescript.md`, and `AGENTS.web.md`.

## Build and check

```bash
<pm> run lint && <pm> run typecheck && <pm> test
<pm> run build              # only if you touched build config or routing
```

## Component rules

- Function components and hooks. No new class components except an error
  boundary the repo does not already have.
- Components render. They do not decide: business logic lives in plain TS modules
  or hooks that a test can call without rendering. Same rule as Composables and
  SwiftUI views.
- Props are a named type next to the component. Avoid `React.FC` (implicit
  `children`, weaker generic inference); type parameters directly on the function.
- `react-hooks/rules-of-hooks` and `react-hooks/exhaustive-deps` pass. Never
  disable `exhaustive-deps`; fix the dependency or move the logic.
- `useEffect` syncs with something outside React. It does not derive state
  (compute it during render) and it does not fetch data (use the repo's data
  layer: query library, framework loaders, or Server Components).
- Server data stays in the query cache. Do not copy it into `useState` or a global
  store.
- List keys are stable IDs, never the array index for lists that change.
- Use the design system's components and tokens. No inline hex colors or pixel
  values that duplicate a token. Match the repo's styling and state libraries —
  never introduce a second one.
- Semantic elements first (`<button>`, not a clickable `<div>`), labels on inputs,
  `alt` on images. `jsx-a11y` passes.
- `dangerouslySetInnerHTML` only with sanitized input, and the PR says where it
  is sanitized.
- Server Components: `'use client'` on the smallest leaf that needs it. Never
  import server-only modules (database, secrets) into a client component.
- `memo`, `useMemo` and `useCallback` need a measured reason, unless the repo
  runs React Compiler, which does it for you.

## Best practices

### Component and state architecture

- Colocate a component with its styles, tests, and private sub-components until
  reused across features. A component that fetches, transforms, and renders 400
  lines of UI gets split.
- Type `children` as `React.ReactNode` when taking arbitrary content, and
  distinguish required from optional props.
- Match the framework and version: App Router patterns in App Router, Pages
  Router code only maintained (never extended), React Router data routers with
  loaders and actions, Remix nested routes with colocated loaders.
- Prefer composition (`children`, slot props like `header`/`footer`, compound
  sub-components) over prop explosion or god-components driven by a mega-`config`.
- Use `<Fragment>` / `<>` instead of unnecessary wrapper `<div>`s. Accept
  `className`/`style` on reusable primitives and forward refs (`forwardRef` or
  React 19's `ref` prop) with clear display names for DevTools.
- Model mutually exclusive component variants with discriminated union props;
  annotate explicit generics when inference is weak.
- Derived state is computed during render, never synced with
  `useEffect(() => setX(derive(y)))`.
- Keep state local (`useState`/`useReducer`) first and lift only when shared.
  Use Context for low-frequency cross-cutting values (theme, auth, i18n) — never
  fast-changing state that re-renders all consumers. Keep server state in the
  query cache (TanStack Query, SWR, RTK Query) and global client state in one
  store (Zustand, Jotai, or Redux Toolkit).

### Hooks and effects discipline

- Never call hooks conditionally or after an early return.
- Return a cleanup function from every subscription, timer, or imperative DOM
  effect, and write effects to be idempotent under StrictMode double-invocation.
- Use `useRef` for mutable values that should not trigger re-render (never as a
  state smuggler) and `useId` for SSR-safe unique IDs (never `Math.random()`).
- Use React 19 primitives (`use()`, `useOptimistic`, `useActionState`,
  `useFormStatus`) where the project targets React 19.
- Never mutate props or state directly. Name custom hooks accurately — no hidden
  navigation or surprising side effects behind an innocent hook name.

### Data fetching and Server Component boundaries

- Server Components by default; add `'use client'` only for interactivity, browser
  APIs, or hooks. Server Components cannot use hooks, state, effects, or event
  handlers.
- In App Router / RSC, fetch directly in `async` Server Components (zero client
  JS) and pass only serializable props to `'use client'` leaves (no functions or
  class instances).
- Validate every `'use server'` Server Action input with a schema validator —
  never trust client arguments. Revalidate explicitly via `revalidatePath`,
  `revalidateTag`, or `fetch(..., { next: { revalidate } })`.
- In client-only apps, use TanStack Query / SWR / framework loaders instead of
  hand-rolled `useEffect` + `fetch` state triples. After mutations, invalidate
  affected queries rather than manually mutating caches unless justified.
- Wrap async reads in `<Suspense>` with meaningful fallbacks and `<ErrorBoundary>`
  around Suspense and untrusted render paths (wire React 19 `onCaughtError` /
  `onUncaughtError` to observability).

### Rendering performance

- Measure with React DevTools Profiler and Core Web Vitals before optimizing.
- Keep `'use client'` leaf-ward so display trees stay server-rendered.
- Split heavy routes and rarely-used modals via dynamic `import()` + `React.lazy`
  (or framework route splitting); virtualize large lists (`react-virtuoso`,
  `@tanstack/virtual`).
- Avoid fresh inline object/array/function literals as props on hot-path
  `React.memo` children.
- Use `useTransition` / `startTransition` and `useDeferredValue` for non-urgent
  updates (filtering, search) so inputs stay responsive.
- Prefetch likely next routes (framework `<Link>`; `<link rel="prefetch">` in SPAs).
- Check bundle growth with `@next/bundle-analyzer` or `rollup-plugin-visualizer`
  and use tree-shakeable imports (avoid `import * as lib` and wide barrel files).

### Forms, routing, and styling

- Prefer uncontrolled forms (`FormData` in `onSubmit` or React 19 `<form
  action={serverAction}>`) for simple flows; use `react-hook-form` or
  `@tanstack/react-form` with Zod/Valibot validating on blur for rich forms.
- Follow the meta-framework's routing grain (Next App Router `page`/`layout`/
  `loading`/`error`/`not-found`; Remix or React Router data loaders/actions).
  Use framework `<Link>` components instead of `<a href>` or `window.location`,
  and respect built-in scroll restoration.
- Tailwind: utility-first, `@apply` sparingly. CSS Modules: scoped, `composes`.
  Theme through CSS custom properties, never hardcoded colors or spacing.
- Match the project's styling tool (Tailwind with `clsx`/`cn`, CSS Modules, or
  zero-runtime CSS-in-JS like vanilla-extract/Panda over runtime CSS-in-JS).

### React accessibility

- Manage focus explicitly on SPA route transitions, modal open/close, and form
  error summaries — React's default focus behavior rarely handles these.
- Wire `<label htmlFor>`, `aria-invalid`, `aria-describedby`, and sparing
  `aria-live` regions; follow `AGENTS.web.md` for full WCAG 2.2 AA rules.

## Testing

- Testing Library, querying by role and label (`getByRole`), not test IDs or
  class names. Prefer `@testing-library/user-event` over `fireEvent`.
- Mock network calls at the HTTP layer with MSW; use Playwright for end-to-end
  flows rather than unit-testing every route; run `jest-axe` / `@axe-core/react`
  for automated a11y checks.
- Unit-test at feature granularity, at least one test per new component.
- Assert observable user behavior ("clicking Submit shows confirmation"), not
  internal handler call counts.
- New design system components get a story if the repo uses Storybook.

## Anti-patterns seen in this repo

<!-- FILL IN from your React style PRs. -->

- A `useEffect` that sets state from props.
- Fetching in a component, then mirroring the response into a context or store.
- Hoisting `'use client'` onto a layout or large subtree that could stay server.
- Disabling `react-hooks/exhaustive-deps` instead of fixing the underlying design.
- Adding a second state management or styling library alongside an existing one.
- Generating element IDs with `Math.random()` instead of `useId` (hydration bugs).
