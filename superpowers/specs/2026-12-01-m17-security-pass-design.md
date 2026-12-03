# M17 — Security pass (design)

*2026-12-01. Server 0.14.0, app 0.20.0 (24). Source: [12 — Improvement plan](../../12-improvement-plan.md) B1.1–B1.8.
Decisions D163–D169.*

## Why

The 2026-12-01 documentation review found that one promise in the protocol doc is not kept (signed prekeys are never
rotated) and that several residual risks accepted during M9 now have cheap fixes. M17 closes them in one release
before new features pile on. Nothing here changes what members see, except a banner on outdated phones.

## Goals

1. **Signed prekey rotation** (D163): forward secrecy of new sessions no longer rests on one key made at sign-up.
2. **Bounded frames on the phone** (D164): a hostile node can no longer make the phone buffer a frame larger than
   4 MiB (closes the D93 residual).
3. **App-version gate, soft** (D165): the owner can set a minimum app version; outdated phones show a banner; nodes
   report how many phones run which version, so cut-overs are no longer checked phone by phone.
4. **Per-phone restore sources through a tunnel** (D166): one password guesser no longer throttles every restore
   through the domestic node (closes the D105/D114 follow-up).
5. **Proof of storage before a `no_backups` node deletes** (D167): a single lying peer can no longer make a
   `no_backups` node drop a backup nobody else holds (closes the D113 residual).
6. **Argon2 profile 2** (D168): new and changed backup passwords use a stronger KDF profile.
7. **Backdated-invite flag** (D169): `otter-admin user list` points at accounts whose invite looks backdated.
8. **Network-key emergency runbook**: what to do when the network key leaks or is lost (docs only).

## Non-goals

- No hard version block (owner 2026-12-01: banner only, option b). The phone keeps working below the minimum.
- No desktop minimum version (DSK3 adds `min_desktop_version`); the desktop sends its version but is never warned.
- No automatic revocation of backdated invitees; the flag only informs the owner.
- No change to restore or backup UI apart from the profile used.
- No server settings changed on any existing node (owner rule): only new code and new admin flags.

## Anti-goals

- A version count that identifies people: nodes report **counts per version only**, never per user, in status and
  metrics.
- A frame fix that weakens pinning, the restore tunnel, or the desktop's Conscrypt TLS.
- A rate-limit fix that lets a hostile tunnel node get more guesses than today.

## Approaches considered

**Frame limit.**
- **A (chosen):** keep OkHttp; wrap the decrypted TLS stream with a reader that parses WebSocket frame headers and
  fails the connection as soon as a header announces more than 4 MiB (or a continuation pushes the message over it),
  before OkHttp buffers anything. Small; pinning, tunnel and pings unchanged. Risk: Android's OkHttp platform code may
  reject a wrapped `SSLSocket`, so the plan starts with a throwaway trial build.
- **B (fallback):** own RFC 6455 client over the pinned socket (~400 lines; handshake, ping, close, tunnel, desktop).
  Used only if the A trial fails.
- C (rejected): keep the accepted residual — the review asked to close it.

**Release shape.** One milestone (chosen): server 0.14.0 then app 0.20.0, one plan, nodes first. Two milestones
rejected: two rollouts for no gain.

**Version gate.** Soft banner (chosen by owner) vs hard stop (rejected: owner wants phones to keep working).

**Second confirmation.** Proof of storage with a nonce (chosen: a peer can answer only if it has the bytes) vs asking
the same `PeerHolds` twice (rejected: a liar lies twice) vs waiting for a second distinct peer (impossible with only
one other backup node, which is the case it must cover).

## Design

### D163 — Signed prekey rotation (app)

- The phone keeps a `signed_prekey_next_id` and `signed_prekey_rotated_ms` (key–value table). On each successful
  sync, if more than **7 days** passed since the last rotation, it generates a new EC signed prekey **and** a new
  Kyber last-resort prekey (next ids), stores both, and publishes a `PREKEYS` record with `signed_prekey` and
  `kyber_prekey` set (existing payload; the node already replaces the current ones when set).
- Old signed and Kyber prekeys are kept **30 days** after they were replaced (messages encrypted to them may still
  be in mailboxes for up to 30 days), then deleted. The current one is never deleted.
- A publish that fails is retried next sync; rotation time is written only after the node accepted the record.
- Registration, restore (`InstallGuard`) and «Этот телефон снова главный» keep creating id 1 as today but set
  `rotated_ms` = now, so the first rotation comes 7 days later. Ids grow monotonically and wrap within libsignal's
  range (24 bits) — builder picks the wrap rule.
- The desktop uses the shared engine and rotates the same way.
- Node (builder check: today `applyTyped` lets whichever `PREKEYS` record arrives last replace the signed and Kyber
  prekeys): the node keeps the signed/Kyber prekey from the record with the **newest `created_ms`** (tie: record key);
  an older record arriving later (a lagging peer replaying it) still adds its one-time keys but does not replace them.
  Not by key id (ids wrap).
- Tests: two nodes, the older `PREKEYS` replicated after the newer → the newer signed key is still handed out; a fake
  node that keeps serving the old bundle → a session started with an old (≤ 30 days) key still
  decrypts; one older than 30 days fails as today ("undecryptable" chip). Rotation after 7 days publishes once.

### D164 — Bounded WebSocket frames on the phone (app, shared engine)

- `FrameGuard`: an `InputStream` wrapper on the TLS socket's input that tracks the WebSocket server-to-client frame
  stream (2-byte header, 16/64-bit extended length, no mask). If a single frame's payload length or the running
  length of a fragmented message exceeds `ReceiveLimits.MAX_FRAME` (4 MiB) + header, it throws `OversizeFrame` at
  once — before the payload is read. The guard starts after the HTTP 101 response (it skips the handshake bytes by
  parsing the response head) and is installed through a delegating `SSLSocketFactory` passed to OkHttp next to the
  existing pinned trust manager.
- Applies to **every** phone connection: pinned WSS, unpinned WSS (CDN-fronted endpoints, the base client — a guarded
  factory wrapping the default one), plain `ws://` (`WS_PLAIN`, through a guarding plain `SocketFactory`), the outer
  restore-tunnel WebSocket and the inner connection through it.
- On `OversizeFrame`: same handling as today's frame-limit breach (drop, endpoint failure, «Журнал подключений»
  `limit: frame`).
- **Task 0 is a throwaway trial** on the API 30 and 34 emulators and the desktop JVM: does OkHttp on Android keep
  working (TLS 1.3, session reuse, pinning) with the wrapped socket? If not, the plan switches to approach B and the
  owner is told before continuing.
- Tests: a fake node sending a frame header that announces 2 GiB → connection fails within one read, memory stays
  flat; 4 MiB exactly passes; fragmented message of 3 × 2 MiB fails; ping/pong and close frames still work.

### D165 — Soft app-version gate and version counts (server + app + admin)

- `otter-admin manifest sign --min-app VERSIONCODE` sets the existing `Manifest.min_app_version` (5); `--min-app 0`
  clears it; `manifest show` prints it. Phone version codes only.
- `LoginRequest` gains `uint32 app_version = 5` (version code) and `ClientKind client = 6` (`PHONE = 1`,
  `DESKTOP = 2`). Unsigned, information only. Older apps send nothing → counted as "unknown".
- The node keeps, per account, the last `(client, app_version)` seen at login (memory plus a small table so a restart
  doesn't lose it), and exposes only counts: `otter-node status --line` gains
  `apps=phone:24×3,23×1,?×1;desktop:2×1` (`?` = no version reported) and `status.json` an `apps` list
  (client, version, count); `/metrics` gains `otter_app_versions{client,version}` gauges.
  `status.sh` prints the line per node. Entries older than 30 days drop out.
- Phone: if the verified manifest has `min_app_version` > own version code, the chat list shows a non-dismissable
  strip «Приложение устарело для этой сети» with «Обновить» (opens the existing news APK update flow; hidden when no
  APK is offered). Nothing else changes; the phone keeps working. English string alongside.
- Tests: node counts never include user ids (status JSON test); a phone below the minimum shows the strip (Roborazzi
  360/411 dp, font 1.0/1.3); above it does not; manifest without the field = no strip.

### D166 — Per-phone restore sources through the tunnel (server)

- `PeerTunnelOpen` gains `string source = 2`: the opening node's `SourceOf` for the phone's connection.
- The receiving node treats `tunnel:<node id>/<source>` as the connection's source for **every** per-source limit —
  the restore limits (D105) and the gateway's per-IP request and public-method limits (D116) — so one guesser cannot
  use up the public bucket for everyone. Each of those limits also keeps today's `tunnel:<node id>` bucket as an
  overall cap at **4×** its per-source numbers (free attempts per source 30 → 120, the hourly rules ×4, same
  exponential backoff; public methods 20/min → 80/min).
  A missing or unparsable `source` (older node) falls back to `tunnel:<node id>` alone (today's behaviour).
- A hostile tunnel node can therefore spread guesses over invented sources, but never above the overall cap — no more
  than ~4 sources' worth, while one guesser no longer blocks everyone else.
- Tests: two phones through one tunnel, one exhausting its limit, the other still restores; a fake tunnel node
  inventing 100 sources is stopped at the overall cap; an older node without `source` behaves as today.

### D167 — Proof of storage before a `no_backups` node deletes (server)

- New peer frames `PeerProveQuery{req, record_key, nonce (32 bytes)}` → `PeerProve{req, digest, superseded_by}`
  where `digest = SHA-256(nonce ‖ blob ciphertext)` of that persistent backup blob, or, when the peer no longer holds
  it because a newer backup of the same author replaced it, `superseded_by` = that newer signed `BACKUP_META` record.
- What needs a proof (builder check: handoff items are blobs and metas separately, `internal/store/handoff.go`):
  **blob items** need a proof (`digest` matches) or a valid supersession (`superseded_by` verifies, same author,
  higher version — or same version and later `created_ms`). **Meta items** keep today's `PeerHolds` rule (they are
  handed off only after their blob is gone, and a meta alone holds no backup data). `Store.Holds` answering true for
  compacted or tombstoned keys stays as is for metas.
- A `no_backups` node, after `PeerHolds{held: true}` from its required peers (D113 unchanged), sends each a
  `PeerProveQuery` with a fresh nonce and computes the expected digest from its own copy; it deletes only after every
  required peer proved. A wrong or missing proof → keep the copy, log, retry next handoff round (backoff as today).
- A node that is asked for a proof of a blob it doesn't hold answers `digest` empty.
- Older peers that don't know the frame never answer → the `no_backups` node keeps the copy (safe failure) and
  `status` shows `handoff waiting`. Rollout note: upgrade every node to 0.14.0 before relying on deletion.
- Cost: one full read of the backup blob per proof (≤ a few MiB per user); proofs are done one at a time.
- Tests: a lying peer answering `held: true` without the blob → no deletion; an honest peer → deletion; an old peer
  → no deletion, status shows the wait.

### D168 — Argon2 profile 2 (app)

- `BackupKeys.Profile.P2 = m 131072 KiB (128 MiB), t 4, p 1, salt 16 bytes`; `Profile.CURRENT = P2`. Used when a
  backup password is set or changed. Restore accepts P1 and P2 (both in the fixed table, D86 rule unchanged: anything
  else is refused before the password is used).
- **Uniform answers (builder check; owner 2026-12-01 chose option b).** Today every member and every unknown name
  answers with P1 numbers (D51, D90), so nobody can tell a real backup from a decoy. To keep that once P2 exists:
  - nodes answer unknown usernames with **P2** numbers (fake salt rule unchanged);
  - a phone whose account has only a decoy republishes its decoy with P2 numbers once (a newer version-0 decoy
    replaces the older one by `created_ms`; a decoy still never replaces a real backup);
  - a phone with a real **P1** backup asks once for the backup password: a dialog «Обновите защиту копии» after the
    update (next app start with the network reachable), with «Позже»; until it's done the «Резервная копия» row in
    Settings shows a dot and the same action. The password is checked against the existing backup (derive P1, compare
    with the stored verifier or the backup's `auth_verifier`), then a new backup version is made with P2 and a new
    salt. Nothing is sent before the check passes.
  - Until every member has re-entered the password, a P1 answer still marks "real backup made before 0.20.0" —
    accepted by the owner as temporary. `otter-admin user list` shows nothing about it (nodes can't see more than
    today).
- Node: if `BACKUP_META` validation checks the KDF numbers, it accepts P2 as well (the plan checks and adds a test).
  An old node that refuses P2 metas → the upload fails with the existing error; the rollout puts nodes first.
- Measurement: the plan times P2 on the API 30 emulator; if a derivation takes more than ~3 s, the plan stops and the
  owner picks lower numbers before release.
- Restore with P2 on a phone without 128 MiB free → existing error path («Не хватает памяти…», new string if none
  exists).
- Tests: a fake node returning P2 numbers with a P1 backup's salt still fails safely; P1 backups still restore; a set
  password writes P2 metas.

### D169 — Backdated-invite flag (admin)

- Builder check: `invite.created_ms` and `registered_ms` are both signed by the inviter and invitee, so colluders can
  backdate both. The flag therefore uses a time the owner's nodes observed: each node stores **`first_seen_ms`** per
  account the first time it accepts that account's directory entry (registration or replication; migration 0016,
  same as the app-version table). Accounts that existed before 0.14.0 get no value and are never flagged.
- `otter-admin user list` (reading a node as today) marks `⚠ invite predates inviter's revocation` when the invite's
  `created_ms` is before the inviter's revocation or rights withdrawal **and** `first_seen_ms` is after it; and
  `⚠ invite used late` when `first_seen_ms − invite.created_ms` > 7 days. With several nodes the admin uses the
  earliest `first_seen_ms` it can read.
- Only a flag: the owner decides with `user revoke`.
- Tests: fixtures for both flags and for a normal account (no flag).

### Runbook — network key leaked or lost (docs)

New section in [08 — Operations](../../08-operations.md): what the network key signs (manifest, network-authored
records, revocations), what an attacker with it can do (forge a manifest with their own node, add members, revoke
members), what stops it (phones pin the network key; no rotation path exists), and the steps: stop signing, move
phones to a new network (new key, new manifest, re-invite — accounts and Signal sessions cannot be carried over),
announce through news while the old key is still trusted. Marks "network key rotation" as a future design item.

## Versions and rollout

- Server 0.14.0: D163 node check (if needed), D165 node/admin, D166, D167, D168 node check, D169. Proto: `LoginRequest`
  5–6, `ClientKind`, `PeerTunnelOpen.source = 2`, `PeerProveQuery` / `PeerProve`. Migration 0016: app-version table and
  `first_seen_ms`. Unknown-username `backup.auth` answers move to P2 numbers.
- App 0.20.0 (24): D163, D164, D165 phone side, D168 (P2, decoy republish, «Обновите защиту копии»). Room unchanged
  (key–value only).
- Desktop: picks up D163/D164/D165 (sends `client = DESKTOP`) through the shared engine on its next build.
- Rollout: every node to 0.14.0 → APK 0.20.0 + news → later `manifest sign --min-app 24` when the owner wants.
- Docs: 00 (D163–D169), 02 (login, peer frames, prekey rotation text fixed), 04 (residuals closed), 06/08 (status
  line, admin flags, runbook), 09 (M17 row), CHANGELOGs, `m17-manual-test.md`.

## Left to the builder

- Wrap rule for prekey ids; where the rotation check hooks into sync.
- Exact `FrameGuard` placement (socket factory vs OkHttp `Platform`), as long as the trial passes on API 30/34 and the
  desktop JVM.
- Table name and pruning of the app-version table.
- Handoff retry backoff for missing proofs (reuse D113's).
