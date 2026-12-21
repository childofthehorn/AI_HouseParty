# AGENTS.ios.md — iOS apps: SwiftUI / UIKit / Xcode

Additive to `../AGENTS.md` and `AGENTS.swift.md`. iOS app rules only.

## Build and check

```bash
swiftformat --lint . && swiftlint --strict
xcodebuild test -scheme App -destination 'platform=iOS Simulator,name=iPhone 16'
```

Pin a concrete simulator ID when building or running locally; do not rely on
"active."

## iOS rules

### SwiftUI rules

- Views are small and take their data in. No networking in a `body`.
- New design system components need a `#Preview` and must use tokens from the
  shared style layer, not literal colors or spacings.
- `@StateObject` at ownership, `@ObservedObject` when passed in. Getting this
  backwards causes the bugs nobody can reproduce.
- For `@Observable` types (iOS 17+): `@State` at ownership, a plain property
  when passed in, `@Bindable` when the child needs bindings.
- Async work tied to a view's lifetime goes in `.task {}`, which cancels on
  disappear. Not `onAppear { Task { … } }`.

### UIKit rules

- A view controller owns layout and view lifecycle. Networking, persistence and
  business logic live in a view model or service it is handed.
- No new storyboards. New screens are programmatic UIKit, or SwiftUI hosted in
  a `UIHostingController`. Existing storyboards stay until their screen is
  rebuilt.
- Auto Layout via `NSLayoutConstraint.activate`, with
  `translatesAutoresizingMaskIntoConstraints = false`. No frame math in
  `layoutSubviews` without a measured reason.
- Escaping closures that can outlive the controller capture `[weak self]`.
  Delegates are `weak`.
- New table and collection views use diffable data sources, not `reloadData()`
  plus index bookkeeping.
- Keep the bridges thin: `UIHostingController` for SwiftUI in UIKit,
  `UIViewRepresentable` / `UIViewControllerRepresentable` for UIKit in SwiftUI.

### Code generation rules

- Match the target: deployment target, Swift version and mode, UI framework
  (UIKit / SwiftUI / hybrid), navigation, persistence, networking layer and DI
  pattern. Do not parachute SwiftUI into a UIKit + Objective-C codebase for one
  screen without discussion.
- New async code uses `async`/`await` + actors + `Task`; `DispatchQueue` only at
  legacy boundaries; `@MainActor` on UI-touching types.
- No third-party dependency for what the SDK does (`URLSession` before
  Alamofire, `AsyncImage` before an image library for simple cases).
- Every feature ships with unit tests, plus a UI test for the happy path.
- Guard newer SDK calls with `#available`; never hardcode OS-version assumptions.
- No method swizzling in new code without a justifying comment and a rollback
  path. No `performSelector` or KVO where a modern API exists.

### Xcode project

- Build settings live in `.xcconfig` files, not the project editor. `.xcconfig`
  files are Kitchen.
- Swift rules, dependencies and testing are in `AGENTS.swift.md`.

## Best practices

### SwiftUI state, Observation, and performance

- Prefer Observation (`@Observable`, `@State`, `@Bindable`, `@Entry`) on
  iOS 17+ instead of new `ObservableObject` / `@Published` boilerplate.
- Keep `body` pure and cheap; move side effects and derivations to `.task`,
  `.onAppear`, or the view model.
- Use stable IDs in `ForEach` and `LazyVStack` / `LazyHStack` / `LazyVGrid` for
  long lists; keep `#Preview` blocks compiling with realistic states.
- Bake in accessibility and localization: `.accessibilityLabel` /
  `accessibilityTraits`, Dynamic Type, Dark Mode, color-independent status,
  ≥ 44 pt hit targets, and String Catalogs (`.xcstrings`) / `LocalizedStringKey`
  instead of hardcoded user-facing strings.
- Leave stable `@Published` pipelines alone; use `@Observable` in new code.
- Handle real UI states explicitly: loading, empty, error (actionable message),
  and success.

### UIKit lifecycle, layout, and diffable data sources

- Call `super` in lifecycle overrides (`viewDidLoad`, etc.) and always reuse
  cells via `dequeueReusableCell`.
- Pair `UICollectionView` compositional layouts with diffable data sources and
  `UIContentConfiguration` for modern lists.
- Avoid competing Auto Layout constraints; set priorities deliberately and use
  `setNeedsLayout` / `layoutIfNeeded` purposefully.
- Validate `IBOutlet` / `IBAction` connections in legacy storyboards; avoid
  `performSelector:` and legacy KVO where type-safe Swift APIs exist.

### Navigation and deep linking

- Use `NavigationStack` with typed `navigationDestination(for:)` and
  `NavigationSplitView` on iOS 16+ (migrate off deprecated `NavigationView`
  deliberately); use Coordinators in UIKit or hybrid apps for testable routing.
- Handle Universal Links, `onOpenURL`, `NSUserActivity`, and App Intents with
  strict input validation — never dispatch dynamic selectors from URL inputs.
- Gate debug-only deeplinks and test harnesses behind compilation flags (e.g.
  `#if DEBUG || TEST || RELEASE_DEBUG`).

### Persistence, Keychain, and UserDefaults

- Store secrets and tokens only in the Keychain (behind a typed wrapper) or an
  encrypted store — never in `UserDefaults`, plists, or unprotected memory.
- Keep `UserDefaults` for small preferences only; never store large payloads or
  treat it as a database.
- Never run large Core Data / SwiftData fetches on the main thread; use
  `NSFileCoordinator` and App Groups for app/extension shared files.
- Cross-app SSO across separate Apple org accounts cannot use same-Team-ID
  Keychain sharing — use OIDC against the shared backend plus Associated Domains
  / shared web credentials.

### Persistence choices

- New apps with simple schemas may use SwiftData (`@Model`, `ModelContainer`);
  existing Core Data stacks stay and migrate incrementally via the shared store.
  GRDB / SQLite only when Core Data or SwiftData is a poor fit.
- Wrap Keychain access in a typed helper. Use App Groups
  (`UserDefaults(suiteName:)`, shared container URLs) for app/extension sharing.

### Networking and background tasks

- Default to `URLSession` + `async`/`await` + `Codable` (or
  `swift-openapi-generator`); skip third-party networking or image libraries
  when `URLSession` or `AsyncImage` suffices.
- Use `BGTaskScheduler` (`BGAppRefreshTask`, `BGProcessingTask`) and background
  `URLSession` configurations instead of deprecated background fetch; treat
  silent pushes (`content-available: 1`) as rate-limited and best-effort.
- Certificate pinning goes through
  `URLSessionDelegate.urlSession(_:didReceive:completionHandler:)`. Use
  `UNUserNotificationCenter` categories and actions for inline responses, and
  ask provisional authorization for first-run quiet notifications.
- Keep ATS enabled (document any exceptions); store Combine `AnyCancellable`s
  so subscriptions do not immediately deallocate.

### Objective-C, Swift, and C interop

- Add nullability annotations (`NS_ASSUME_NONNULL_BEGIN`/`END`, `_Nullable`,
  `_Nonnull`) to every Objective-C header consumed from Swift so imports never
  become crash-prone `Type!`.
- Shape Swift imports with `NS_SWIFT_NAME`, `NS_NOESCAPE`, and
  `NS_REFINED_FOR_SWIFT`; apply `@objc` / `@objcMembers` only where Objective-C
  visibility is required.
- Keep Core Foundation (`Unmanaged`) and unsafe pointer usage short-lived inside
  safe Swift wrappers; guard newer SDK calls with `#available` and never ship
  beta-only APIs unguarded.

### Privacy, permissions, and security

- Keep Privacy Manifests (`NSPrivacyAccessedAPITypes`) accurate for all system
  APIs and SDKs; request ATT (`ATTrackingManager`) before IDFA or cross-app
  tracking.
- Request permissions just-in-time with clear context; minimize collected data,
  never log PII, scrub crash reports, and audit entitlements (App Groups, Push,
  Associated Domains, Sign in with Apple).
- Auto-increment build numbers in CI and upload dSYMs for crash symbolication.

### Distribution hygiene

- Manage version and build numbers in CI; upload symbols for symbolication.
- Keep Privacy Manifest declarations matching actual API use; keep screenshots
  and localized App Store metadata current.
- Do not ship beta-only APIs. Raise the deployment target only after checking
  user-base analytics.

### Legacy codebases

- Get the project building on the current Xcode and tag the baseline before
  anything else. Treat warnings as errors in CI; drive warnings to zero.
- Capture behavior in tests before modernizing logic. Modernize at the seams:
  new screens in SwiftUI via `UIHostingController`, new services in Swift with
  `@objc` bridges, one Objective-C class at a time.
- Migrate CocoaPods to SPM where possible. Preserve header comments that explain
  why odd code exists.

### Memory and main-thread hygiene

- Keep synchronous disk reads, large JSON parses, and large image decodes off
  the main thread; avoid main-thread `UIImage(contentsOfFile:)` for large
  assets.
- Prevent retain cycles in both Objective-C blocks (`__weak`) and Swift closures
  (`[weak self]`); honor `UIApplication.didReceiveMemoryWarningNotification`.
- Batch Core Animation / layout passes and profile with Instruments (Time
  Profiler, Allocations, Leaks, Core Animation) instead of guessing.

### CMP-hosted / KMP parity defaults

- When hosting shared Compose Multiplatform UI via `ComposeUIViewController`,
  read Android / `commonMain` Compose as the source of truth and mirror its
  precedence; reserve native Swift for the iOS host, platform integrations, and
  CMP gaps (e.g. native bottom sheets/modals).
- Wire real platform integrations (Keychain tokens, dispatched analytics, exact
  production SDK product names) — never stubs.
- Start in the design system's theme (no light launch flash), use distinct
  display names and matching icons per local environment variant, and ensure
  Compose resources land in each framework's `compose-resources`.
- Never cite the other platform in source comments or annotations; describe the
  behavior itself.

## Testing

- Follow `AGENTS.swift.md` for Swift Testing (`@Test`, `#expect`, `#require`) vs
  XCTest; scope XCUITest strictly to critical happy paths.
- Pin a concrete simulator ID for builds, runs, and snapshot tests
  (`swift-snapshot-testing`, locked to simulator + OS + locale); visually
  confirm fixes and iOS↔Android parity against identical feed JSON payloads.
- Run `.xctestplan` suites in CI with Thread Sanitizer, Address Sanitizer, and
  Main Thread Checker; stub networking via `URLProtocol` or staging backends and
  inject fakes rather than reading singletons.
- Verify on older/low-memory/low-storage devices, poor networks, Dynamic Type,
  and Dark Mode before shipping.

## Anti-patterns seen in this repo

<!-- FILL IN from your iOS style PRs. -->

- Massive view files (>300 lines) that should be decomposed.
- Massive view controllers: `URLSession` or persistence calls in a
  `UIViewController`.
- Storing large payloads or secrets in `UserDefaults`, or dropping Combine
  `AnyCancellable`s.
- Using `DispatchQueue.main.async` in SwiftUI instead of fixing `@MainActor`
  isolation.
- Unannotated Objective-C headers importing into Swift as implicitly unwrapped
  optionals (`Type!`).
- Network calls or large Core Data fetches on the main thread.
- Rewriting a working UIKit module to SwiftUI with no user-facing reason.
- New third-party dependency for something the SDK provides.
