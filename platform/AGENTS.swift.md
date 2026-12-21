# AGENTS.swift.md — Swift (any target)

Additive to `../AGENTS.md`. Applies to every `.swift` file: iOS apps, Swift
packages, server-side and CLI Swift. App rules (SwiftUI, UIKit, Xcode) are in
`AGENTS.ios.md`.

## Build and check

```bash
swiftformat --lint .                   # or: mint run swiftformat --lint .
swiftlint --strict
swift build && swift test              # any directory with a Package.swift
```

Formatting is not optional and not a follow-up PR.

## Swift rules

- No force unwrap (`!`) and no `try!` outside tests. Use `guard let`, or make the
  failure explicit with a thrown error.
- No `fatalError()` in shipping paths except genuinely unreachable switch
  defaults, and then with a message.
- `async`/`await` for new work. Do not add completion-handler APIs; wrap legacy
  ones at the boundary.
- UI-touching types are `@MainActor`. Do not sprinkle `DispatchQueue.main.async`
  to paper over an actor mistake.
- New modules build with Swift 6 strict concurrency. `@unchecked Sendable` and
  `nonisolated(unsafe)` need a trailing comment saying why it is safe.
- Value types by default. A `class` needs a reason (identity or reference
  semantics), stated in the PR.
- Strong-typed identifiers over raw `String`/`Int`, same reasoning as Kotlin.
- No new singletons (`static let shared`). Inject.
- Access is `internal` by default. `public` is a module's API and gets a `///`
  doc comment on entry points only.
- No `catch {}` that drops the error. Throw a typed domain error at module
  boundaries.
- Match the project's declared language mode and `swift-tools-version`; if
  unclear, ask. State the targeted versions in the PR.
- No GCD in new code: `async`/`await`, actors and `Task`, not `DispatchQueue`
  (legacy boundaries only).
- Documentation comments only on public API (DocC-compatible `///`); no
  stringly-typed APIs where a type carries the meaning.
- Match existing project layout, naming, error types, logging and test
  framework. New dependencies are named with a justification in the PR.

## Best practices

### Language idioms and type design

- `let` by default; `var` only when mutation is required.
- Model closed sum types with `enum` associated values and exhaustive `switch`;
  use `guard` for early exit (no nested `if let` pyramids) and `defer` for
  cleanup.
- Use tuples only for small local aggregates; promote anything crossing a
  function boundary to a named `struct`.
- Prefer `some Protocol` (opaque) over `any Protocol` (existential) unless
  heterogeneous storage is needed; use constrained generics and primary
  associated types deliberately.
- Use Swift-native `Regex` / `RegexBuilder` for structured matching; treat
  `String` as Unicode-correct (`String.Index`, higher-order methods, and
  `Locale`-aware comparisons for user-facing text).
- Consume standard macros (`@Observable`, `@Model`, `@Test`, `#expect`) freely;
  author custom `macro` targets only when codegen clearly beats plain Swift.
  Macro definitions live in a separate `macro` target; read the expansion before
  committing code that depends on it.
- Use generic parameter packs (5.9+) and `Result` sparingly; `throws` /
  `async throws` is the default failure channel.

### Swift 6 structured concurrency and Sendable hygiene

- New code must compile cleanly under `-strict-concurrency=complete` matching
  the project's declared `swift-tools-version` and language mode.
- Every `async` function needs real async work (await, continuation, or actor
  hop); never block cooperative threads (`sleep`, synchronous I/O,
  `Data(contentsOf:)`) inside `async` contexts.
- Prefer structured concurrency (`async let`, `TaskGroup` / `ThrowingTaskGroup`)
  over unstructured `Task` or `Task.detached`; check cancellation in long loops
  (`try Task.checkCancellation()`).
- Use `Clock` (`ContinuousClock` / `SuspendingClock`) for typed time and sleeps.
- Keep `actor` state isolated — never return mutable reference internals; resume
  `withCheckedContinuation` / `withCheckedThrowingContinuation` exactly once.
- Never use `@preconcurrency import` to silence errors in code you own — fix the
  types. Document every `@unchecked Sendable`, `nonisolated(unsafe)`, or
  `@preconcurrency` with why it is safe and what replaces it.
- Bridge Combine via `.values` rather than mixing Combine and `async`/`await`
  without a clear boundary; bridge callbacks with `AsyncStream` /
  `withChecked(Throwing)Continuation`.
- Isolation is declared, not inferred: `@MainActor`, `nonisolated`, custom global
  actors; use `@MainActor` or `await MainActor.run {}` instead of
  `DispatchQueue.main.async`.
- Global mutable state is `@MainActor`, actor-isolated, or `nonisolated(unsafe)`
  with a comment. Singletons with non-`Sendable` internals are fixed, not
  suppressed.

### Language-version migrations

- One language mode per branch. Upgrade dependencies to versions that support the
  target mode before migrating consumers.
- Every commit keeps the tests green; no "fix the tests at the end."
- Ladder for Swift 6: bump tools-version and CI toolchain with
  `swiftLanguageVersions: [.v5]`; enable upcoming features one at a time
  (`ExistentialAny`, `ConciseMagicFile`, `ForwardTrailingClosures`,
  `ImplicitOpenExistentials`, `DisableOutwardActorInference`, ...); move
  `-strict-concurrency` `minimal` -> `targeted` -> `complete`, clearing each
  level's warnings; then flip to `.v6`.
- Run the full suite under Thread Sanitizer before and after the flip.
- Every `@unchecked Sendable`, `nonisolated(unsafe)` and `@preconcurrency import`
  gets a comment saying why and what would replace it.
- Do not raise the deployment target or CI toolchain without checking consumers.

### Error handling and typed throws

- Model errors as `enum` (closed sets) or `struct` (structured context), not
  raw `NSError` or strings; conform to `LocalizedError` for user-facing errors.
- Use typed throws (`throws(E)`, Swift 6) on library boundaries where callers
  should handle cases exhaustively.
- Prefer `async throws` over `Result`-returning async APIs; propagate errors
  instead of catching, logging, and rethrowing opaque wrappers.

### Value semantics and memory / ARC

- Capture `[weak self]` (or `[unowned self]` only with proven lifetime) in
  escaping closures to prevent retain cycles.
- Use ownership annotations (`borrowing`, `consuming`, `~Copyable`) for
  performance-critical paths or unique resources (file handles, buffers) where
  copying is invalid.
- Wrap `Unmanaged` and other unsafe interop in safe helpers. Isolate
  `withUnsafePointer` / `withUnsafeBufferPointer` inside short-lived
  helpers; never let unsafe pointers leak into public APIs.

### SPM and dependency hygiene

- SPM only, declared in `Package.swift` / the project's package list. No new
  CocoaPods.
- Pin with `from:` (up to next major). No `branch:` or `revision:` dependencies
  in shipped code.
- `Package.resolved` changes are reviewed by Platform — the dependency gate will
  flag them. Commit `Package.resolved` for app targets.
- Commit `Package.resolved` for apps; libraries may ignore it. Plugins:
  `BuildToolPlugin` for codegen, `CommandPlugin` for user-invoked tasks such as
  formatting. Use `.when(platforms:)` for conditional dependencies and traits
  (6.1+) for optional features.
- Keep `swift-tools-version:` current, declare justified `platforms:` minimums,
  and wire package assets via `resources:` + `Bundle.module` and binary
  XCFrameworks with pinned checksums.
- Verify exact production product names when wiring local SwiftPM dependencies
  (remove stale products to prevent `.swiftpm/xcode` load failures; anchor
  main-actor-isolated SDK initializers on a concrete type rather than
  `String(describing:)`).

### Server and CLI Swift portability

- Linux is a target. Import `FoundationNetworking` where you use `URLSession`,
  and run `swift test` on Linux in CI for server packages (verify glibc/musl
  parity and multi-stage slim/distroless Docker builds).
- Docker: official `swift` images, multi-stage builds, static stdlib
  (`-static-stdlib`, musl Static Linux SDK) for slim runtimes.
- Prefer `#if canImport(...)` over `#if os(...)` for API availability checks;
  guard OS-specific paths explicitly.
- Request handlers stay thin, same as views: decode, call a service, encode.
- Log with `swift-log`'s `Logger`, never `print`.
- Use `swift-argument-parser` for CLI tools and executable targets; prefer
  stdlib, pure-Swift Foundation, and `apple/*` / `swift-server/*` packages
  before third-party dependencies.

### Performance and API surface

- Keep public surfaces minimal (`internal`/`private` default, `@_spi` for
  internal cross-module SPI); enable library evolution
  (`SWIFT_EMIT_MODULE_INTERFACE`) on binary frameworks and write DocC-compatible
  `///` comments on public entry points.
- Keep value types compact (≤ 3 words where practical) or backed by COW storage
  (`Array`, `String`); use `reserveCapacity` for known sizes and `lazy` for
  deferred work.
- Avoid unnecessary Objective-C bridging (`NSString`, `NSArray`) in hot paths;
  profile with Instruments before optimizing.

## Testing

- Unit tests are fast and deterministic; integration tests use real
  collaborators where affordable; XCUITest only for critical happy paths.
- Convert XCTest to Swift Testing in order of value: parameterized tests, async
  tests, then straight conversions. UI and performance (`measure {}`) tests stay
  in XCTest. Use `.xctestplan` for configurations and localizations.
- Coverage: `swift test --enable-code-coverage`; target behavior, not lines.

- Swift Testing (`@Test`, `#expect`, `#require`, `@Suite`, `@Test(arguments:)`,
  traits) for new test files on Swift 5.10+ / Xcode 16+; XCTest where the target
  already uses it or for UI tests. One framework per file (they coexist in the
  same target).
- A bug fix lands with a test that fails before the fix. Test names describe
  observable behavior and call the changed symbol directly.
- Write async tests with `async throws`; never use `DispatchSemaphore` or
  sleep-based waits — inject real awaits or deterministic `Clock`s.
- Prefer fakes > mocks > stubs; pin snapshot tests (`swift-snapshot-testing`) to
  a single device/OS/locale; run Thread Sanitizer (`TSan`) in CI to catch
  runtime data races.
- Pin a concrete simulator ID when building or running Apple-target tests; never
  rely on "active."

## Anti-patterns seen in this repo

<!-- FILL IN from your Swift style PRs. -->

- `// swiftlint:disable` for a whole file where a single line was the problem.
- Mixing Combine and async/await in one pipeline without a stated reason.
- Silencing owned-code concurrency warnings with `@preconcurrency import` or
  undocumented `@unchecked Sendable` / `nonisolated(unsafe)`.
- Wrapping `Task { await MainActor.run { ... } }` everywhere instead of
  isolating the owning type with `@MainActor`.
- `@unchecked Sendable` slapped on a type to silence a Swift 6 flip instead of
  isolating its state.
- `Result`-returning or completion-handler APIs added where `async throws`
  fits.
