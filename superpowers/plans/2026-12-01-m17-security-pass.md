# M17 Security pass — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers-extended-cc:subagent-driven-development (recommended) or superpowers-extended-cc:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the residual risks found in the 2026-12-01 review: rotate signed prekeys, bound WebSocket frames on
the phone, a soft app-version gate with version counts, per-phone restore sources through the tunnel, proof of
storage before a `no_backups` node deletes, Argon2 profile 2 with uniform answers, and a backdated-invite flag.

**Architecture:** Server 0.14.0 first (proto additions, migration 0016, node and admin changes), then app 0.20.0 (24)
on the shared engine (`core/*/src/main` stays Android-free, so the desktop picks the engine changes up on its next
build). Every security change gets a test in which a fake or hostile node plays the attack and loses.

**Tech Stack:** Go 1.26 (otter-server), Kotlin + OkHttp + libsignal + Room/Hilt/Compose (otter-android), protobuf
(`make gen`, `scripts/sync-proto.sh`), Robolectric + Roborazzi.

**Spec:** `docs/superpowers/specs/2026-12-01-m17-security-pass-design.md` (approved 2026-12-01).
**Versions:** server **0.14.0** (build-time `VERSION`), app **0.20.0** (versionCode **24**). **Decisions:** D163–D169.
Server migration **0016**. Room unchanged (v15; key–value settings only).

## Global Constraints

- Values fixed by the spec: rotation every **7 days**, old keys kept **30 days**; `MAX_FRAME` **4 MiB**
  (`ReceiveLimits.MAX_FRAME = 4 shl 20`); tunnel overall caps **4×** per-source numbers (restore `FreePerSource`
  30 → 120, `PerSourceHour` 5 → 20, public methods 20/min → 80/min, request rate ×4); proof nonce **32 bytes**,
  `digest = SHA-256(nonce ‖ blob ciphertext)`; profile 2 = **m 131072 KiB, t 4, p 1, salt 16 bytes**; backdated
  flags: before the inviter's revocation/rights withdrawal, and «used late» > **7 days**; version entries expire after
  **30 days**.
- Nodes report app versions as **counts only** — no user id in status, `status.json`, metrics or logs.
- Proto numbers: `LoginRequest.app_version = 5`, `LoginRequest.client = 6`, enum `ClientKind {CLIENT_KIND_UNSPECIFIED
  = 0; PHONE = 1; DESKTOP = 2}`, `PeerTunnelOpen.source = 2`, `PeerFrame` new oneof cases `prove_query` /
  `prove` on the next free field numbers (read `peer.proto` and take the next two), `PeerProveQuery{req=1,
  record_key=2, nonce=3}`, `PeerProve{req=1, digest=2, superseded_by=3 (Record)}`, admin method `admin.first_seen` →
  `FirstSeenList{repeated FirstSeen entries = 1}`, `FirstSeen{user_id=1, first_seen_ms=2}`.
- Old peers/phones/admins must keep working: missing fields = today's behaviour (tunnel source → `tunnel:<node>`;
  no proof answer → keep the copy; unknown `admin.first_seen` → no flags; no `app_version` → "unknown").
- Shared engine code (`core/data/src/main`, `core/network`, `core/signal`, `core/crypto`) must not import Android.
- Project rules: work only in the `-m17` worktrees; commits with `oc` (UTC 12:00:SS), ending with
  `-m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`, no `Claude-Session:` line, no git hooks;
  `go test -p 4`, Gradle 4 workers under nice, one heavy job at a time, never Gradle and an emulator together; never
  connect to the owner's servers; never touch keystore/FCM files; `scripts/secrets-check.sh` in each repo before any
  push; merge `--no-ff` only after the owner says "merge".

**User decisions (already made):**
- "b" — soft gate: outdated phones show a banner and keep working (no hard block).
- "yes" — frame guard approach A (wrap the decrypted stream, keep OkHttp) with a trial first, fallback B (own
  WebSocket client); one milestone, server 0.14.0 then app 0.20.0.
- "b" — profile 2 with uniform answers: fakes and decoys move to P2, phones with a real P1 backup ask once for the
  password («Обновите защиту копии», with «Позже»).
- "Approved" — the spec including the builder-check calls (newest `created_ms` wins for prekeys, guard on every
  connection, all per-source limits through the tunnel, proof for blob items / `PeerHolds` for metas,
  `first_seen_ms`).

## Review Focus

1. **Future-dated prekeys:** "newest `created_ms` wins" must not let one far-future record pin a key forever. Records
   are signed by the account (a node can't forge one) and `service/submit.go:48` refuses `created_ms` > now +
   `MaxClockSkew` on submit; Task 2 pins that with a test so the new ordering can't be gamed by a buggy client.
2. **Frame split across reads:** a WebSocket header that arrives one byte per `read()` (TLS record boundaries) must
   still be parsed; Task 6 has a 1-byte-chunk test.
3. **Process death mid-rotation:** the phone stored the new keys but died before the node accepted the record — next
   sync must publish the same new keys, not mint another pair and orphan the first (Task 7 test).
4. **Password prompt with the wrong password or offline:** nothing is uploaded, the P1 backup stays, the prompt
   stays available; Task 9 tests both.
5. **Desktop JVM:** the frame guard and rotation run on the desktop's Conscrypt TLS; Task 6 trial and Task 11 build
   the desktop against the branch.

---

## Facts from the code (main 2026-12-01)

| Question | Answer | Source |
|---|---|---|
| Prekeys apply | `PREKEYS` replaces signed/Kyber rows by delete+insert, whichever record arrives last | `otter-server/internal/store/typed.go:103-128` |
| Signed prekey on phone | id 1 only, at registration and `InstallGuard`; Kyber last resort id 1 | `core/data/.../registration/Registration.kt:105`, `backup/InstallGuard.kt:95`, `core/signal/.../PreKeyFactory.kt` |
| Prekey upload pattern | `PrekeyRefill.refill` → `PreKeys` payload → `me.sign(RecordCodec.body(PREKEYS …))` → `api.uploadPrekeys(rec)` | `core/data/.../signal/PrekeyRefill.kt` |
| Sync hook | `SyncEngine` after login: `prekeys.refillIfPending(api)` (l.181), `backups.runIfDue(api)` (l.185) | `core/data/.../sync/SyncEngine.kt` |
| Frame check today | after OkHttp buffered it: `RpcClient.kt:49` | `core/network/.../RpcClient.kt` |
| Clients | `OkHttpTransport.defaultClient()` (unpinned, CDN, `ws://`), `clientFor` pinned via `PinnedTrustManager`, tunnel `connectVia` | `core/network/.../OkHttpTransport.kt` |
| Login | `NodeApi.login` builds `LoginRequest` (l.133); node `Service.VerifyLogin` (`service/service.go:216`) | — |
| Version code | `InstalledVersion { BuildConfig.VERSION_CODE }` (phone), desktop module provides its own | `core/data/.../news/InstalledVersion.kt`, `app/.../AppModule.kt:29` |
| Manifest | `min_app_version = 5` exists, nobody sets or reads it; `ManifestUpdater` verifies | `manifest.proto:13`, `core/data/.../sync/ManifestUpdater.kt` |
| Tunnel source | `tunnel.go:179` sets `from: "tunnel:"+peer`; `limits.Source` and `service.SourceOf` pass `tunnel:` through | `internal/replication/tunnel.go`, `internal/limits/limits.go:80`, `internal/service/source.go` |
| Gateway limits | `IPRequests`, `IPPublic` (20/min) keyed by `s.ip` | `internal/gateway/gateway.go:59`, `methods.go:32-36` |
| Restore limits | `RestoreLimits{PerSourceHour 5, FreePerName 10, FreePerSource 30, …}` | `internal/service/backup.go:27` |
| Fake KDF | `DefaultKdfMKib/T/P` = P1 for unknown names | `internal/service/backup.go:20-22, 73` |
| Handoff | `LocalBackupItems`, `Store.Holds`; `PeerHoldsQuery` sent in `replication/handoff.go:29` | `internal/store/handoff.go`, `internal/service/handoff.go` |
| Admin users | `fetchMembers` calls `admin.users` → `RecordBatch`, `admin.Members(...)` | `cmd/otter-admin/main.go:908`, `internal/admin/users.go` |
| Status line | `metrics.go:168` `peers=… tiles=…`; `cmd/otter-node/status.go` | — |
| Backup keys | `BackupKeys.Profile { P1(65536,3,1) }`, `CURRENT = P1`; `BackupManager.setPassword`, `publishDecoyIfNeeded` | `core/crypto/.../BackupKeys.kt:20`, `core/data/.../backup/BackupManager.kt` |
| Chat list | `feature/chats/.../ChatListScreen.kt`, `ConnectionBanner.kt` | — |

## Branches, worktrees, commits

```bash
cd ~/Documents/Projects/OttterMSG
for r in otter-server otter-android docs; do
  git -C $r fetch origin && git -C $r worktree add ../$r-m17 -b m17-security origin/main
done
cp otter-android/local.properties otter-android-m17/local.properties
source ~/Documents/otter-private/tools/oc.sh
export PATH=/usr/lib/go-1.26/bin:$HOME/go/bin:$PATH
```

## File map

| File | Responsibility |
|---|---|
| `otter-server-m17/proto/otter/v1/{api,peer}.proto` | new fields/messages (Task 1) |
| `internal/store/migrations/0016_m17.sql` | `prekeys.created_ms`, `app_versions`, `first_seen` |
| `internal/store/typed.go` | newest-wins prekeys; `first_seen` on first directory entry |
| `internal/store/appversions.go` | record + count app versions |
| `internal/service/service.go`, `cmd/otter-node/status.go`, `internal/metrics/metrics.go` | versions at login, status, metrics |
| `internal/replication/tunnel.go`, `internal/limits/limits.go`, `internal/gateway/*`, `internal/service/{source,backup}.go` | per-phone tunnel sources + caps |
| `internal/replication/handoff.go`, `internal/service/handoff.go`, `internal/store/handoff.go` | proof of storage |
| `internal/admin/{manifest,users}.go`, `cmd/otter-admin/main.go`, gateway `admin.first_seen` | `--min-app`, flags |
| `core/network/.../FrameGuard.kt`, `GuardedSocketFactories.kt`, `OkHttpTransport.kt` | frame guard |
| `core/data/.../signal/SignedPrekeyRotation.kt` | rotation |
| `core/network/.../NodeApi.kt`, `core/data/.../news/AppVersionGate.kt`, `feature/chats/.../OutdatedBanner.kt` | login fields, banner |
| `core/crypto/.../BackupKeys.kt`, `core/data/.../backup/BackupManager.kt`, `feature/settings/...` | profile 2, decoy, re-protect |

---

### Task 0: Branches and versions

**Goal:** `-m17` worktrees on `m17-security`; app 0.20.0 (24).

**Files:** Modify `otter-android-m17/app/build.gradle.kts` (`versionCode = 24; versionName = "0.20.0"`).

**Acceptance Criteria:**
- [ ] Three worktrees exist on branch `m17-security` from `origin/main` (contains "Merge M16").
- [ ] Version committed in otter-android-m17.

**Verify:** `grep -n versionCode otter-android-m17/app/build.gradle.kts` → `versionCode = 24; versionName = "0.20.0"`

**Steps:**
- [ ] **Step 1:** Run the worktree block above; check `git -C otter-android log origin/main --oneline | grep -m1 "Merge M16"`.
- [ ] **Step 2:** Edit the version; `oc -am "app 0.20.0 (versionCode 24)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 1: Protocol additions

**Goal:** All M17 proto changes in otter-server (generated Go) and the app copy.

**Files:** `otter-server-m17/proto/otter/v1/api.proto`, `peer.proto`; generated `internal/proto/otterv1/*.pb.go`;
app copy via `otter-android-m17/scripts/sync-proto.sh`.

**Acceptance Criteria:**
- [ ] `LoginRequest.app_version = 5` (uint32), `client = 6` (`ClientKind`); `ClientKind` enum as in Global Constraints.
- [ ] `PeerTunnelOpen.source = 2` (string, comment: "the opening node's SourceOf for the phone; D166").
- [ ] `PeerProveQuery`, `PeerProve` and their `PeerFrame` oneof cases (D167); `FirstSeen`, `FirstSeenList` (D169).
- [ ] `make gen`; Go tests pass; app `:core:proto` builds.

**Verify:** `cd otter-server-m17 && make gen && nice -n 15 go test -p 4 -count=1 ./... 2>&1 | grep -c FAIL` → `0`

**Steps:**
- [ ] **Step 1:** Edit the protos (comments cite D165/D166/D167/D169, old peers ignore new fields).
- [ ] **Step 2:** `make gen`, tests, `oc -m "proto: M17 login version, tunnel source, proof of storage, first seen (D165–D169)"`.
- [ ] **Step 3:** `scripts/sync-proto.sh`, `$G :core:proto:build`, commit in otter-android-m17 with the same message.

---

### Task 2: Node — migration 0016, newest prekeys win, first seen

**Goal:** Prekey rows follow the newest `PREKEYS` record by `created_ms`; each node records when it first accepted an
account's directory entry.

**Files:**
- Create: `internal/store/migrations/0016_m17.sql`
- Modify: `internal/store/typed.go` (`PREKEYS`, `DIRECTORY_ENTRY` cases)
- Create: `internal/store/firstseen.go` — `func (s *Store) FirstSeen(ctx) (map[string]int64, error)`
- Test: `internal/store/prekeys_order_test.go`, `internal/store/firstseen_test.go`

**Acceptance Criteria:**
- [ ] Migration adds `prekeys.created_ms INTEGER NOT NULL DEFAULT 0`, table `first_seen(user_id BLOB PRIMARY KEY,
  first_seen_ms INTEGER NOT NULL)`, table `app_versions(user_id BLOB PRIMARY KEY, client INTEGER NOT NULL, version
  INTEGER NOT NULL, seen_ms INTEGER NOT NULL)`.
- [ ] A `PREKEYS` record whose `created_ms` is older than the stored signed (resp. Kyber) row's does not replace it
  (tie: larger record key wins); its one-time keys are still added.
- [ ] `first_seen` row inserted only if absent, with the node's `now` (not any signed time); never updated.
- [ ] Existing accounts (before migration) have no row.

**Verify:** `nice -n 15 go test -p 4 -count=1 ./internal/store/... ./internal/service/... -run 'Prekey|FirstSeen'` → `ok`

**Steps:**
- [ ] **Step 1: Failing tests**
  - `TestPrekeysOlderRecordDoesNotReplaceSigned`: apply record B (`created_ms` 2000, signed id 2), then A (1000,
    signed id 1, plus one-time key 77) → stored signed id == 2, Kyber id from B, one-time 77 present.
  - `TestPrekeysNewerReplaces`: A then B → signed id 2.
  - `TestPrekeysFutureCreatedRefusedOnSubmit` (in `internal/service`): a `PREKEYS` submit with `created_ms` = now +
    `MaxClockSkew` + 1 s → `ErrInvalid` (pins Review Focus 1).
  - `TestFirstSeenSetOnceFromNodeClock`: apply entry at now=5000 with `registered_ms` 1 → 5000; re-apply at 9000 →
    still 5000.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Migration; in `put(kind, k)` read the current row's `created_ms` and skip when the new record's
  `created_ms` is smaller (or equal with a smaller record key); store `created_ms`. In the directory-entry case,
  `INSERT OR IGNORE INTO first_seen`.
- [ ] **Step 4:** Run → PASS; full `go test -p 4 ./...`.
- [ ] **Step 5:** `oc -m "node: newest PREKEYS record keeps the signed prekeys; first_seen per account (D163, D169)"`.

---

### Task 3: Node — app versions at login, counts in status and metrics, `--min-app`

**Goal:** Nodes count `(client, app_version)` per account and report counts only; the admin can set
`min_app_version`.

**Files:**
- Create: `internal/store/appversions.go` — `RecordAppVersion(ctx, user []byte, client pb.ClientKind, version uint32, now int64) error`, `AppVersionCounts(ctx, now int64) ([]AppVersionCount, error)`; `type AppVersionCount struct{ Client pb.ClientKind; Version uint32; N int }` (version 0 = unknown; rows older than 30 days excluded and pruned by the janitor).
- Modify: `internal/service/service.go` (`VerifyLogin` records after a successful login), `cmd/otter-node/status.go`, `internal/metrics/metrics.go`, `deploy/status.sh` (print the line)
- Modify: `internal/admin/manifest.go`, `cmd/otter-admin/main.go` (`manifest sign --min-app N`, `manifest show` prints `min_app_version`)
- Test: `internal/store/appversions_test.go`, `cmd/otter-node/status_test.go` (or the existing status test), `cmd/otter-admin/main_test.go`

**Acceptance Criteria:**
- [ ] Status line gains `apps=phone:24×3,23×1,?×1;desktop:2×1` (exact format: client, then `version×count` sorted by version desc, `?` for unknown).
- [ ] `status.json` gains `"apps": [{"client":"phone","version":24,"count":3}, …]`; `/metrics` gains `otter_app_versions{client="phone",version="24"} 3`.
- [ ] No user id appears in any of the three outputs (test greps the hex of every test user id).
- [ ] `manifest sign --min-app 24` writes `min_app_version: 24`; `--min-app 0` clears it; without the flag the previous value is kept.

**Verify:** `nice -n 15 go test -p 4 -count=1 ./internal/store/... ./cmd/... -run 'AppVersion|Status|MinApp'` → `ok`

**Steps:**
- [ ] **Step 1: Failing tests** — `TestAppVersionCountsOnly` (3 logins, 2 users, one older than 30 days → counts exclude it, output has no user id); `TestStatusLineApps`; `TestManifestSignMinApp` (set, keep, clear).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** `oc -m "node: app version counts in status and metrics; otter-admin manifest sign --min-app (D165)"`.

---

### Task 4: Node — per-phone sources through the restore tunnel

**Goal:** A tunnelled connection is limited per phone (`tunnel:<node>/<source>`) under a 4× overall cap per relay node.

**Files:**
- Modify: `internal/replication/tunnel.go` (opener sends `source`; receiver builds `from`), `internal/limits/limits.go` (`Source`, new `Overall(src string) string` returning `tunnel:<node>` or `""`), `internal/gateway/gateway.go`, `methods.go` (second check against the overall bucket with 4× rates), `internal/service/source.go`, `internal/service/backup.go` (`ReserveAuthAttempt` also against the overall source with `RestoreLimitsOverall` = 4× numbers)
- Test: `internal/replication/tunnel_source_test.go`, `internal/gateway/tunnel_limits_test.go`, `internal/service/backup_tunnel_test.go`

**Acceptance Criteria:**
- [ ] Opener: `PeerTunnelOpen.source = limits.Source(phone remote addr)`; receiver: `from = "tunnel:<hex node>/<source>"` when `source` parses (IPv4, IPv6 /64), else `"tunnel:<hex node>"`.
- [ ] Every per-source limit (gateway `IPRequests`, `IPPublic`; restore `RestoreLimits`) uses the per-phone source, and additionally the overall `tunnel:<node>` bucket with 4× numbers.
- [ ] Phone A exhausting its restore attempts through the tunnel does not slow phone B through the same tunnel.
- [ ] A hostile tunnel node inventing 100 sources is stopped by the overall cap (≤ 4× one source's free attempts before slowing).
- [ ] An opener without `source` (older node) → today's single `tunnel:<node>` source.

**Verify:** `nice -n 15 go test -p 4 -count=1 ./internal/replication/... ./internal/gateway/... ./internal/service/... -run 'Tunnel'` → `ok`

**Steps:**
- [ ] **Step 1: Failing tests** — `TestTunnelTwoPhonesIndependent`, `TestTunnelInventedSourcesCapped` (fake opener with 100 sources: total free failures before `RETRY_LATER`/slowdown == 120), `TestTunnelOldOpenerSharedSource`, `TestTunnelPublicMethodsPerPhone` (phone A at 20/min, phone B still allowed; 80/min overall).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** `oc -m "node: restore tunnel limits per phone with a 4× cap per relay node (D166)"`.

---

### Task 5: Node — proof of storage before a `no_backups` node deletes

**Goal:** A `no_backups` node deletes a handed-off backup blob only after each required peer proves it holds the
bytes or shows the newer signed `BACKUP_META` that replaced it.

**Files:**
- Modify: `internal/replication/handoff.go` (send `PeerProveQuery` after `PeerHolds{held:true}` for blob items; wait for answers like `hpending`), `internal/replication/session.go` (dispatch `prove_query` / `prove`), `internal/service/handoff.go` — `func (s *Service) Prove(ctx, key, nonce []byte) (digest []byte, superseded *pb.Record, err error)`, `internal/store/handoff.go` — `func (s *Store) BlobDigest(ctx, key, nonce []byte) ([]byte, error)` (streams chunks into SHA-256 after the nonce), `func (s *Store) NewerBackupMeta(ctx, key []byte) (*pb.Record, error)`
- Test: `internal/replication/handoff_proof_test.go`, `internal/store/handoff_test.go`

**Acceptance Criteria:**
- [ ] Blob item: deleted only if, for every required peer, `digest == SHA-256(nonce ‖ local ciphertext)` with a fresh 32-byte nonce, or `superseded_by` verifies (signature, same author, higher version or equal version with later `created_ms`).
- [ ] Meta items: unchanged (`PeerHolds` only).
- [ ] A peer asked about a blob it doesn't hold and has no newer meta for answers an empty `digest`, no `superseded_by`.
- [ ] Lying peer (`held:true`, no bytes) → no deletion, a log line `handoff: proof failed`, retried with D113's backoff.
- [ ] Old peer (no answer within the existing handoff timeout) → no deletion; status shows `handoff=waiting:N`.
- [ ] Proofs run one at a time per session (no parallel full-blob reads).

**Verify:** `nice -n 15 go test -p 4 -count=1 ./internal/replication/... ./internal/store/... -run 'Handoff|Prove'` → `ok`

**Steps:**
- [ ] **Step 1: Failing tests** — `TestHandoffLyingPeerKeepsCopy` (meshsim peer that answers `held:true` and a random digest), `TestHandoffHonestPeerDeletes`, `TestHandoffSupersededDeletes` (peer holds version 3, we hold version 2), `TestHandoffForgedSupersessionKeeps` (meta signed by another author), `TestHandoffOldPeerWaits`.
- [ ] **Step 2–4:** FAIL → implement → PASS (full `go test -p 4 ./...`).
- [ ] **Step 5:** `oc -m "node: proof of storage before a no_backups node deletes a backup (D167)"`.

---

### Task 6: Phone — frame guard (trial first)

**Goal:** Every phone connection fails as soon as a WebSocket frame header (or a fragmented message's running total)
announces more than `ReceiveLimits.MAX_FRAME`, before the payload is read.

**Files:**
- Create: `core/network/src/main/kotlin/app/ottermsg/core/network/FrameGuard.kt` — `class FrameGuardInputStream(inner: InputStream, max: Long = ReceiveLimits.MAX_FRAME.toLong()) : InputStream` (state machine: HTTP response head until `\r\n\r\n`, then frames: 2-byte header, 16/64-bit length, mask bit must be 0, control frames ≤ 125, continuation totals)
- Create: `core/network/.../GuardedSocketFactories.kt` — `class GuardedSslSocketFactory(delegate: SSLSocketFactory) : SSLSocketFactory`, `class GuardedSocketFactory(delegate: SocketFactory = SocketFactory.getDefault()) : SocketFactory`; the returned sockets override `getInputStream()` only
- Modify: `OkHttpTransport.kt` (`defaultClient()` and `clientFor` use the guarded factories; tunnel outer and inner connections too)
- Test: `core/network/src/test/.../FrameGuardTest.kt`, `GuardedTransportTest.kt` (MockWebServer / a raw TLS server socket)

**Acceptance Criteria:**
- [ ] Trial (Step 1) result recorded in the commit message: API 30 + API 34 emulators and the desktop JVM connect over pinned TLS 1.3 with the guarded factory, session reuse works, `PinnedConnectionTest` and `TunnelConnectionTest` pass. If the trial fails: **stop, tell the owner, switch to approach B** (own RFC 6455 client) in a revised task.
- [ ] Header announcing 2 GiB → `OversizeFrame("frame", …)` thrown on the read that completes the header; heap growth during the test < 8 MiB.
- [ ] Exactly 4 MiB payload passes; 4 MiB + 1 fails; fragmented 3 × 2 MiB fails at the second continuation; ping/pong/close frames pass; a header delivered 1 byte per `read()` is parsed (Review Focus 2).
- [ ] Unpinned WSS (CDN, base client), `ws://` and both tunnel layers are guarded (one test per path).
- [ ] On `OversizeFrame` the existing handling runs: endpoint failure + «Журнал подключений» `limit: frame`.

**Verify:** `$G :core:network:test --tests '*FrameGuard*' --tests '*GuardedTransport*' --tests '*PinnedConnection*' --tests '*TunnelConnection*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Trial (throwaway, branch `m17-frame-trial`):** minimal `GuardedSslSocketFactory` passing bytes through; install a debug build on `m8_api30` and `m8_api34` against a dev node (`otter-server/scripts/dev-node.sh`, `adb reverse`), and run the desktop against it; check connect, reconnect (session reuse), pin failure still fails. Record results; delete the trial branch.
- [ ] **Step 2: Failing tests** (names as in the criteria: `TestHugeHeaderFailsBeforePayload`, `TestExactlyMaxPasses`, `TestFragmentedOverMaxFails`, `TestControlFramesPass`, `TestOneBytePerRead`, `TestEveryPathGuarded`).
- [ ] **Step 3–4:** Implement → PASS; full `:core:network:test`.
- [ ] **Step 5:** `oc -m "network: frame guard on every phone connection, before OkHttp buffers (D164)"`.

---

### Task 7: Phone — signed prekey rotation

**Goal:** Every 7 days the phone publishes a new signed EC and Kyber last-resort prekey and deletes replaced ones 30
days later.

**Files:**
- Create: `core/data/src/main/kotlin/app/ottermsg/core/data/signal/SignedPrekeyRotation.kt` — `@Singleton class SignedPrekeyRotation @Inject constructor(accounts, settings, signal, clock)` with `suspend fun rotateIfDue(api: NodeApi)`; constants `ROTATE_MS = 7 days`, `KEEP_MS = 30 days`
- Modify: `Settings.kt` (`signedPrekeyNextId`, `signedPrekeyRotatedMs`, `pendingSignedRotation` (ids of generated-but-unpublished keys), `retiredSignedPrekeys: Map<Int, Long>` id → retiredMs, same for Kyber), `SyncEngine.kt` (call after `refillIfPending`), `Registration.kt` / `InstallGuard.kt` (set `rotatedMs = now`, `nextId = 2`), `core/signal/.../OtterProtocolStore.kt` (`removeKyberPreKey` if missing)
- Test: `core/data/src/test/.../signal/SignedPrekeyRotationTest.kt`, `core/signal/src/test/.../RotationSessionTest.kt`

**Acceptance Criteria:**
- [ ] Not due (< 7 days) → nothing sent. Due → one `PREKEYS` record with `signed_prekey` and `kyber_prekey` (new ids), `createdMs = now`; `rotatedMs` written only after `uploadPrekeys` succeeded.
- [ ] Upload fails or the process dies after generation → next call re-publishes the **same** pending keys (Review Focus 3).
- [ ] Ids: next id after the stored max, wrapping to 2 after `0xFFFFFF` (id 1 is never reused).
- [ ] Replaced keys deleted from the store 30 days after retirement; the current keys never.
- [ ] A session started from an old bundle (key retired 29 days ago) decrypts; 31 days → fails as today.

**Verify:** `$G :core:data:testDebugUnitTest --tests '*SignedPrekeyRotation*' && $G :core:signal:test --tests '*RotationSession*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Failing tests** — `notDueSendsNothing`, `dueRotatesOnceAndPublishesBoth`, `failedUploadRepublishesSameKeys`, `idsWrapToTwo`, `retiredKeysDeletedAfter30Days`, and in core:signal `oldBundleWithin30DaysDecrypts` / `after30DaysFails` (libsignal session from an old `PreKeyBundle`).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** `oc -m "signal: rotate signed and Kyber prekeys every 7 days, keep old ones 30 days (D163)"`.

---

### Task 8: Phone — version at login and the outdated banner

**Goal:** Login sends `app_version` and `client`; a phone below the manifest's `min_app_version` shows a
non-dismissable strip on the chat list.

**Files:**
- Modify: `core/network/.../NodeApi.kt` (`login(userId, account, appVersion: Int, client: ClientKind)`), callers in `SyncEngine` / connection code; desktop `DesktopModule` passes `ClientKind.DESKTOP` (otter-desktop is built against the branch in Task 11; no desktop commit unless its compile breaks)
- Create: `core/data/src/main/kotlin/app/ottermsg/core/data/news/AppVersionGate.kt` — `class AppVersionGate @Inject constructor(manifests: ManifestDao, settings: Settings, installed: InstalledVersion, news: NewsRepository)`, `val outdated: Flow<Outdated?>`, `data class Outdated(val hasUpdate: Boolean)`; uses the latest **verified** manifest
- Create: `feature/chats/src/main/kotlin/app/ottermsg/feature/chats/OutdatedBanner.kt`; Modify `ChatListScreen.kt`, `ChatListViewModel.kt`
- Strings (ru + en): `outdated_banner` «Приложение устарело для этой сети» / "This app is out of date for this network", `outdated_update` «Обновить» / "Update"
- Test: `core/data/src/test/.../AppVersionGateTest.kt`, `feature/chats/src/test/.../OutdatedBannerScreenshotTest.kt`, `core/network/src/test/.../NodeApiCallsTest.kt` (login fields)

**Acceptance Criteria:**
- [ ] `LoginRequest` carries the version code and `PHONE` (`DESKTOP` on the desktop).
- [ ] `min_app_version` 25 with installed 24 → strip shown; 24 or 0/absent → hidden; an unverifiable manifest is ignored.
- [ ] «Обновить» opens the news chat (where the update message lives); hidden when the news holds no `AppUpdate` newer than installed.
- [ ] No dismiss control; the rest of the app works unchanged.
- [ ] Roborazzi at 360 and 411 dp, font 1.0 and 1.3: text wraps centred-left on the D160 gutter, button on the trailing 16 dp edge.

**Verify:** `$G :core:data:testDebugUnitTest --tests '*AppVersionGate*' :feature:chats:testDebugUnitTest --tests '*OutdatedBanner*' :core:network:test --tests '*NodeApiCalls*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Failing tests** (`belowMinimumShows`, `atMinimumHidden`, `absentHidden`, `unverifiedManifestIgnored`, `updateButtonOnlyWithNewerApk`, screenshot test, `loginSendsVersionAndClient`).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** `oc -m "app: version at login and «Приложение устарело» banner (D165)"`.

---

### Task 9: Argon2 profile 2, uniform answers, «Обновите защиту копии»

**Goal:** New and changed backup passwords use P2; fakes and decoys answer P2; a phone with a real P1 backup is asked
once to re-enter its password and re-protects the backup with P2.

**Files:**
- Modify (server): `internal/service/backup.go` (`DefaultKdf*` → P2 numbers 131072/4/1), `internal/records/validate.go` if it checks KDF numbers (accept P1 and P2 only); test `internal/service/backup_test.go`
- Modify (app): `core/crypto/.../BackupKeys.kt` (`P2(131072, 4, 1)`, `CURRENT = P2`), `core/data/.../backup/BackupManager.kt` (`publishDecoyIfNeeded` republishes once with P2: setting `backupDecoyProfile`; `suspend fun reprotect(password: String): Int` → `OK`, `ERR_WRONG_PASSWORD`, `ERR_OFFLINE`, `ERR_MEMORY`; `val needsReprotect: Flow<Boolean>` = real backup with stored profile P1), `Settings.kt` (`backupDecoyProfile`, `reprotectPromptShownMs`)
- Create: `feature/settings/.../backup/ReprotectDialog.kt`; Modify the «Резервная копия» row (dot + action) and the app start hook (show the dialog once per app start while needed and online, «Позже» closes it)
- Strings (ru + en): title «Обновите защиту копии», body «Введите пароль резервной копии ещё раз — копия будет защищена надёжнее.», «Обновить», «Позже», wrong password «Неверный пароль», memory «Не хватает памяти. Закройте другие приложения и попробуйте снова.» (reuse an existing string if one matches)
- Test: `core/crypto/src/test/.../BackupKeysTest.kt`, `core/data/src/test/.../backup/ReprotectTest.kt`, `feature/settings/src/test/.../ReprotectDialogScreenshotTest.kt`

**Acceptance Criteria:**
- [ ] **Measurement gate:** one P2 derivation timed on `m8_api30` (instrumented or a debug log) — if > 3 s, **stop and ask the owner** for lower numbers before continuing. Record the time in the commit message.
- [ ] `Profile.match` accepts P1 and P2 only; a node answering other numbers → `RestoreError.Corrupt` before the password is used (existing rule) — test with a fake node.
- [ ] Unknown username on a 0.14.0 node → P2 numbers.
- [ ] Decoy-only account republishes one P2 decoy (version 0, later `created_ms`); never replaces a real backup.
- [ ] `reprotect`: derives with the stored salt and P1, compares with the stored secret in constant time; wrong → `ERR_WRONG_PASSWORD`, nothing sent; offline → `ERR_OFFLINE`, nothing changed; success → new salt, P2, new backup version uploaded, `needsReprotect` false (Review Focus 4).
- [ ] Dialog and row dot shown only while `needsReprotect`; Roborazzi 360/411 dp, font 1.0/1.3.

**Verify:** `cd otter-server-m17 && nice -n 15 go test -p 4 -count=1 ./internal/service/... -run Backup` → `ok`; `$G :core:crypto:test :core:data:testDebugUnitTest --tests '*Reprotect*' --tests '*BackupManager*' :feature:settings:testDebugUnitTest --tests '*Reprotect*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1:** Measurement gate (above).
- [ ] **Step 2: Failing tests** — server `TestUnknownNameAnswersP2`, `TestBackupMetaP2Accepted`; app `p2Matches`, `otherNumbersRefusedBeforePassword`, `decoyRepublishedOnceWithP2`, `decoyNeverReplacesReal`, `reprotectWrongPasswordSendsNothing`, `reprotectOfflineChangesNothing`, `reprotectSuccessUploadsP2`, screenshot test.
- [ ] **Step 3–4:** FAIL → implement → PASS.
- [ ] **Step 5:** two commits — server `oc -m "node: unknown names answer Argon2 profile 2 (D168)"`; app `oc -m "backup: Argon2 profile 2, P2 decoys, «Обновите защиту копии» (D168)"`.

---

### Task 10: Admin — backdated-invite flags; network-key runbook

**Goal:** `otter-admin user list` flags suspicious invites using node-observed `first_seen_ms`; operations doc gets
the leaked/lost network-key runbook.

**Files:**
- Modify (server): gateway method `admin.first_seen` (admin-signed like `admin.users`, returns `FirstSeenList` from `Store.FirstSeen`), `cmd/otter-admin/main.go` (`fetchMembers` also calls it; unknown method → no flags), `internal/admin/users.go` — `func Flags(m Member, inviter Member, firstSeenMs int64) []string`
- Modify (docs-m17): `08-operations.md` new section «Network key leaked or lost»
- Test: `internal/admin/users_test.go`, `cmd/otter-admin/main_test.go`, `internal/gateway/*_test.go` (method requires the admin signature)

**Acceptance Criteria:**
- [ ] `⚠ invite predates inviter's revocation` when `invite.created_ms` < inviter's revocation (or rights withdrawal) time ≤ `first_seen_ms`.
- [ ] `⚠ invite used late` when `first_seen_ms − invite.created_ms` > 7 days.
- [ ] No `first_seen` (pre-0.14.0 account or old node) → no flag; several nodes → earliest value used.
- [ ] `admin.first_seen` refuses a request without a valid admin signature.
- [ ] Runbook covers: what the key signs, what an attacker can do, what stops it, steps (stop signing, new network + re-invite, announce via news while the old key is trusted), "network key rotation" listed as a future design item.

**Verify:** `nice -n 15 go test -p 4 -count=1 ./internal/admin/... ./cmd/otter-admin/... ./internal/gateway/... -run 'Flag|FirstSeen|UserList'` → `ok`

**Steps:**
- [ ] **Step 1: Failing tests** — `TestFlagPredatesRevocation`, `TestFlagUsedLate`, `TestNoFirstSeenNoFlag`, `TestFirstSeenNeedsAdminSignature`, `TestUserListPrintsFlags`.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** server `oc -m "admin: flag backdated and late-used invites from node-observed first_seen (D169)"`; docs `oc -m "08: network key leaked or lost runbook"`.

---

### Task 11: Docs, full checks, acceptance, release build

**Goal:** Decisions and docs updated, every test green, emulator acceptance, desktop builds, release APK and news.

**Files:**
- docs-m17: `00-decisions.md` (D163–D169), `02-protocol.md` (login fields, peer frames, prekey rotation text), `04-security.md` (D93/D105/D113 residuals closed, P2), `06-node-architecture.md` / `08-operations.md` (status `apps=`, `handoff=waiting`, `--min-app`, flags), `09-roadmap.md` (M17 row), `12-improvement-plan.md` (B1 marked done)
- otter-server-m17 `CHANGELOG.md` (0.14.0), otter-android-m17 `CHANGELOG.md` (0.20.0 (24)), `otter-android-m17/docs/m17-manual-test.md`

**Acceptance Criteria:**
- [ ] `go test -p 4 ./...` and `$G test` (all modules) green; secrets-check ok in all three repos.
- [ ] otter-desktop builds and its tests pass against `otter-android-m17` (composite build; no desktop commit unless needed).
- [ ] Emulator acceptance on a throwaway two-node dev network (rows in `m17-manual-test.md`): rotation after a clock jump of 8 days; outdated banner after `manifest sign --min-app 25`; `status` shows `apps=`; restore through a `no_backups` node's tunnel; «Обновите защиту копии» with wrong then right password; `user list` flags a fixture account.
- [ ] Release APK `otter-server/dist/otter-app_0.20.0.apk` (+ `SHA256SUMS`), news draft `dist/news/0.20.0.md` (ru + en), log in `~/Documents/otter-private/releases/2026-12-01-0.20.0.md`; server bundle built with `VERSION=0.14.0`.
- [ ] Rollout commands handed to the owner: every node `upgrade-all.sh 0.14.0` first, then `release-apk.sh 0.20.0`, news; `manifest sign --min-app 24` later at the owner's choice.

**Verify:** `cd otter-server-m17 && nice -n 15 go test -p 4 -count=1 ./... 2>&1 | grep -c FAIL` → `0`; `cd otter-android-m17 && $G test` → BUILD SUCCESSFUL; `scripts/secrets-check.sh` → `secrets check: ok` in each repo

**Steps:**
- [ ] **Step 1:** Docs and CHANGELOGs; commit per repo.
- [ ] **Step 2:** Full test runs (one at a time), desktop build.
- [ ] **Step 3:** Emulator acceptance (no Gradle running), fill the manual-test rows.
- [ ] **Step 4:** Release build, sha256, news, release log; tell the owner.
- [ ] **Step 5:** Wait for the owner's "merge". Then, per repo: `git checkout main && git merge --no-ff m17-security -m "Merge M17: security pass (server 0.14.0, app 0.20.0)"`, secrets-check, push; remove the `-m17` worktrees and branches; then
  ```
  (cd docs && scripts/overview-stats.py && git add OVERVIEW.md && { git diff --cached --quiet || oc -m "OVERVIEW: stats after the M17 merge" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; } && scripts/secrets-check.sh && git push)
  ```
  and update OVERVIEW's prose (security table: prekey rotation, frame guard).
