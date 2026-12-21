# AGENTS.gradle.md — Gradle builds (Kotlin DSL)

Additive to `../AGENTS.md` and `AGENTS.kotlin.md` (whose Gradle section holds the
non-negotiables and points here). Applies to every `build.gradle(.kts)`,
`settings.gradle(.kts)`, `gradle.properties`, `libs.versions.toml`, and
`build-logic/` change. Target-specific build rules sit in `AGENTS.android.md`,
`AGENTS.kmp.md`, `AGENTS.cmp.md`, `AGENTS.spring.md`, and `AGENTS.java.md`.
Plugin, dependency, and root-manifest changes are Kitchen: they need a human
asking for them and a named reviewer.

## Build and check

```bash
./gradlew --version                         # must show the pinned wrapper version
./gradlew ktlintCheck detekt                # must pass
./gradlew help --configuration-cache        # configuration-cache sanity
./gradlew <task> --scan                     # before claiming a performance win
```

- Run the variant task for the module you changed (for example
  `:app:compileDevDebugKotlin`). Plain-JVM modules have no `compileAndroidMain`.
- "Gradle build daemon disappeared unexpectedly" is daemon OOM, not a compile
  error. Retry the module with `--no-daemon` and right-size the heap.
- Show proposed build files for sanity-check; do not commit until asked.

## Gradle rules

- Kotlin DSL (`.gradle.kts`) for all new modules. Convert Groovy module by
  module, leaves first, never big-bang.
- Every version and coordinate comes from `gradle/libs.versions.toml`, referenced
  by alias. No hardcoded versions in module scripts, no second source of truth
  (`Versions.kt`, `ext { }`).
- Plugins use the `plugins { }` DSL with `alias(libs.plugins.x)`. No
  `buildscript { classpath }` for modern plugins, and do not mix application
  styles across modules.
- Shared logic lives in typed convention plugins in a composite `build-logic/`
  (or `buildSrc` for small builds). No `apply from:` scripts, and no
  `subprojects { }` / `allprojects { }` doing real configuration.
- Wrapper files (`gradle-wrapper.jar`, `gradle-wrapper.properties`, `gradlew`,
  `gradlew.bat`) are committed and pin the version. Use `-bin.zip`, not `-all`,
  unless sources are needed.
- Declare the JDK toolchain (`kotlin { jvmToolchain(21) }` or
  `java { toolchain { ... } }`). Never rely on `JAVA_HOME`.
- Use lazy task APIs: `tasks.register<T>("x")` and `tasks.named("x")`, never
  `create` / `getByName`. Custom tasks are typed classes in `build-logic/` with
  declared inputs and outputs; add `@CacheableTask` when the output is a pure
  function of the inputs.
- No `afterEvaluate { }` unless a plugin demands it, with a comment saying which.
- `implementation` by default; `api` only for types in the module's public
  signatures, with a comment. `compileOnly` for compile-time annotations,
  `runtimeOnly` for drivers and log backends. Never `compile`/`testCompile`.
- Align coupled libraries with BOMs (`implementation(platform(libs.compose.bom))`).
- No secrets in `gradle.properties`, build scripts, or committed env files. Local
  tokens go in `~/.gradle/gradle.properties`; CI uses env vars or a secrets
  manager. Signing credentials are never committed.
- No `mavenLocal()` in production builds, no `*Internal` Gradle APIs in plugins.

## Best practices

### Version catalog

- Keys are lowercase with hyphens; dots in keys become `.` accessors
  (`libs.kotlinx.coroutines.core`).
- `[versions]` for shared version numbers (`version.ref`), `[libraries]` for
  coordinates, `[bundles]` for groups used together, `[plugins]` for plugin IDs.
  Libraries governed by a BOM omit the version.
- A second catalog (for example `testLibs`) is declared in `settings.gradle.kts`
  only with a reason.
- Check the catalog for an existing library before adding one. Never hand-edit
  resolved versions in modules.
- Kotlin, AGP, Gradle, KSP, and the Compose plugin are coupled. Check the
  compatibility matrix before bumping any of them, and bump them as one change.

### Build logic layout

- Prefer composite `build-logic/` (`includeBuild("build-logic")`) over `buildSrc`
  once the build is large: it invalidates less and can split into modules
  (`build-logic:kotlin`, `build-logic:android`).
- Name convention plugins by role (`my.kotlin-library`,
  `my.android-application`). Put compiler args, `maxParallelForks`, test
  `jvmArgs`, repository declarations, `compileSdk`/`minSdk`/`targetSdk`, and
  shared `android { }` blocks there.
- When consolidating duplicated config into a plugin, preserve each module's
  current behavior verbatim and fix anomalies as separate, attributable changes.
- Module paths are colon-prefixed and kebab-case (`:feature:account-settings`).
  Dependencies point from features to core, never feature to feature. Enforce
  with a build-logic test or the `com.autonomousapps.dependency-analysis` plugin.
- `pluginManagement { repositories { ... } }` and
  `dependencyResolutionManagement` live in `settings.gradle.kts`. Add
  `content { includeGroup / includeGroupByRegex }` filters to non-Central
  repositories so they stop answering every transitive lookup.

### Properties

- `gradle.properties` baseline, sized from a real profile:

  ```properties
  org.gradle.jvmargs=-Xmx4g -XX:+UseParallelGC -Dfile.encoding=UTF-8
  org.gradle.parallel=true
  org.gradle.caching=true
  org.gradle.configuration-cache=true
  kotlin.code.style=official
  ```

- Read `-P` properties through `providers.gradleProperty(...)` or
  `findProperty(...)`; pass system properties with `-D`.
- Avoid `ext { }`. Use typed extensions (`the<MyExtension>()`), the catalog, and
  convention plugins.

### Configuration and build speed

- Measure first: `--scan` (Develocity), `--profile`
  (`build/reports/profile/`), and `./gradlew help --scan` for configuration
  overhead alone. Report the top offenders and expected impact; revisit after.
- Typical order of impact: configuration cache, build cache (local and remote),
  parallel execution, incremental compilation, K2, right-sized daemon heap.
- Code at build-script scope runs on every configuration. Put expensive work in
  tasks, not configuration.
- Configuration-cache compatibility: tasks do not read `System.getenv()` or
  `System.getProperty()` at execution time, do not hold `Project`, and use
  `Property<T>` / `Provider<T>` / `ListProperty<T>`. Test with
  `--configuration-cache --configuration-cache-problems=fail`.
- Fix a flaky cached task; do not disable the build cache.
- Keep the module graph shallow, remove unused dependencies, and prefer narrow
  transitive graphs. `--write-verification-metadata` records checksums for
  supply-chain safety.

### Android and KMP build options

- Android: `android.useAndroidX=true`, `android.nonTransitiveRClass=true`,
  `android.enableJetifier=false` once fully AndroidX, `buildConfig` generation
  off where unused, KSP instead of KAPT, R8 full mode. Every `buildFeatures`
  flag has a build cost.
- KMP: use the default hierarchy template; no hand-wired `dependsOn` unless
  overriding it. Platform dependencies go in the matching source set
  (`commonMain.dependencies { }`, `iosMain.dependencies { }`). Verify the
  `-metadata` publication when publishing a library.
- Compose Multiplatform adds the `org.jetbrains.compose` plugin and resources
  configuration alongside the `kotlin { }` block.
- Spring: the Boot plugin owns `bootJar`/`bootRun` and dependency management;
  keep the application module separate from plain library modules.

### CI

- Share a remote build cache between CI and developers.
- Use `--no-daemon` in single-shot containers; bound parallelism with
  `--max-workers`.
- Do not run `./gradlew clean build` by default; clean only with a stated reason.
- Split tests across agents, tagging slow and flaky suites.
- Declare build prerequisites, JDK version, and common tasks in the README or
  `docs/BUILD.md`, with owners for `build-logic/` and the catalog.

## Testing

- Build-logic changes ship with a verification run: the affected modules build
  and test green, and a before/after `--scan` or `--profile` when the claim is
  speed.
- Convention-plugin logic worth testing uses Gradle TestKit.
- Verify an unchanged-behavior refactor by comparing resolved dependencies
  (`./gradlew :module:dependencies`) before and after.
- Kotlin testing rules are in `AGENTS.kotlin.md`.

## Anti-patterns seen in this repo

- Repository declarations, compiler args, and test JVM settings duplicated across
  modules with drift (mismatched plugin versions, a repo present in only some).
- Hardcoded versions in a module script next to a catalog entry for the same
  library.
- Configuration cache or build cache switched off "because it was flaky".
- `./gradlew clean build` as the default CI command.
- Tasks without declared inputs or outputs, rerun on every build.
- Jetifier or KAPT left on after the codebase and libraries moved on.
- Plugin versions drifting between modules.
- A convention-plugin consolidation bundled with unrelated behavior fixes.
