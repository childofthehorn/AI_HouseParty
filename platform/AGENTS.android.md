# AGENTS.android.md — Android / Jetpack Compose

Additive to `../AGENTS.md` and `AGENTS.kotlin.md`. Android-specific rules only.
Shared-code rules are in `AGENTS.kmp.md`, multiplatform UI rules in
`AGENTS.cmp.md`, and build rules in `AGENTS.gradle.md`.

## Build and check

```bash
./gradlew ktlintCheck detekt                # must pass
./gradlew :feature:<module>:testDebugUnitTest
./gradlew :composeApp:testDebugUnitTest     # Android side, per ../AGENTS.md
./gradlew assembleDebug                     # only if you touched build config
```

- Compile the affected variant (for example `:app:compileDevDebugKotlin`), not a
  guessed task. Plain-JVM modules have no `compileAndroidMain`.
- The `debug` source set merges into every `*Debug` variant, never release. Gate
  debug-only tooling so it cannot ship.
- "Gradle build daemon disappeared unexpectedly" on large builds is daemon OOM,
  not a compile error. Retry the module with `--no-daemon` and a right-sized heap.

## Jetpack Compose rules

- Composables are stateless and take a state object plus lambdas. Hoist state to
  the ViewModel.
- No business logic, no `LaunchedEffect` doing network calls, in a Composable.
- Composable bodies are side-effect-free. Effects go in `LaunchedEffect`,
  `DisposableEffect`, or `rememberCoroutineScope().launch`.
- `remember` keys cover every dependency; `LaunchedEffect` keys cover every value
  the effect reads. No `LaunchedEffect(Unit)` where a keyed dependency exists.
- `mutableStateOf` always lives inside `remember` (or `rememberSaveable`).
- Use `derivedStateOf` for values derived from multiple state reads and
  `remember(keys) { }` for simple memoisation.
- Collect ViewModel flows with `collectAsStateWithLifecycle()`, not
  `collectAsState()`.
- Every new component in `core/designsystem` needs a `@Preview` and must consume
  design tokens, never hardcoded `Color(0xFF...)` or `dp` values that duplicate a
  token. Theme from tokens, not raw alphas; honor the system theme and prefer the
  design system's dark mode over a force-dark shim.
- Use existing components before adding a new one. If you add one, note in the PR
  which existing component you considered and why it did not fit.
- `Modifier` is always the first optional parameter and is passed through.
- Lazy lists (`LazyColumn`, `LazyRow`, `LazyVerticalGrid`) pass `key = { ... }`
  and `contentType` where item kinds differ.
- Previews cover default, loading, empty, error, long content, RTL, and dark.
- User-facing text comes from string resources, never literals. Icons that act
  get a `contentDescription`; decorative ones get `null`. Add `semantics { }`,
  `Role`, `stateDescription`, and heading semantics where the control needs them.
- New navigation destinations use type-safe `@Serializable` routes, not strings.
- Use dynamic color (Android 12+) only where brand fidelity allows.

## Android rules

- A ViewModel exposes one `StateFlow<UiState>`. No `LiveData` in new code.
  `UiState` is an immutable `data class`, or a sealed hierarchy for screen states
  (`Loading | Success | Empty | Error`). Model user intents as a
  `sealed interface ScreenAction` handled by `onAction(...)`. One-shot effects
  (navigate, snackbar) use a separate `Flow<Effect>` only when they cannot be
  state; they are never part of the render state.
- Use `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), initial)`
  for derived state.
- No `Activity`, `Fragment` or `View` context held in a ViewModel or singleton.
  If you need a `Context`, inject the application context.
- Views collect flows inside `repeatOnLifecycle`, never in a bare
  `lifecycleScope.launch`.
- No `runBlocking` in UI code. Use `viewModelScope`, `lifecycleScope`, or
  `rememberCoroutineScope` as appropriate; never `GlobalScope`.
- No network or DB access in Activities, Fragments, or Composables. Go through a
  repository.
- A new permission in `AndroidManifest.xml` needs a stated reason in the PR.
- Single-Activity with Compose inside. Support predictive back (no overridden
  `onBackPressed`).
- Scattered `Build.VERSION.SDK_INT` checks go behind one feature-detection
  wrapper. OEM-specific workarounds (`Build.MANUFACTURER`/`MODEL`) are rare and
  carry a comment naming the OEMs and the behavior.

## Best practices

### Architecture and modules

- Domain and data contracts are pure Kotlin with no Android imports. Android
  types (`Context`, `Intent`, permissions, Services) stay in thin Android modules.
- Feature modules are vertical slices (`data/`, `domain/`, `ui/`). Cross-feature
  communication goes through `core/` or navigation, never feature-to-feature
  imports.
- Repositories return `Flow` with loading and error semantics (`Flow<Result<T>>`
  or a sealed data type), not null plus an exception.
- Kotlin-only in new modules. Wrap AndroidX Java types (such as
  `CompletableFuture`) at the boundary.
- Use the repo's DI framework (Hilt with KSP, Koin, or manual constructor
  injection). Never add a second one.

### Modern replacements

| Do not add in new code | Use |
| --- | --- |
| `LiveData`, `Observer` | `StateFlow` / `Flow` |
| RxJava | coroutines + `Flow` |
| `AsyncTask`, `Loader`, `HandlerThread` | coroutines |
| `SharedPreferences` | DataStore |
| `LocalBroadcastManager` | `Flow` or a callback interface |
| `JobScheduler` / `AlarmManager` for background work | WorkManager (`AlarmManager` only for user-visible exact timing) |
| Fragment-heavy navigation | Compose + Navigation 3 (or Navigation Compose 2.x if the project is on it) |
| Retrofit, Moshi, Gson | Ktor Client + `kotlinx.serialization` |
| Joda-Time | `kotlinx-datetime` |

### Persistence and security

- Room DAOs return `Flow<T>` or are `suspend`. Every schema bump has a migration
  and a migration test.
- DataStore for settings and small structured data; files for large data; scoped
  storage (MediaStore, SAF) for media and user files.
- Keys live in Android Keystore, hardware-backed when available.
  `EncryptedSharedPreferences` is effectively deprecated: use Tink or Keystore.
- No secrets in code, resources, or `BuildConfig`.
- `withContext(Dispatchers.IO)` only where the API is blocking; well-designed
  Flow APIs handle their dispatcher.
- Explicit network security config for clear-text and certificate pinning.
- WebViews: enable `javaScriptEnabled` only when needed and set
  `setAllowFileAccess(false)` / `setAllowContentAccess(false)`.
- Share files with `FileProvider`. Content providers state permissions and URI
  exposure explicitly.

### Background work, system integration, permissions

- WorkManager with constraints for deferred, guaranteed work. Foreground
  services declare `foregroundServiceType` (API 34+) and call `startForeground`
  within 5 seconds of `startForegroundService`.
- Exact alarms need `SCHEDULE_EXACT_ALARM` (Android 12+) and a user-visible
  reason.
- Notification channels exist before posting (API 26+); request
  `POST_NOTIFICATIONS` (API 33+) at a sensible moment.
- `exported="true"` is deliberate, with specific `<intent-filter>`s. Validate
  incoming intent and deep link data before acting. App Links use
  `android:autoVerify="true"` with Digital Asset Links.
- Request runtime permissions contextually, not at app start. Design the denial
  paths (rationale, hard denial, "don't ask again"). Foreground and background
  location are separate prompts.
- Widgets: Glance for new work, `RemoteViews` for legacy.

### Performance and release

- Measure cold start and scrolling with Macrobenchmark; generate baseline and
  startup profiles for features that affect startup.
- Keep main-thread work under a frame budget (16 ms at 60 Hz, 8 ms at 120 Hz).
  Chase ANRs: disk on main, network on main, lock contention.
- Load images with Coil, never raw `BitmapFactory.decode*` on large files.
- Use the Layout Inspector recomposition counts for sluggish UI. Mark stable
  parameter types (`@Immutable`/`@Stable`, immutable collections) where
  recomposition storms show up.
- `release` builds minify, shrink, and optimize with R8. ProGuard keep rules are
  narrow, never whole packages. Verify mapping files are uploaded.
- Keep `minSdk`/`targetSdk` current; do not hold `targetSdk` low to dodge
  scoped-storage or notification-permission compliance.
- Kotlin compiler is K2; use KSP, not kapt, where supported. Versions come from
  the catalog and the Compose BOM (`AGENTS.gradle.md`).

## Testing

- Paparazzi or screenshot tests for design system components. Compose UI tests
  (`createComposeRule`, `createAndroidComposeRule`) for interaction, with
  semantics-based queries.
- Unit-test ViewModels and domain logic as pure Kotlin.
- Instrumentation tests for DB migrations, DI graph assembly, and end-to-end
  flows. Robolectric when JVM tests need Android APIs. Espresso only for
  legacy View UI.
- Macrobenchmark for startup and scrolling.
- Kotlin testing rules, including the bug-fix rule, are in `AGENTS.kotlin.md`.

## Anti-patterns seen in this repo

<!-- FILL IN from your active formatting/style PRs. Paste the review comments you
     have found yourself leaving twice — those are the real rules. -->

- Mixed `Flow`/`LiveData` in the same feature. New code is `Flow`.
- Blocking calls inside `init {}` of a ViewModel.
- `Context` or `Activity` references in a ViewModel; `Activity` leaks through
  inner classes capturing `this`.
- A second DI framework alongside the existing one.
- Raw alphas or hex colors in feature code instead of design-system tokens.
- Reverting an `expect`/`actual` facade to take an Android-only shortcut.
- Cross-platform breadcrumbs ("matches iOS") in source comments or annotations.
  Describe the behavior instead.
