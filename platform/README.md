# Platform rules

Additive to the root `AGENTS.md`. A diff usually needs a **language** file plus
a **target** file. The root `AGENTS.md` table maps paths to files; this is the
same map as a picture.

## Contents

- [Which files apply](#which-files-apply)
- [Files](#files)
- [Shape of every file](#shape-of-every-file)

## Which files apply

```mermaid
flowchart LR
  KT[".kt .kts"] --> KOT[AGENTS.kotlin.md]
  KOT --> AND["+ AGENTS.android.md<br/>Android, Jetpack Compose"]
  KOT --> KMP["+ AGENTS.kmp.md<br/>shared/, expect/actual"]
  KOT --> SPR["+ AGENTS.spring.md<br/>Spring Boot"]
  KOT --> CMP["+ AGENTS.cmp.md<br/>Compose Multiplatform"]
  KOT --> GRD["+ AGENTS.gradle.md<br/>build files"]
  GO[".go go.mod"] --> GOL[AGENTS.golang.md]
  JV[".java pom.xml"] --> JAV[AGENTS.java.md] --> SPR
  SW[".swift Package.swift"] --> SWI[AGENTS.swift.md] --> IOS["+ AGENTS.ios.md<br/>SwiftUI, UIKit, Xcode"]
  TS[".ts .tsx .js .jsx package.json"] --> TYP[AGENTS.typescript.md] --> RCT["+ AGENTS.react.md"]
  TYP --> WEB["+ AGENTS.web.md<br/>browser HTML, CSS, DOM, perf, security, a11y"]
```

## Files

| File | Covers | CI that checks it |
|---|---|---|
| [`AGENTS.kotlin.md`](AGENTS.kotlin.md) | Kotlin on any target: nullability, coroutines, types, Gradle, tests | `jvm-quality` |
| [`AGENTS.android.md`](AGENTS.android.md) | Android and Jetpack Compose: state hoisting, lifecycle, design tokens, navigation | `jvm-quality` + `android-quality` |
| [`AGENTS.kmp.md`](AGENTS.kmp.md) | `shared/`: no platform APIs in `commonMain`, expect/actual pairs, wire contracts | `shared-kmp-quality` |
| [`AGENTS.cmp.md`](AGENTS.cmp.md) | Compose Multiplatform UI across Android, iOS, desktop, web: resources, theming, interop | `shared-kmp-quality` |
| [`AGENTS.gradle.md`](AGENTS.gradle.md) | Gradle builds: Kotlin DSL, version catalogs, convention plugins, configuration cache, CI | `jvm-quality`, `android-quality`, `shared-kmp-quality` |
| [`AGENTS.swift.md`](AGENTS.swift.md) | Swift on any target: unwraps, concurrency, SPM, server and CLI Swift, tests | `swift-quality` |
| [`AGENTS.ios.md`](AGENTS.ios.md) | iOS apps: SwiftUI, UIKit, Xcode project | `ios-quality` |
| [`AGENTS.java.md`](AGENTS.java.md) | Java: records, nulls, exceptions, logging, Gradle/Maven, tests | `jvm-quality` |
| [`AGENTS.spring.md`](AGENTS.spring.md) | Spring Boot in Java or Kotlin: injection, thin controllers, DTOs, transactions, migrations | `jvm-quality` |
| [`AGENTS.golang.md`](AGENTS.golang.md) | Go: standard library first, errors, concurrency, `gofmt`/`vet`/`-race`, tests | none yet |
| [`AGENTS.typescript.md`](AGENTS.typescript.md) | TypeScript and JavaScript, browser and Node: strictness, `any`, boundaries, lockfiles | `web-quality` |
| [`AGENTS.web.md`](AGENTS.web.md) | Browser platform: HTML, CSS, DOM and Web APIs, Core Web Vitals, browser security, accessibility, build and deploy | `web-quality` |
| [`AGENTS.react.md`](AGENTS.react.md) | React: components render, hooks rules, effects, data layer, a11y | `web-quality` |

## Rules here, judgment in the agents

These files hold the checkable standards: commands, idioms, anti-patterns. The
specialist agents in `agents/` hold the judgment: when to pick one approach over
another, what to distrust, when to stop and ask. An agent points at the platform
file for its stack instead of restating it; a rule lives in exactly one place. To
write either, see the `agent-authoring` skill.

## Shape of every file

Each file has the same sections, so an agent knows where to look:

1. **Build and check**: the exact commands to run before saying "done".
2. **Rules** and **Best practices**: the stack's non-negotiables, then idioms
   grouped by topic, each one short.
3. **Testing**: the frameworks, plus the rule that a bug fix lands with a test
   that fails before the fix.
4. **Anti-patterns seen in this repo**: `FILL IN` from your own review
   comments. See `STYLE-RULES-TO-FILL.md`.

Delete the files for stacks your repo doesn't have.
