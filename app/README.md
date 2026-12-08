# MathTricks App — Flutter Foundation (Phase 10)

Offline-first student app: Android · iOS · Web, monorepo `app/`
(D-017), feature-first Clean Architecture (SYSTEM_ARCHITECTURE §4.1).

## Prerequisites

- **Flutter 3.50.2 (stable)** — exactly the pinned SDK (D-010).
- A device/emulator/web, and the backend running (see repo root
  `ENVIRONMENT_SETUP.md`).

> This scaffold was authored in an environment **without** Flutter and
> without pub.dev access. Nothing here has been `pub get`-ed, analyzed
> or tested by that environment — the commands below are the
> verification (SYSTEM_ARCHITECTURE §2.4 pinning policy).

## First-time setup (run locally, in order)

```bash
cd app
flutter --version                 # must report 3.50.2
flutter create --platforms=android,ios,web --org com.mathtricks \
  --project-name mathtricks_app .   # generates platform/ folders only
                                     # (if it touches lib/, restore:
                                     #  git checkout -- lib/)
flutter pub get                   # resolves constraints → pubspec.lock
                                  # COMMIT the lock file (pinning policy)
dart run build_runner build --delete-conflicting-outputs
                                  # generates lib/core/database/app_database.g.dart
flutter analyze
flutter test                      # auth/content/practice/offline/sync/rewards tests (test/)
                                  # NOTE: sync_engine_test uses NativeDatabase.memory()
                                  # → host needs the sqlite3 library (Linux: sqlite3/libsqlite3-dev)
```

Run against the local backend:

```bash
# Android emulator reaching host machine: use 10.0.2.2, not localhost
flutter run --dart-define=API_BASE_URL=http://localhost:8000
# web:
flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000
```

### If `flutter pub get` reports a conflict

The constraints were verified against GitHub release tags (D-040), but
final compatibility is only proven by pub resolution against Flutter
3.50.2. If a package's SDK constraint fails, lower that one constraint
to the nearest working version and record the resolved set by
committing `pubspec.lock` — never guess versions without checking.

## Structure

```
lib/
├── main.dart                 # bootstrap: storage → API client → DB → app
├── app/
│   ├── router/               # GoRouter (placeholders until features land)
│   ├── theme/                # Material 3 tokens via ThemeExtension (§4.2)
│   └── di/                   # AppScope (InheritedWidget — constructor DI)
├── core/
│   ├── network/              # Dio client + bearer/401 interceptor
│   ├── database/             # Drift database + sync_queue table (OFFLINE_SYNC §2/§4)
│   ├── storage/              # flutter_secure_storage token wrapper
│   ├── errors/               # typed API failures
│   └── constants/            # backend endpoint paths
├── features/                 # one folder per feature (data/domain/presentation)
└── shared/                   # design system, widgets, strings (later phases)
```

Feature folders exist as documented placeholders (D-039) — real feature
code arrives in the phases that own it (auth, practice, levels, …).

## Design notes

- **DI**: constructor injection + `AppScope` InheritedWidget — no
  get_it/provider (not in the approved package list, D-039).
- **API base URL**: `--dart-define=API_BASE_URL`, default
  `http://localhost:8000`.
- **Tokens**: access/refresh in `flutter_secure_storage` only, never
  in Drift/SQLite (OFFLINE_SYNC_DESIGN §2).
- **sync_queue**: client-side pending-event queue with per-event
  idempotency key (`event_id`) — mirrors the server contract
  (POST /api/v1/sync/events); the engine that drains it arrives with
  the sync-engine phase.
