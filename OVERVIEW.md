# OtterMSG — project overview

*State as of 2026-12-05.* A one-page description of the messenger: what it is, how it protects messages, what already
works, which platforms it runs on, how big the code is and how long it took. The design documents
([00](00-decisions.md)–[11](11-deployment.md)) hold the details; this page only summarises them.

## What it is

OtterMSG («Выдра», Otter) is a private, end-to-end encrypted messenger for one closed circle of family and friends
(10–100 people). It has no central service and no phone numbers: the group runs its own small **mesh of 1–3
identical nodes** on rented servers in different countries. Every node can serve every user, and nodes replicate
all records to each other, so the network keeps working when a hosting provider or a whole country's route goes
down.

It is built for a hostile network: links between nodes can hide inside ordinary-looking TLS (VLESS + REALITY), the
phones race all known nodes and transports and use the fastest one that works, and a node inside a censored country
is dialed from abroad instead of dialing out. Nodes are treated as untrusted: they only store and forward signed
ciphertext, and the phone checks everything it receives from them.

**Principles**

- The keys live on the user's device; nodes never see message content, photos, files, locations, call media or
  profile data.
- Invite-only membership, checked independently by every node and every phone (a removed member is cut off
  everywhere).
- No phone number, no e-mail: an account is a key pair recovered with a 24-word phrase; chat history comes back
  from an encrypted, password-protected backup.
- Battery-friendly: phones are woken by content-free Firebase pushes (or a 15-minute check when Google services are
  missing); there is no permanent connection kept open by the app.
- Every security fix ships with a test in which a fake or hostile node plays the attack and loses.

## Specifications

| | |
|---|---|
| Users per network | 10–100 (designed for one family/friend circle) |
| Nodes | 1–3 identical nodes, full mesh, transitive replication (A↔B↔C works with A↔C blocked) |
| Messages | text, photos (re-encoded, no metadata), files up to **1 GiB** (1–11 encrypted parts of 99 MiB), locations (pin or live share), news from the network owner |
| Groups | up to 100 members, admins, add/remove, rename; Signal sender keys rotated on membership change |
| Calls | 1:1 audio and video (WebRTC, DTLS-SRTP end to end), 720p ≤ 1.5 Mbit/s or 360p ≤ 500 kbit/s in saver mode |
| Record limits | envelope ≤ 256 KiB; blob part ≤ 100 MiB; files expire on nodes after 7 days, photos after 30 days |
| Message lifetime on nodes | until every recipient's phone acknowledges it (then tombstoned), with expiry for undelivered records |
| Recovery | 24-word BIP-39 phrase (identity) + password backup (history), replicated to every node that accepts backups |
| Languages | Russian UI (English strings maintained alongside) |

## Cryptography and security approach

| Layer | What protects it |
|---|---|
| Message content (E2E) | **libsignal**: PQXDH session setup, Double Ratchet for 1:1 chats (forward secrecy and post-compromise security), Sender Keys for groups (forward secrecy, keys rotated when members change). Signed and Kyber prekeys rotate every 7 days (old ones kept 30 days); a node always serves the newest signed set. Group state is signed by the admins (Ed25519) and travels only inside encrypted messages. |
| Photos and files | Each blob is encrypted on the phone with its own random key using **Tink streaming AEAD** (AES-GCM-HKDF, 1 MiB segments); the key and SHA-256 digest travel inside the Signal message. Opening a 1 GiB file decrypts only the bytes being read — no plaintext copy is written to disk. |
| Record authenticity | Every record (envelope, directory entry, prekeys, group update, revocation, news…) is **Ed25519-signed** by its author; since signature v2 the signature also binds the network id, so records can't be replayed into another network. |
| Membership | Invite chains, revocations and network membership are signed state checked by every node and every phone; a removed member's envelopes are dropped everywhere. A lost phone is handled by an admin re-key that revokes the old account key. |
| Network description | A **signed network manifest** (owner's network key) lists nodes, endpoints and their pinned keys; phones and nodes trust nothing that isn't in it. |
| Transport | Phones ↔ nodes: TLS 1.3 WebSocket with **pinned certificates** (from the manifest); a frame guard drops any message over 4 MiB before it is buffered, and connections are never reused after a refused upgrade. Nodes ↔ nodes: pinned WSS or **VLESS + REALITY** (X25519, embedded Xray-core) on port 443, plus a signed challenge with node keys inside the link. |
| Calls | WebRTC with DTLS-SRTP; the DTLS fingerprints travel only inside Signal messages, so neither nodes nor the TURN relay can intercept media. Media flows through a TURN relay embedded in each user's own node (short-lived HMAC credentials, members only), so by default neither side learns the other's IP. |
| Push | Firebase payload is constant and content-free (a wake-up only); the phone then fetches encrypted envelopes itself. Push can be switched off per phone. |
| Phone at rest | Room database encrypted with **SQLCipher**, its key wrapped by the **Android Keystore** (hardware-backed where available); attachments stored encrypted; optional app lock (PIN/biometrics). |
| Backups | Password → **Argon2id** (128 MiB, t = 4; older 64 MiB backups are re-protected once) → HKDF → separate encryption and authentication keys; the snapshot is gzip + Tink streaming AEAD. Nodes store only ciphertext; nodes in exposed locations can be marked to keep no backups at rest and delete a handed-off copy only after a peer proves it holds the bytes. Password guessing is rate-limited per phone, also through the restore tunnel. |
| Privacy of the phone | The phone takes nothing on trust from a node: it verifies signatures, sizes and membership itself, uploads decoy backup metadata that nodes answer exactly like unknown names, and never tells a node which chats are muted. Map tiles are fetched through the user's own nodes, not directly from map providers. |

Libraries: libsignal (AGPL-3.0), Google Tink, BouncyCastle, Argon2kt, SQLCipher on the phone; Go standard
`crypto/*`, Xray-core, Pion TURN/DTLS and a pure-Go SQLite on the node.

## What already works

Milestones are listed in the [roadmap](09-roadmap.md); everything below is built, tested and merged.

**Core messaging**

- Invite-only sign-up (QR or link), username, 24-word recovery phrase, no phone number.
- 1:1 and group chats (up to 100), admins, add/remove/leave, rename; delivery and read ticks; drafts; retry.
- Contacts directory with privacy controls (opt-in catalog, exact `@username` lookup, network code).
- Key change warnings and verification; session reset after restore.

**Media and content**

- Photos from gallery or camera, captions, viewer, save to gallery; «Без сжатия» original photos with location and
  camera details stripped.
- Files of any type up to 1 GiB, background transfer with progress, open/save/share, risky-file warnings.
- Location: one-time pin or live sharing (15 min … until stopped) on an in-app map whose tiles come through the nodes.
- Contact profile and per-chat «Вложения»: photos, files, links and places.
- Photo editor before sending: crop (free, original, 1:1, 4:3, 3:4, 16:9), rotate and mirror; the edit is applied once
  to the full-size photo and the result carries no metadata.

**Look and feel**

- One Otter palette across every screen in light and dark; Settings grouped into «Общие», «Приватность», «Данные»,
  «Звонки» and «Сеть»; the message menu opens at the message with icons; captions under call buttons; one search field
  and icon empty states.
- Pinned messages (for both or only for me) with a strip and a list; end-to-end encrypted profile photos.
- «Новости Выдры»: signed announcements from the network owner and in-app APK updates served by the nodes.

**Calls**

- 1:1 audio calls that ring with the app in the background (core-telecom), speaker switch, missed-call lines.
- 1:1 video calls: camera on/off at any time, front/back switch, data-saver mode, picture-in-picture, automatic pause
  to audio on a weak link.

**Reliability and operations**

- Mesh replication between 1–3 nodes; the phone races nodes and transports and remembers the fastest.
- Censorship-resistant node links (REALITY), domestic node dialed from abroad, connectivity log on the phone.
- Firebase wake-ups with a battery-saver fallback; per-chat mute (including the news chat).
- Encrypted password backup and full restore of history on a new phone.
- Node admin tooling: one-command deploy, add-node, upgrade-all, status, hardening check, disk-floor protection,
  per-user quotas and per-IP limits, release pipeline for the APK and news; per-version app counts in node status, a
  soft minimum-app-version banner, and flags for backdated invites.

**In progress / planned next:** desktop installers and updates (DSK3). Group calls and multi-device accounts are V2
ideas.

## Supported platforms

| Component | Platform | State |
|---|---|---|
| **Android app** (`otter-android`) | Android 8.0+ (API 26), target API 36; 64-bit ARM phones (arm64-v8a) since 0.13.0; distributed as a signed APK from the nodes (no Google Play), Google services optional | App 0.15.0 in use; 0.17.0 on main (photo editor, alignment pass) |
| **Node** (`otter-server`) | Linux x86-64 and ARM64 servers, single static Go binary under systemd; embedded TURN relay and Xray-core | Server 0.13.0 on the nodes |
| **Admin tools** (`otter-server`) | Linux (`otter-admin` CLI and deploy scripts, run from the owner's computer) | Shipped with the server |
| **Desktop app** (`otter-desktop`) | Ubuntu Linux x86-64 (Windows x86-64 builds, not yet tested); Compose Multiplatform, its own account, same engine as the phone | 0.1.0 (DSK2), Linux tray icon |

## Code size

Non-blank lines in each repository's main branch. Tests are counted separately; generated code (protobuf `*.pb.go`,
Room schema JSON) is shown but not counted. This section and «Development time» are regenerated after every merge by
`scripts/overview-stats.py`.

<!-- stats:begin -->
### otter-server — Go node and admin tools

| Language | Code | Tests | Total |
|---|---:|---:|---:|
| Go | 16 090 | 21 063 | 37 153 |
| Shell | 1 552 | 1 247 | 2 799 |
| Markdown | 853 | — | 853 |
| Protobuf | 822 | — | 822 |
| SQL | 121 | — | 121 |
| TOML | 38 | — | 38 |
| YAML | 11 | — | 11 |
| HTML | 5 | — | 5 |
| **Total** | **19 492** | **22 310** | **41 802** |
| *Generated Go (not counted)* | *8 980* | | |

### otter-android — Android app and shared engine

| Language | Code | Tests | Total |
|---|---:|---:|---:|
| Kotlin | 28 157 | 29 025 | 57 182 |
| XML (resources) | 1 671 | 5 | 1 676 |
| Markdown | 1 316 | — | 1 316 |
| Protobuf | 822 | — | 822 |
| Kotlin (Gradle scripts) | 612 | — | 612 |
| Python | 196 | — | 196 |
| Shell | 129 | — | 129 |
| TOML | 128 | — | 128 |
| **Total** | **33 031** | **29 030** | **62 061** |
| *Generated JSON (not counted)* | *15 440* | | |

### otter-desktop — desktop client

| Language | Code | Tests | Total |
|---|---:|---:|---:|
| Kotlin | 12 514 | 7 163 | 19 677 |
| Markdown | 1 935 | — | 1 935 |
| XML (resources) | 1 040 | — | 1 040 |
| Kotlin (Gradle scripts) | 100 | — | 100 |
| TOML | 41 | — | 41 |
| **Total** | **15 630** | **7 163** | **22 793** |

### otter-docs — design documents, specs and plans

| Language | Code | Tests | Total |
|---|---:|---:|---:|
| Markdown | 58 539 | — | 58 539 |
| Python | 122 | — | 122 |
| Shell | 118 | — | 118 |
| TOML | 3 | — | 3 |
| **Total** | **58 782** | **0** | **58 782** |

### All repositories

| Language | Code | Tests |
|---|---:|---:|
| Kotlin | 40 671 | 36 188 |
| Markdown | 62 643 | — |
| Go | 16 090 | 21 063 |
| Shell | 1 799 | 1 247 |
| XML (resources) | 2 711 | 5 |
| Protobuf | 1 644 | — |
| Kotlin (Gradle scripts) | 712 | — |
| Python | 318 | — |
| TOML | 210 | — |
| SQL | 121 | — |
| YAML | 11 | — |
| HTML | 5 | — |

About **59 000 lines of application code and 58 000 lines of tests** (Kotlin, Go, Shell), plus 63 000 lines of documentation, specs and plans.

## Development time

| Repository | First commit | Last commit | Commits | Days with commits |
|---|---|---|---:|---:|
| otter-server | 2026-11-10 | 2026-12-03 | 223 | 16 |
| otter-android | 2026-11-10 | 2026-12-05 | 361 | 17 |
| otter-desktop | 2026-11-29 | 2026-11-30 | 62 | 2 |
| otter-docs | 2026-11-12 | 2026-12-05 | 133 | 15 |

From the first to the latest commit: **26 calendar days** (2026-11-10 → 2026-12-05), of which **17** had commits; **779 commits** in 4 repositories.
<!-- stats:end -->

The design discussion that produced the decisions log
came first. The work was done by the owner together with Claude Code (AI pair programming): every milestone went
through a written design spec, an implementation plan with tests per task, review, emulator acceptance and the
owner's phone test before it was merged and rolled out to the real network.
