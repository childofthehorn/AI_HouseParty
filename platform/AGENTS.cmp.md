# AGENTS.cmp.md — Compose Multiplatform

Additive to `../AGENTS.md`, `AGENTS.kotlin.md`, and `AGENTS.kmp.md`. Applies to
Compose UI that runs on more than one target (Android, iOS, desktop JVM, web).
Android-only Compose rules are in `AGENTS.android.md` and apply wherever the
Android target hosts the UI; iOS host rules are in `AGENTS.ios.md`. Build rules
are in `AGENTS.gradle.md`.

## Build and check

```bash
./gradlew ktlintCheck detekt
./gradlew :composeApp:testDebugUnitTest
./gradlew :shared:allTests
./gradlew :shared:linkDebugFrameworkIosSimulatorArm64   # when shared UI or resources changed
```

Render the change on every target it affects before calling it done. A single
inconclusive screenshot is not proof.

## CMP rules

- UI lives in `commonMain`. Use `androidMain`/`iosMain`/`desktopMain`/
  `wasmJsMain` only to bridge platform APIs (`UIViewController`, `Activity`,
  `java.awt.*`).
- Use JetBrains Compose artifacts in common code. No `androidx.activity.*`,
  `androidx.fragment.*`, or any Android-only Compose extension in `commonMain`.
- Do not mix Material2 (`androidx.compose.material.*`) and Material3
  (`androidx.compose.material3.*`) in one screen. Use Material3 unless the
  project is on Material2.
- Previews in common use `org.jetbrains.compose.ui.tooling.preview.Preview`, not
  the Android-only `androidx.compose.ui.tooling.preview.Preview`.
- Resources live in `commonMain/composeResources/` (`drawable/`, `font/`,
  `values/strings.xml`, `files/`) and are read through the generated `Res`:
  `painterResource(Res.drawable.logo)`, `stringResource(Res.string.title)`,
  `Font(Res.font.inter_regular)`. Never `R.drawable.*` in common code.
- Colors, type, shape, and dimensions come from the theme
  (`MaterialTheme.*` or the repo's design-system tokens), never raw alphas or
  `Color(0xFF...)`, except inside the theme definition. Prefer the design
  system's default dark mode over forcing dark.
- Blur and glass surfaces use a real blur material (for example Haze) with the
  correct light/dark theme, not a translucent alpha overlay.
- Do not cite another platform in comments or annotations. Describe the
  behavior.
- Keep the project's existing navigation (Compose Navigation, Decompose,
  Voyager) and DI. Do not add a second.

## Best practices

### Composition and state

- No side effects in composition. Use `LaunchedEffect`, `DisposableEffect`,
  `SideEffect`, `rememberCoroutineScope().launch { }`, or `snapshotFlow { }`.
- Key `remember` on every parameter the computation reads
  (`remember(userId) { ... }`). Key `LaunchedEffect` on every value it reads;
  `LaunchedEffect(Unit)` is almost always wrong when the effect depends on
  inputs.
- `mutableStateOf` is always inside `remember`, except as a hoisted parameter.
- Use `derivedStateOf` for values derived from multiple state reads, not as a
  general memo. Do not read `MutableState` outside composition without
  `snapshotFlow` or `derivedStateOf`.
- Write stateless first: `FooContent(state, onEvent)` in common, then a thin
  `FooScreen(viewModel)` that hoists it. Hoist state to the lowest common
  ancestor.
- Use `rememberSaveable` (with a `Saver` for custom types) for state that must
  survive configuration change or process death.
- Screen state comes from `androidx.lifecycle:lifecycle-viewmodel-compose`
  (multiplatform in 2.8+) or a plain class in `remember { }`. No manual
  singletons.
- UI state is `mutableStateOf` plus `remember`. `StateFlow` belongs in
  ViewModels and repositories and is collected into state at the screen edge.
- No `GlobalScope` near composition.

### Composable API

- Every reusable composable takes `modifier: Modifier = Modifier` as the first
  optional parameter, applies it to the outermost layout, and passes it through.
- `Modifier` order is semantic (`clickable` before or after `padding` changes
  behavior). Review reorderings.

### Performance

- Parameters are stable: `@Stable`/`@Immutable` data classes or stable types,
  and `kotlinx.collections.immutable` collections. Lambdas captured from
  unstable scopes defeat skipping.
- Lazy lists pass `key = { it.id }` and, for heterogeneous items,
  `contentType = { ... }`.
- No `listOf(...)`/`mapOf(...)` as default parameters; hoist `Modifier` chains
  built per item where possible.
- Prefer `BoxWithConstraints` over reading `LocalDensity`/`LocalConfiguration`
  where resize or rotation would cause jank.

### Layout, theming, and insets

- `MaterialTheme` wraps the app once near the root; nested themes are suspect.
  `isSystemInDarkTheme()` drives the `colorScheme`.
- `Scaffold` for top-level screens, with insets from `WindowInsets.*`
  (`safeDrawing`, `contentWindowInsets`, `Modifier.imePadding()`), not hardcoded
  dp. Android calls `enableEdgeToEdge()`; the iOS framework entry handles safe
  areas.
- Dynamic color is Android 12+ only; gate it behind a platform check or
  `expect`.

### Resources and localization

- Large binary assets go in `files/` and load with `Res.readBytes("files/...")`.
- Localize with `values-xx/strings.xml`; verify RTL (`values-ar/`) and
  `LocalLayoutDirection`.
- Resources must be bundled into every native framework. A
  `MissingResourceException` (often for a font) usually means Compose looked in
  the wrong framework's `compose-resources`. Confirm the sync into each one.
- Web resource loading is async; do not assume synchronous availability.

### Accessibility

- Interactive composables carry a `contentDescription` or
  `Modifier.semantics { }`; decorative images use `contentDescription = null`.
- Touch targets are at least 48.dp.
- Check contrast against the theme. Use `mergeDescendants = true` on card-like
  containers that should announce as one.

### Navigation

- Type-safe, serialization-based routes on Navigation 2.8+. Deep links and back
  handling are tested on every target; `BackHandler` is Android, and iOS
  swipe-back needs the nav library's support.

### Platform interop

- Android: `ComposeView` / `setContent { }` hosts Compose. `LocalContext` is
  `androidMain` only; inject what common code needs.
- iOS: entry is `ComposeUIViewController { App() }` shown from Swift. Embed
  UIKit with `UIKitView`/`UIKitViewController` and host Compose in SwiftUI via
  `UIViewControllerRepresentable`. Check keyboard, safe area, and gesture
  conflicts. `LocalLifecycleOwner` is multiplatform in lifecycle 2.8+; confirm
  the dependency before using it.
- Desktop: `application { Window(onCloseRequest = ::exitApplication) { App() } }`.
  Menu bars, tray icons, and multiple windows are `desktopMain` only. Wrap AWT
  `FileDialog` behind a common interface.
- Web: Wasm is the default for new projects, JS canvas is legacy. The
  `org.jetbrains.compose.web.dom.*` DOM API is a different tree from
  canvas-rendered Compose; do not mix them without intent.
- Platform UI escapes in common code use `expect @Composable fun` only when
  unavoidable.
- Bumping the Compose plugin, Compose compiler, or Kotlin is a coupled,
  deliberate change.

## Testing

- `compose.uiTest` (`androidx.compose.ui.test`) for common UI tests where
  supported; otherwise test state-holder classes in `commonTest`.
- Screenshot and golden tests are per target. Do not promise visual parity
  without verifying each one.
- Parity is judged visually. Render the same input on each platform and compare,
  grounded in the reference platform's actual code, not assumptions.
- Kotlin and KMP testing rules are in `AGENTS.kotlin.md` and `AGENTS.kmp.md`.

## Anti-patterns seen in this repo

- Android-only Compose imports in `commonMain`.
- `LaunchedEffect(Unit)` for an effect that reads props.
- Hardcoded alphas or hex colors in place of theme tokens.
- Translucent alpha used in place of a blur material.
- Fonts or images added to `composeResources/` without checking each native
  framework bundle.
- Parity "fixes" shipped without rendering both platforms.
