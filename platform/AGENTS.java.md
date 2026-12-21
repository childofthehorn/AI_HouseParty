# AGENTS.java.md — Java

Additive to `../AGENTS.md`. Applies to every `.java` file. Spring Boot rules are
in `AGENTS.spring.md`.

## Build and check

```bash
./gradlew spotlessCheck test                # Gradle
./mvnw -B -ntp spotless:check verify        # Maven
```

Formatting is Spotless (google-java-format). Run `spotlessApply` before you push.

## Java rules

- Records for data carriers. Sealed interfaces for closed hierarchies, and on
  Java 21+ an exhaustive pattern-matching `switch` over them.
- `var` only when the type is obvious from the right-hand side.
- No `null` from public methods. Return `Optional<T>` for a value that may be
  absent and an empty collection for "none". Never `Optional` as a field or
  parameter.
- Immutable by default: `final` fields, `List.copyOf` / `Map.copyOf` for
  collections you hand out.
- No swallowed exceptions. Wrap checked exceptions in an unchecked domain
  exception with the cause attached. An empty `catch` needs a comment saying why.
- No `System.out`, `System.err` or `printStackTrace()` outside `main` and tests.
  Log with SLF4J placeholders (`log.info("user {}", id)`), not concatenation.
- Strong-typed identifiers (a record wrapping the value), same reasoning as
  Kotlin and Swift.
- No `new Thread(…)` and no static `ExecutorService`. Inject an `Executor`, or use
  virtual threads on Java 21+.
- `@SuppressWarnings` needs a trailing comment explaining why.

## Best practices

### Language idioms & records
- Use `record` for DTOs, request/response bodies, value objects, and immutable
  config carriers — not `class` with hand-written getters.
- Use `sealed interface` / `sealed class` + `permits` for closed hierarchies
  (commands, events, results), matched with exhaustive pattern-matching `switch`
  (Java 21+) instead of chained `instanceof` casts.
- Use text blocks (`"""..."""`) for SQL, JSON, and multiline strings.
- Use `var` for local variables only when the right-hand side makes the type
  obvious; keep public field types and method returns explicit.
- Prefer `List.of(...)` / `Map.of(...)` / `Set.of(...)` for small immutable
  literals and `List.copyOf` / `Map.copyOf` when returning collections.
- Collect streams with `.toList()` (Java 16+) instead of
  `.collect(Collectors.toList())`. Prefer a plain `for` loop over streaming two
  or three elements.
- Write explicit mappers (static factory methods, or MapStruct when already in
  use) instead of reflective copy helpers (`ModelMapper`, `BeanUtils`).
- Match existing Lombok usage (`@RequiredArgsConstructor`, `@Slf4j`)
  consistently, but still prefer `record` where Lombok boilerplate is not needed.

### Nullability & exceptions
- Return `Optional<T>` at API boundaries when absence is normal; never use
  `Optional` as a field, parameter, or collection element. Return empty
  collections instead of `null`.
- Extend a shared unchecked domain base exception with the original cause
  attached. Never catch `Exception` or `Throwable` broadly just to log and
  continue.

### Concurrency & virtual threads
- On Java 21+, prefer virtual threads (`Executors.newVirtualThreadPerTaskExecutor()`
  or Spring's `spring.threads.virtual.enabled=true`) over hand-tuned thread pools
  for blocking I/O.
- Flag manual `Executor` beans that undermine virtual threads, and avoid
  `synchronized` blocks around blocking I/O that pin carrier threads (use
  `ReentrantLock` when locking across I/O).
- Inject `Executor` instances rather than constructing `new Thread(…)` or
  holding static `ExecutorService`s.

### Logging
- Declare SLF4J loggers (`private static final Logger log = LoggerFactory.getLogger(Foo.class);`
  or Lombok `@Slf4j`) and format with `{}` placeholders, never string
  concatenation.
- Emit structured logs (JSON) in production, propagate correlation IDs via MDC,
  and never log secrets, tokens, or raw credentials.

## Build rules

- Gradle: dependencies in `gradle/libs.versions.toml`, same as Kotlin.
- Maven: versions live in the parent `<dependencyManagement>` or an imported BOM.
  Module `pom.xml` files declare no `<version>` for managed dependencies.
- No new build plugin without Platform review.

## Testing

- JUnit 5 and AssertJ (`assertThat(result).isEqualTo(…)`, not bare JUnit
  `assertEquals`). Mock only at boundaries you do not own.
- Testcontainers for the real database or broker, not an in-memory stand-in
  (do not test against H2 when production is Postgres).
- Size test JVMs appropriately (`-Xmx512m`/`1g` churns GC under Spring context
  loading, and ParallelGC is the wrong default on JDK 21).
- A bug fix lands with a test that fails before the fix.

## Anti-patterns seen in this repo

<!-- FILL IN from your Java style PRs. -->

- Static utility classes holding mutable state.
- `catch (Exception e) { log.error(…) }` and carry on, in a path that should fail.
- `Optional` used as a field or method parameter instead of a return type.
- `ModelMapper` / `BeanUtils` reflection copying between DTOs and entities.
- Using `record` for a JPA `@Entity` (JPA requires mutability and a no-arg constructor).
