# AGENTS.spring.md — Spring Boot (Java or Kotlin)

Additive to `../AGENTS.md` plus `AGENTS.java.md` or `AGENTS.kotlin.md`.

## Build and check

```bash
./gradlew check                             # or: ./mvnw -B -ntp verify
./gradlew bootRun                           # only if you touched config or wiring: it must start
```

## Spring rules

- Constructor injection only. No field `@Autowired`, no setter injection. In
  Kotlin, primary-constructor `val`s.
- Controllers are thin: validate (`@Valid` on the request DTO), call one service,
  map the result. No repository calls or business logic in a `@RestController`.
- Never return JPA entities from a controller. Map to response DTOs (records or
  data classes). The DTO is the wire contract: name JSON fields explicitly
  (`@JsonProperty` / `@SerialName`) on public APIs, so a rename is not a break.
- `@Transactional` goes on public service methods. Not on controllers, and never
  on private methods (the proxy ignores them).
- Configuration binds to `@ConfigurationProperties` records, not scattered
  `@Value`. Secrets come from the environment or a secret manager, never a
  committed `application*.yml`.
- Schema changes are Flyway or Liquibase migrations. No `ddl-auto=update` outside
  local. A shipped migration is never edited; add a new one. Migrations are
  Kitchen.
- One `@RestControllerAdvice` maps exceptions to `ProblemDetail`. No try/catch
  returning 500 inside controllers.
- Security config (`SecurityFilterChain`, token handling) is Kitchen. Keep it in a
  path `rooms.config.js` maps to Kitchen.
- Actuator exposes only `health` and `info` publicly.
- Kotlin: use the `kotlin-spring` and `kotlin-jpa` compiler plugins. Do not call
  blocking JDBC from a `suspend` handler without `Dispatchers.IO`.
- Spring Boot 3.x on Java 17+, `jakarta.*` not `javax.*`. No new work against
  Boot 2.x unless the project is pinned. A Boot major bump is its own tested change.
- Do not add a starter whose functionality is already present (for example
  `spring-boot-starter-web` next to `webflux`).
- One HTTP client (base rule). New code uses the repo's choice, `RestClient` or
  `WebClient`, not a new `RestTemplate`.

## Best practices

### Dependency injection & beans
- Single-constructor beans omit `@Autowired`; with multiple constructors, mark
  the preferred one. Keep injected fields `private final` (Java) or primary
  constructor `val` (Kotlin) — never `@Autowired lateinit var`.
- Use `@Component`, `@Service`, `@Repository`, `@Controller`, and
  `@Configuration` semantically.
- Break circular dependencies at the design level instead of hiding them with
  `@Lazy`.
- Prefer the minimal Spring module a consumer actually needs (e.g., `spring-web`
  for `@GetExchange`/`@PathVariable`) over `spring-boot-starter-web`, which
  pulls Tomcat into every downstream consumer.

### REST & API design
- Return typed DTOs or `ResponseEntity<T>` from `@RestController` methods —
  avoid raw `Map<String, Object>` / `Map<String, Any>`.
- Validate request DTOs with `jakarta.validation.*` (`@NotNull`, `@Size`,
  `@Email`) plus `@Valid` on the controller parameter. In Kotlin `data class`
  constructors, use the `@field:` target (`@field:NotNull`).
- Handle `MethodArgumentNotValidException` and typed domain exceptions in one
  `@RestControllerAdvice` returning RFC 7807 `ProblemDetail`. Use
  `ResponseStatusException` only for simple controller-local status throws.
- Respect `Accept` headers for content negotiation and keep serialized output
  locked to golden-fixture tests — never reshape a wire contract for one caller.
- Match the service's existing package layout (`controller/`, `service/`,
  `repository/`, `domain/` or `model/`, `config/`, `dto/`). Do not invent a new one.
- Map entity to DTO with an explicit mapper: a static factory or MapStruct
  (Java, when already in use), an extension function `Entity.toResponse()` (Kotlin).
- Domain exceptions extend one shared base (`AppException`; a `sealed class` in
  Kotlin) and are mapped to status in the advice. Never catch `Exception` broadly
  to swallow it: log context and rethrow or map to a typed exception.
- Serialized output is a contract: golden-fixture tests are the source of truth.
  Secrets resolve server-side and are never returned to clients.

### WebFlux & reactive
- Never mix Spring MVC (`spring-boot-starter-web`) and WebFlux
  (`spring-boot-starter-webflux`) controllers in the same app.
- In WebFlux, return `Mono<T>` / `Flux<T>` (Java) or `suspend fun` / `Flow<T>`
  via `kotlinx-coroutines-reactor` and `coRouter { }` (Kotlin). Respect
  backpressure (no `.collectList()` on unbounded `Flux`) and never call
  `.block()` outside tests.
- Router functions (`RouterFunction`, `coRouter { }`) and annotated controllers
  are both fine: match the project's existing style.
- Do not run blocking JPA/JDBC in a reactive handler. Use R2DBC or reactive Mongo,
  or offload with `Schedulers.boundedElastic()`.
- Do not mix JPA and R2DBC against the same datasource. For R2DBC, use
  `ReactiveCrudRepository` / `CoroutineCrudRepository` and `TransactionalOperator`
  or `@Transactional` on reactive/`suspend` methods.

### JPA, Hibernate & persistence
- Entities are mutable classes with a no-arg constructor (not Java `record`s or
  Kotlin `data class`es). Base `equals`/`hashCode` on ID only (or Lombok
  `@EqualsAndHashCode(onlyExplicitlyIncluded = true)`), and keep `id` nullable
  before persist (`Long? = null` in Kotlin).
- Repositories extend `JpaRepository<T, ID>` (or match existing jOOQ/QueryDSL).
  Use derived queries for simple lookups, `@Query` JPQL for complex joins, and
  `nativeQuery = true` only when vendor-specific SQL is required.
- Prevent N+1 queries with `@EntityGraph`, `JOIN FETCH`, or `@BatchSize`. Avoid
  `LazyInitializationException` by fetching what the use case needs inside the
  transaction or returning a DTO projection.

### Transactions
- Annotate public service methods (not repositories or controllers); mark read
  paths `@Transactional(readOnly = true)`.
- Keep transactions short — never make remote HTTP or message-broker calls
  inside an open transaction.
- Use class-level `@Transactional` only after confirming every public method
  belongs in a transaction.

### Configuration & security
- Group 2+ related settings into a `@ConfigurationProperties` record (Java) or
  `data class` (Kotlin) registered via `@EnableConfigurationProperties` or
  `@ConfigurationPropertiesScan`.
- Keep base `application.yml` to safe defaults; split environment overrides into
  profiles (`application-dev.yml`, `application-prod.yml`) or
  `spring.config.import=optional:...`.
- Configure Spring Security with a functional `SecurityFilterChain` bean
  (`WebSecurityConfigurerAdapter` is removed in Security 6) and
  `@EnableMethodSecurity` + `@PreAuthorize`.
- Encode passwords with `BCryptPasswordEncoder` or Argon2 (never
  `NoOpPasswordEncoder`). Keep CSRF on for session apps and disable only for
  stateless token APIs. Configure CORS centrally via `CorsConfigurationSource`
  (not sprinkled `@CrossOrigin`). Validate JWTs with
  `spring-boot-starter-oauth2-resource-server`, not hand-rolled parsers.

### Kotlin + Spring specifics
- Always apply `kotlin("plugin.spring")` (all-open for `@Component`,
  `@Configuration`, `@Transactional`, `@Async`, `@Cacheable`) and
  `kotlin("plugin.jpa")` when using JPA; without `plugin.spring`, proxies
  silently no-op on final classes.
- Enable `-Xjsr305=strict` so Spring's Java nullability annotations are honored
  by the Kotlin compiler.
- Never call `runBlocking { }` on a request thread — it deadlocks under load.
  Use `coroutineScope { }` for structured fan-out, and dispatch blocking JDBC or
  I/O onto `Dispatchers.IO` (or `Schedulers.boundedElastic()`) from `suspend` /
  reactive handlers.
- On Java 21+ with Spring MVC 6, `spring.threads.virtual.enabled=true` runs
  blocking controllers and `suspend fun` handlers on virtual threads.

### Kotlin coroutines and Jackson
- Convert with `kotlinx-coroutines-reactor` (`awaitSingle()`, `asFlow()`,
  `asFlux()`). Do not mix `Mono<T>` and `suspend fun` in one file without cause;
  prefer coroutines when the project already uses them.
- `suspend fun` controllers need Spring MVC 6 or WebFlux. Confirm the runtime
  supports them. Let exceptions propagate out of `coroutineScope { }`.
- Request DTO fields are non-null with the `@field:` constraint target. Rely on
  `jackson-module-kotlin` for null handling, not `Optional<T>`.
- Public service methods declare their return type. Entities keep `val` fields
  except where JPA dirty-checking needs `var`; regular classes, `equals` on id.
- Declare large feature-internal helpers `internal` so cross-module ABI changes do
  not ripple. Treat deprecation on a heavily-consumed symbol as advisory.
- Log with `LoggerFactory.getLogger(javaClass)` or `KotlinLogging`. No `println`.

### Build
- Duplicated `-Xjsr305=strict`, `maxParallelForks` and test `jvmArgs` go in a
  convention plugin (see `gradle-agent`), preserving current behavior verbatim.
- `bootJar` is the default in Boot 3.x. Do not hand-configure `bootRun` JVM args
  without need.
- Remove unused test dependencies (for example a mock-HTTP library nothing imports).

### Observability & packaging
- Curate Actuator web exposure (`health,info` publicly; `metrics,prometheus` on
  an internal management port only — never `*` in production).
- Record Micrometer metrics with low-cardinality tags only (never user IDs or
  request IDs); wire `micrometer-tracing` with OTel/Brave/Zipkin for distributed
  traces.
- Package with `bootJar` and Cloud Native Buildpacks (`bootBuildImage`) or a
  layered-jar distroless `Dockerfile`. For GraalVM native images, add reflection
  hints (`@RegisterReflectionForBinding`) for proxies, custom serializers, and
  JPA entities.

## Testing

- Slice tests (`@WebMvcTest`, `@WebFluxTest`, `@DataJpaTest`, `@JsonTest`) for
  one layer. `@SpringBootTest` for a few end-to-end paths, not every test.
- Match the mocking annotation to the stack and Boot version: `@MockitoBean`
  (Boot 3.4+) or `@MockBean` in Java; `@MockkBean` / `@MockK` (`springmockk`) in
  Kotlin.
- A new `@RestController` method gets a `@WebMvcTest` case, a new `@Service`
  method a unit test with mocked collaborators.
- Assertions: AssertJ (Java and Kotlin) or Kotest. No bare `assertEquals`.
- Use Testcontainers + `@DynamicPropertySource` against the real database or
  broker, not H2 when production is Postgres. Remove unused test dependencies.
- Size the test JVM heap before blaming slow Spring context loads
  (`-Xmx512m`/`1g` churns GC; avoid ParallelGC on JDK 21).

## Anti-patterns seen in this repo

<!-- FILL IN from your service style PRs. -->

- Lombok `@Data` on JPA entities: breaks `equals`/`hashCode` and lazy loading.
- A `@Service` that only forwards to a repository.
- Kotlin `data class` or Java `record` used as a JPA `@Entity`.
- `@Transactional` on a `final` Kotlin class without `kotlin("plugin.spring")`
  (silently no-ops).
- `runBlocking { }` inside a request-handling path.
- Mixing JPA and R2DBC against the same datasource.
