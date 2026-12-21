# AGENTS.kmp.md — Kotlin Multiplatform shared code

Additive to `../AGENTS.md` and `AGENTS.kotlin.md`. Applies to `shared/` (or
your KMP module). Shared UI rules are in `AGENTS.cmp.md`, Android actuals in
`AGENTS.android.md`, Swift consumption in `AGENTS.ios.md` and `AGENTS.swift.md`,
and build rules in `AGENTS.gradle.md`. Everything under `shared/` is Kitchen.

## Build and check

```bash
./gradlew ktlintCheck detekt
./gradlew :shared:allTests
./gradlew :shared:linkDebugFrameworkIosSimulatorArm64   # catches Swift-facing breakage early
```

Touching `shared/src/commonMain` means running the iOS framework link too.
Kotlin that compiles for Android can still break the Swift API. Some modules are
plain JVM, not KMP: confirm a module's declared targets before using a
source-set task such as `compileAndroidMain`.

## KMP rules

- `commonMain` contains no platform APIs. If you reach for `java.*`,
  `android.*`, `Foundation`, or `NSObject`, you are in the wrong source set.
  `java.io.File`, `Thread`, and `System.currentTimeMillis()` are the usual
  offenders.
- `expect`/`actual` pairs land together, in the same PR, with an `actual` for
  every declared target. Never merge an `expect` with one `actual`.
- `actual` signatures match the `expect` exactly: visibility, annotations,
  default values.
- Serialization is kotlinx.serialization with explicit `@SerialName` on every
  field that crosses the wire. Do not rely on property names — a rename becomes
  a production bug.
- Public shared API is designed for both callers: no Kotlin-only constructs in
  signatures that Swift will consume awkwardly (default args, sealed hierarchies
  without a mapped enum, suspend functions without a callback wrapper where
  needed).
- Any change to shared model shapes is a **Kitchen** change: two platforms and a
  server contract are downstream.
- Prefer existing shared primitives (lifecycle observer, URL decoding, typed
  analytics `track(...)`) over raw platform APIs. Grep `commonMain` and `core/`
  first.
- Keep existing `expect`/`actual` facades. They are deliberate platform seams;
  do not revert them for an Android-only shortcut.
- Reflection (`::class.java`, `KClass.members`) never appears in common code.

## Best practices

### Source sets

- Start in `commonMain`. Move code to a platform source set only at a real
  platform API boundary, and to the narrowest set that serves it.
- Share across a subset with intermediate sets (`appleMain`, `nativeMain`,
  `jvmAndAndroidMain`) rather than duplicating code across `androidMain` and
  `jvmMain`. The iOS targets share through `iosMain`.
- Use the default hierarchy template (default since Kotlin 1.9.20). Flag manual
  `dependsOn` calls that duplicate it.
- `androidMain` may use Java and Android APIs, but hoist pure logic to
  `commonMain`. Business logic that iOS will need never lives in `androidMain`.
- Do not import `android.*` into `commonMain`. Expose a common interface that
  Android implements with its `Context` captured at construction.

### expect/actual

- Use `expect`/`actual` only when a platform API is genuinely unavailable in
  common. Multiplatform libraries (kotlinx-datetime, kotlinx-io, Okio, Ktor)
  usually remove the need.
- Prefer `expect fun` over `expect class`. Prefer an interface plus a platform
  factory or DI binding over `expect class`, especially for anything touching IO.
- Prefer constructor injection over singletons.

### Concurrency

- `kotlinx.coroutines` everywhere; no `java.util.concurrent` in common.
- Kotlin/Native uses the new memory model: no `freeze()` or `@ThreadLocal` left
  over from the old one.
- `Dispatchers.Default` and `Dispatchers.IO` are available in common.
  `Dispatchers.Main` needs a platform loop; confirm the iOS app installs it.
- `Flow` is the common currency. Convert to `StateFlow`/`SharedFlow` at the
  boundary and wrap for Swift consumers (SKIE or a `FlowWrapper`).

### Data and networking

- `kotlinx.serialization` with `@Serializable`; one shared `Json { }` instance,
  for example `ignoreUnknownKeys = true; explicitNulls = false`.
- Storage: SQLDelight or Room KMP for relational data, Multiplatform Settings
  for key-value.
- Ktor Client is the HTTP stack. Inject the platform engine
  (`OkHttp`/`Darwin`/`Js`/`CIO`) from platform code, never hardcode it in common.
  Install `ContentNegotiation`, `Logging`, and `HttpTimeout`.
- Match the project's existing libraries (Koin vs Kodein, SQLDelight vs Room).
  Do not introduce a second one.

### iOS interop

- Public API consumed from Swift is Obj-C-compatible: no default constructor
  arguments, no inline/value classes in public signatures, no sealed hierarchies
  Swift cannot switch over exhaustively without a helper.
- Suspend functions become completion handlers in Swift and `Flow` becomes a
  stream only through a wrapper (SKIE, KMP-NativeCoroutines). No raw
  `Flow`-returning public API without one.
- `object` and `companion object` surface as `shared`/`Companion`. Expose a
  top-level function or named object where ergonomics matter.
- Set `baseName`, `isStatic`, and `binaryOptions["bundleId"]` on the iOS
  framework target.
- Compose resources (`composeResources/`) must be bundled into every native
  framework, or the app fails with `MissingResourceException`. See
  `AGENTS.cmp.md`.

### Build and publishing

- All versions live in `gradle/libs.versions.toml`, referenced by alias.
- Bumping Kotlin, Compose, or AGP is a deliberate, coupled change.
- Library modules that publish to Maven configure `publishing { }` and
  `androidTarget { publishLibraryVariants(...) }`. Public APIs carry KDoc, and
  use `kotlinx-binary-compatibility-validator` where the project does.
- Adding a JVM-only dependency to `commonMain` is a break on iOS even if Android
  tests pass.

## Testing

- `kotlin.test` in `commonTest` (`assertEquals`, `assertTrue`,
  `assertFailsWith`); `runTest` from `kotlinx-coroutines-test` for suspending
  code.
- Hand-written fakes in `commonTest`. MockK works on JVM/Android but not on
  Native.
- Run the tests for every target you can, not just the JVM one.
- Kotlin testing rules, including the bug-fix rule, are in `AGENTS.kotlin.md`.

## Anti-patterns seen in this repo

- An `expect` declaration with an `actual` on only the targets the author tested.
- `expect class` for something an interface plus DI would solve.
- Platform dependencies (`java.*`, `android.*`) leaking into `commonMain`.
- Wire models relying on property names instead of `@SerialName`.
- Raw `Flow` or default-argument constructors exposed to Swift.
- Bumping Kotlin, Compose, or AGP incidentally inside an unrelated change.
