# AGENTS.golang.md — Go

Additive to `../AGENTS.md`. Applies to every `.go` file and `go.mod`.

## Build and check

```bash
gofmt -l .                                  # or goimports -l . — must print nothing
go vet ./...
go test -race ./...
golangci-lint run                           # if configured in this repo
```

Run `go mod tidy` after changing dependencies. Never push unformatted Go.

## Go rules

- Match the Go version declared in `go.mod`. Do not use language or stdlib
  features newer than the module's `go` directive.
- Standard library first (`net/http`, `database/sql`, `encoding/json`,
  `log/slog`, `context`, `errors`, `testing`). Every third-party dependency must
  earn its keep.
- Errors are values: return them, do not `panic`. Reserve `panic` for
  unrecoverable programmer bugs at init — never in libraries or request paths.
- Thread `ctx context.Context` as the first parameter of any function that does
  I/O, blocks, or can be cancelled. Never store `context.Context` in a struct.
- Every goroutine must have a clear lifetime and cancellation path. Data races
  are always bugs (`go test -race` is required).
- Parameterized SQL queries only — never build SQL with `fmt.Sprintf`.
- Never log secrets, tokens, or full request bodies. Never call `log.Fatal` or
  `log.Panic` inside request paths.
- `gofmt` / `goimports`, `go vet`, and `staticcheck` (or `golangci-lint`) must
  pass cleanly with no unexplained `_ = foo` silencers.

- Match existing patterns: if the repo uses `chi`, do not add `gorilla/mux`; if it
  uses `pgx`, do not switch to `database/sql`. No new web framework, ORM, or
  logger beside the established one.
- No unused imports, variables, or parameters. Packages have one clear purpose;
  design out circular imports rather than hiding them behind `internal/`.

## Best practices

### Idioms & types
- Keep local and package names short and lowercase (no underscores, no plurals;
  avoid grab-bag packages like `util`, `common`, `helpers`, `misc`). Exported
  identifiers get doc comments starting with the identifier name.
- Name receivers consistently per type (one or two letters of the type, never
  `this` or `self`).
- Make zero values useful (`var x Foo`) whenever practical; reserve `NewFoo()`
  for real initialization.
- Use `any` instead of `interface{}` (Go 1.18+) and `iota` enums paired with a
  `String()` method rather than raw integer constants.
- Use two-value type assertions (`x, ok := v.(Foo)`) unless panicking on a
  mismatch is explicitly intended.
- Reach for generics only for genuinely parametric code (collections, result
  helpers, constraints); prefer concrete types when they read clearer.
- Put module-private implementation details in `internal/`. Use functional
  options (`WithTimeout(d)`) only when a config struct is insufficient.
- Group related struct fields and keep rarely-changed ones first. On exported
  APIs, adding struct fields is compatible; removing or renaming is a break.
- Avoid `init()` functions that perform I/O or non-trivial setup; they obscure
  startup order and hurt testability.

### Error handling
- Wrap errors with boundary context using `%w` (`fmt.Errorf("parsing config %s: %w", path, err)`)
  so the chain stays intact; plain `%v` breaks unwrapping.
- Inspect errors with `errors.Is` and `errors.As` — never string-match error
  messages.
- Define sentinel errors (`var ErrNotFound = errors.New(…)`) for expected cases
  callers branch on, and custom error structs (`Error() string`) when callers
  need structured fields.
- Never log-and-return: either handle the error (log/recover) or propagate it.
- `defer` cleanup immediately after acquiring a resource. Remember `defer f(x)`
  captures `x` immediately while `defer func() { f(x) }()` evaluates at run time.

### Concurrency & context
- Keep code sequential by default; introduce goroutines only for a concrete
  concurrency requirement.
- Prefer `golang.org/x/sync/errgroup` (`errgroup.Group`) over manual
  `sync.WaitGroup` + error channels for fan-out with error propagation.
- Specify channel direction in signatures (`chan<- T`, `<-chan T`). Close
  channels from the sender only, and never close a channel twice.
- Use `sync.Mutex` by default; `sync.RWMutex` only when reads heavily dominate
  writes.

### Consumer-side interfaces
- Define interfaces at the point of use (consumer package), not alongside the
  implementation (producer package). One- or two-method interfaces are ideal.
- Accept interfaces, return concrete types. Do not export an interface for a
  type you only implement once.
- Embed structs sparingly for composition and watch for ambiguous promoted
  methods.

### HTTP servers & clients
- Build servers on `http.Handler` / `http.HandlerFunc` and standard middleware
  (`func(http.Handler) http.Handler`), composed with `net/http` (`ServeMux` on
  Go 1.22+) or a thin router (`chi`).
- Pass `r.Context()` to DB and downstream calls. Cap request bodies with
  `http.MaxBytesReader`, close them, and validate before reading large payloads.
- Handle `SIGTERM` with `http.Server.Shutdown(ctx)` and a deadline. Share one
  JSON/error response helper across handlers.
- Reuse a single `http.Client` (it pools connections) with an explicit `Timeout`
  or per-request context deadline. Always `defer resp.Body.Close()`, check
  `resp.StatusCode` before decoding, and stream or bound large responses instead
  of unbounded `io.ReadAll`.

### Database (`database/sql`, `pgx`)
- Always call context-aware methods (`QueryContext`, `ExecContext`,
  `QueryRowContext`).
- Call `defer rows.Close()` right after checking the `Query` error, and check
  `rows.Err()` after iteration.
- Model nullable columns with `sql.Null*` or pointers so zero values never
  masquerade as `NULL`.
- Keep transactions short with no network calls inside; `defer tx.Rollback()`
  immediately after `BeginTx`.
- Prefer `sqlc` or explicit SQL over ORMs so query plans remain visible.
  Checked-in forward-only migrations are Kitchen.

### Observability & logging
- Use `log/slog` (Go 1.21+) with structured key-value fields
  (`slog.Info("user created", "id", u.ID)`), redacting secrets at the logger.
- Emit metrics via `prometheus/client_golang` with low-cardinality labels only
  (never user IDs or request IDs); propagate `go.opentelemetry.io/otel` spans
  through `context.Context`.

### Modules & build hygiene
- Keep `go.mod` clean with `go mod tidy`. Pin direct dependencies and do not
  hand-edit `// indirect` lines.
- Treat `replace` directives in `go.mod` as temporary; remove them within a
  release cycle.
- Audit license, maintenance activity, and `go mod graph` footprint before
  adding a dependency.
- `vendor/` is a team choice; do not add or remove it unasked.
- Go-first dependency defaults (use the alternative only with a concrete reason):

  | Need | Default | Alternative |
  | --- | --- | --- |
  | HTTP server | `net/http` + `chi` | Gin, Echo, Fiber |
  | HTTP client | `net/http` | `go-retryablehttp`, `resty` |
  | JSON | `encoding/json` | `goccy/go-json` (measured perf) |
  | SQL | `database/sql` + `pgx` / `go-sql-driver/mysql` | `gorm`, `ent`, `bun` |
  | Query building | `sqlc` | `squirrel`, `goqu` |
  | Migrations | `golang-migrate`, `goose` | hand-rolled |
  | Logging | `log/slog` | `zap`, `zerolog` (perf-critical) |
  | Config | `flag` + env | `viper`, `koanf` |
  | CLI | `flag`; `cobra` for multi-command | `urfave/cli` |
  | Validation | explicit checks; `go-playground/validator` if tag-driven | custom reflection |
  | gRPC | `google.golang.org/grpc` + `protoc-gen-go` | Twirp |
  | UUIDs | `google/uuid` | never `satori/go.uuid` (abandoned) |
  | Concurrency helpers | `golang.org/x/sync` (`errgroup`, `singleflight`, `semaphore`) | hand-rolled |
  | Retry / backoff | `cenkalti/backoff/v4` | hand-rolled loops |

  Prefer `golang.org/x/...`, then well-maintained community libraries. Check last
  release and open-issue count first.
- Use build tags (`//go:build linux`) for platform splits, not feature flags.
  Commit `go generate` output (protobuf, `sqlc`, mocks).

### Performance
- Profile with `pprof` (CPU, heap, goroutine, mutex) before optimizing, and
  check heap escapes with `go build -gcflags='-m'` (small structs returned by
  value often beat pointers).
- Pre-allocate slices of known size (`make([]T, 0, n)`), use `strings.Builder`
  or `bytes.Buffer` for loop concatenation, avoid reflection in hot paths, and
  benchmark before adding `sync.Pool`.

## Testing

- Table-driven tests with `t.Run(name, …)` subtests; mark independent tests
  `t.Parallel()` (watch loop-variable capture on Go < 1.22).
- Use stdlib `testing` or `testify/require`; avoid BDD frameworks (`ginkgo`).
- Prefer hand-rolled fakes over mocks for collaborators you own; use `gomock`
  for large generated interfaces. Use `net/http/httptest.Server` for HTTP
  clients and `testing/fstest` for filesystem code.
- Store golden files in `testdata/` (regenerated via flag, not by hand) and add
  `BenchmarkX(b *testing.B)` for performance-contracted paths.
- Run `go test -race ./...` in CI, always. A bug fix lands with a test that
  fails before the fix.

## Anti-patterns seen in this repo

<!-- FILL IN from your Go style PRs. -->

- Reflection or struct tags driving behavior where a function call reads clearer.
- Third-party libs shadowing the stdlib on greenfield code (`logrus` over `slog`).
- Producer-side interfaces duplicating every struct 1:1.
- `init()` functions doing I/O, network setup, or hidden global wiring.
- Storing `context.Context` on structs or launching goroutines without a
  cancellation path.
- `panic` / `recover` in HTTP handlers used to simulate exceptions.
- Logging an error and also returning it up the call stack.
