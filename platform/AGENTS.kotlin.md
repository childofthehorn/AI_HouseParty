# AGENTS.kotlin.md — Kotlin (any target)

Additive to `../AGENTS.md`. Applies to every `.kt` / `.kts` file: Android, KMP,
Spring Boot, CLIs, and libraries. Target rules are in `AGENTS.android.md`,
`AGENTS.kmp.md`, `AGENTS.cmp.md`, and `AGENTS.spring.md`; build rules are in
`AGENTS.gradle.md`.

## Build and check

```bash
./gradlew ktlintFormat                      # fix formatting first
./gradlew ktlintCheck detekt                # must pass
./gradlew test                              # JVM modules; Android variants: see AGENTS.android.md
```

Never commit with `ktlintCheck` failing "because CI will format it". CI does not
format. CI fails.

## Kotlin rules

- No `!!`. If you believe a value cannot be null, encode that in the type or use
  `requireNotNull(x) { "why this cannot be null" }` with a real message. detekt
  enforces this; the pre-commit hook accepts `// allow-bang` on a line it must
  let through.
- No `runBlocking` outside tests and `main()`. Suspend functions all the way up.
  The one in `main()` gets a `// allow-blocking` comment so CI stays quiet.
- No `GlobalScope`. Use the injected scope (on Android, `viewModelScope`).
- Dispatchers are injected, never hardcoded: take a `CoroutineDispatcher`
  parameter (or a `DispatcherProvider`) so tests can substitute.
- Never swallow `CancellationException`. A `catch (e: Exception)` or
  `runCatching` around a suspend call must rethrow it.
- Prefer `sealed interface` for state, `data class` for payloads, `value class`
  for identifiers. A `String` userId is a bug waiting to be swapped with a
  `String` sessionId.
- Public API of a module needs KDoc on the entry points only. Do not KDoc
  private functions to satisfy a linter.
- No new `object` singletons holding mutable state. Use DI.

## Gradle rules

Full build, DSL, caching, and plugin rules live in `AGENTS.gradle.md`. Core
non-negotiables for Kotlin modules:

- Dependencies are declared in `gradle/libs.versions.toml` only. No inline
  `implementation("group:artifact:1.2.3")` in a module build file.
- No new Gradle plugin without Platform review. Plugins are Kitchen.
- Module build files stay boring: plugins block, the target's block (`android`,
  `kotlin`, `springBoot`), dependencies. Custom logic goes in a convention plugin
  under `build-logic/`.

## Best practices

### Language idioms

- `val` by default; `var` only when a binding must mutate.
- Use `data class` for value payloads (`equals`/`hashCode`/`toString`/`copy`),
  `sealed class`/`sealed interface` for closed states/results/events, and
  exhaustive `when` over sealed types without a defensive `else -> {}` catch-all.
- Prefer an existing in-project Kotlin primitive (URL decoding, typed analytics,
  lifecycle helpers) in `core/` or `commonMain` over `java.*` defaults.
- Use `object` only for stateless singletons; use `companion object` only when
  static-like access or factory methods are needed.
- Use scope functions semantically: `let` (transform nullable), `also` (side
  effect returning receiver), `apply` (configure returning receiver), `run`
  (compute with receiver), `with` (operate on receiver).
- Use extension functions for API shape and polymorphism-by-convention, not to
  hide side effects or dump unrelated utilities.
- Prefer non-null types, `?.`, and `?:` over null-check pyramids. Use `lateinit`
  only for DI targets or test setup, never where `by lazy` fits; pass
  `LazyThreadSafetyMode.NONE` on single-threaded hot paths.

### Type and API design

- Wrap primitive/string identifiers and units in `value class`; remember
  `typealias` is naming only and does not create a distinct type.
- Use `in`/`out` variance where semantically sound, `inline` + `reified` for
  type-token-free generics, and function types (`(Int) -> String`) over
  single-method interfaces unless a named SAM clarifies intent.
- Default module helpers to `internal`; treat `public` as a versioned contract.
  Treat deprecation on heavily-used symbols as advisory — do not delete out from
  under call sites without coordinated migration.
- Prefer default arguments over overloads, and named arguments at call sites
  when readability benefits.
- Apply `@JvmOverloads`, `@JvmStatic`, `@JvmField`, and `@JvmName` only when
  Java callers genuinely exist.
- Mark experimental APIs with `@RequiresOptIn`; never leak `@ExperimentalXxx`
  into stable public signatures.

### Coroutines and concurrency

- New async code is coroutines-first (`suspend fun` + `Flow`); do not introduce
  callbacks or futures. Bridge callback APIs once via `suspendCancellableCoroutine`.
- Use structured concurrency (`coroutineScope`, `supervisorScope`) for fan-out
  and let exceptions propagate normally.
- Route CPU work to `Dispatchers.Default`, blocking IO to `Dispatchers.IO`, and
  UI to `Dispatchers.Main` via injected dispatchers — no raw `Executors`.
- Prefer `Flow` over `Channel`; reserve `Channel` for hot, many-producer streams.
- Keep tight loops cancellation-cooperative with `ensureActive()` or `yield()`.

### Immutability, serialization, and error handling

- Prefer read-only collections (`List`, `Set`, `Map`) and construct incrementally
  with `buildList`, `buildSet`, and `buildMap`. Use `kotlinx.collections.immutable`
  (`persistentListOf`) when true immutability is required.
- Avoid `Array<T>` in public APIs unless interop requires it — expose `List<T>`.
- Keep domain logic pure and isolate IO at module edges.
- Use `kotlinx.serialization` with `@Serializable` and reuse one configured
  `Json { }` instance rather than instantiating per call.
- Return sealed `Result` hierarchies or typed errors for expected failures;
  reserve exceptions for programmer errors and invariant violations, and never
  throw bare `Exception("...")` or catch `Throwable`. Use `runCatching` only at
  exception-throwing boundaries and always rethrow `CancellationException`.

### Performance

- Avoid boxing in hot paths (`IntArray` over `Array<Int>`, primitive specializations).
- Use `inline` on higher-order functions taking lambdas in hot paths, with
  deliberate `crossinline`/`noinline`; do not `inline` non-lambda functions.
- Use `asSequence()` for long chains on large collections; stick to eager
  collection operations for short chains on small lists.

### Kotlin-first dependencies

Default to the Kotlin-first column. Use the Java alternative only with a
concrete reason (already the project standard, feature gap, performance or
maturity, framework lock-in) and say why in the PR. Wrap Java APIs behind a
Kotlin facade (extension functions, `suspend` bridges, typed results).

| Need | Kotlin-first default | Java alternative (only if warranted) |
| --- | --- | --- |
| Serialization / ad-hoc JSON | `kotlinx.serialization` | Jackson, Moshi, Gson |
| Date/time | `kotlinx-datetime` | `java.time.*` (fine on JVM-only) |
| HTTP client | the repo's one client (Ktor Client) | OkHttp, Retrofit, Apache HttpClient |
| HTTP server | Ktor Server, http4k | Spring MVC/WebFlux, Micronaut, Javalin |
| Async | `kotlinx.coroutines` + `Flow` | RxJava, Reactor, `CompletableFuture` |
| Immutable collections | `kotlinx.collections.immutable` | Guava `ImmutableXxx` |
| DI | the repo's existing DI (Koin, Kodein) | Dagger/Hilt (Android-only, codegen-heavy) |
| DB access | Exposed, SQLDelight, Ktorm | JPA/Hibernate, jOOQ, JDBI |
| Testing | Kotest, `kotlin.test`, MockK | JUnit 5 + AssertJ + Mockito |
| Logging | `kotlin-logging` | SLF4J directly |
| Result/error types | sealed `Result`, Arrow `Either` | checked exceptions, `Optional` |
| CLI parsing | Clikt, `kotlinx-cli` | picocli, Commons CLI |
| FP helpers | Arrow, only when actually needed | Vavr |

- `implementation` by default; `api` only when a type crosses the module boundary.
- Check `gradle/libs.versions.toml` for an existing library before adding one.
  New dependencies are a human decision (see `../AGENTS.md`).
- Flag duplicate roles and old Java libraries pulled in transitively that have
  a Kotlin replacement.

## Code generation rules

- Match the project: read existing code for naming, package layout, DI, HTTP
  stack, and test framework before writing. Do not introduce a new stack.
- Match the declared Kotlin version and targets; language features (context
  parameters, K2 behavior, value classes) vary by version.
- Idioms by default: data classes, sealed hierarchies, exhaustive `when`,
  extensions, named and default arguments.
- `internal` until proven otherwise; KDoc on public entry points of library
  modules.
- Expected failures are typed (sealed `Result`); no `throw Exception("...")`.
- Reflection (`::class.java`, `KClass.members`) stays out of `commonMain`; it
  is limited on Native/JS.
- Kotlin version bumps are coupled to compiler plugins (KSP, Compose,
  serialization, Spring); never bump incidentally.
- Tests ship in the same commit as the logic.

## Testing

- Unit tests for logic, Turbine for flows, `runTest` from
  `kotlinx-coroutines-test` for coroutines (never `Thread.sleep` or real delays).
- Use `kotlin.test` or Kotest for multiplatform modules; JUnit 5 where it is
  already the JVM-only standard.
- Prefer hand-written fakes over mocks for collaborators you own; use MockK when
  mocking Kotlin classes, `object`s, or suspending functions.
- Use property-based tests (Kotest property) or `kotlinx-benchmark` for core
  invariants and hot-path perf.
- New logic lands with behavior-focused tests in the same commit.
- A bug fix lands with a test that fails before the fix. No exceptions, and this
  is the one rule an agent may not "simplify".
- Do not delete or `@Ignore` a failing test to make CI green. Quarantining is a
  human decision, recorded in the PR.

## Anti-patterns seen in this repo

<!-- FILL IN from your active formatting/style PRs. Paste the review comments you
     have found yourself leaving twice — those are the real rules. -->

- Wildcard imports (`import foo.*`) — ktlint catches these; do not suppress it.
- `@Suppress` without a trailing comment explaining why and when it can go.
- Java-style null-check pyramids instead of `?.` / `?:` / `?.let`.
- Catch-all `else -> Unit` branches that defeat exhaustiveness on sealed types.
- Introducing a second library for an existing role (e.g., OkHttp + Ktor,
  Moshi + `kotlinx.serialization`).
- Shadowed extension functions that silently change resolution across imports.
