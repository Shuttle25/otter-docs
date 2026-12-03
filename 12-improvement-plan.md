# 12 — Improvement plan (review of 2026-12-01)

A review of every design document (00–11, OVERVIEW, README), the READMEs, CHANGELOGs and manual test lists of
otter-server, otter-android and otter-desktop, and the "deferred / later" sections of the specs. State reviewed:
M0–M16 and DSK1/DSK2 merged; app 0.19.0 (23), server 0.13.0, desktop 0.1.0. Claims marked ✔ were checked against the
code.

The plan has two parts: **A** brings the documents back in line with what is built (docs only, no code); **B** is the
product backlog, ordered by value for the risk and effort. Every item in B needs its own spec → plan → owner "merge",
as usual; nothing here is approved for building yet.

---

## Part A — documentation refresh (milestone DOC1, docs only)

The decision log (00) and the per-milestone specs are current; the architecture documents (01, 02, 06, 07) were
written before M1 and have drifted. One pass, split by document, each commit checked against the code it describes.

### A1. Wrong or misleading (fix first)

| Doc | Problem | Fix |
|---|---|---|
| README.md:8, :15 | Status stops at M11 ("rollout open"); otter-desktop not listed | M0–M16 + DSK1/2, versions, DSK3 planned; add otter-desktop and the composite-build note |
| 01:14 | Non-goals still list calls and the desktop client | Drop both; "real multi-device stays an idea" |
| 01:33–76 | Component table lacks TURN, tiles cache, restore tunnel, metrics, desktop; lifecycle table lacks call (2 min), location (300 s), file-part (7 d) expiries, invite deletion (D107), `no_backups` | Update both tables |
| 00 D18, D39 | Files "a later milestone"; profile photos "need V2 encrypted profiles" | "Built by D147" / "Revised by D162" |
| 00 | D150–D158 (desktop) missing — table jumps D149 → D159 | Pointer row to the desktop spec, or copy the summaries |
| 02:392 | "Signed prekey rotated every 7 days" — ✔ not built (one signed prekey id 1, at registration/restore only) | Say "not rotated yet" until B1.1 lands |
| 02:152 | "Profiles travel in the directory, not in E2E content" next to `profile = 9` | Display name in the directory, photo in `Content.profile` |
| 02:311, :325, :405, :418, :19 | Client WSS "via REALITY"; auth string form; backup password in the join flow; `bootstrap-invite`; user id "base32" | Phones never use REALITY (D75); `otter-auth-v1` form; backup is opt-in (D55); `invite bootstrap --ttl`; hex / `name#tag` |
| 06:5–49 | "Optional Caddy" ✔ (no proxy, D26/D27); Go ≥ 1.23 ✔ (1.26); package tree fiction ✔ | Drop Caddy; 1.26; tree from `ls internal` |
| 06:217–262 | Config sample would not start (unknown keys); `/metrics` on :9100 ✔ (9477); stale limits | Link to `deploy/templates/node.toml` / 11 §5.4; 9477; limits from D116/D117 |
| 07:28–58, :256 | Module tree lists modules that don't exist, misses `core:signal`, `core:data`, `*-jvm`; data model lacks `pins`, `avatars`, `avatar_sent`, `net_log`; no Room version | Tree from `settings.gradle.kts`; tables + "Room v15" |
| 07 | No section for the DSK1 shared engine (`src/main` must stay Android-free) or the photo editor (D159) | Two short sections |
| 08:298–308, :389 | `otter-admin key export/import`, old `node add/remove` forms; `min_app_version` "forces update" but nothing sets it | Sync with the CLI usage; "not settable yet" (B1.3) |
| 10:18, :253, :328 | «Звонки — следующая версия», «Фото профиля — после M4», «нет кнопок голоса и видео» | С M8/M10; link to M16; "no voice-message button" |
| 11 §14, :619, :790, :832 | Runbook pinned to 0.10.1, no `tiles-upstream.sh` step (a fresh network has no maps); `dial_out_only` not marked superseded (D132); `remove-endpoint` / `add-wss` missing; no arm64-only note (D145) | Current version + tiles step; mark D132; add commands; `abilist` check |
| 04, 05 | Threat model and "no background connection" ignore the desktop (own account, OS key store, always-on WSS) and the location/file foreground services | Desktop row and layer (D153/D155); list the exceptions (D142, D148) |
| otter-android CHANGELOG | 0.15.0 (19) M13 entry missing | Add it |
| otter-server CHANGELOG | "Unreleased" lacks the M13/M15/M16 proto additions | Proto-only entries |

### A2. Polish (same pass, lower priority)

- 00: header "living log since 2026-11-10"; D17 out of order; D159–D162 rationale column holds doc refs; P1–P15 still
  "[proposed]" (P9 media in backups, P10 libXray are superseded).
- 02: record table with all types 1–18; `ping` in the public methods; QR payload fields; milestone sections in order;
  a short "desktop client" note (no calls, location received only).
- 03 / 06: `record_id` → `record_key`; schema list up to migration 0015; expiry rows for calls, location, file parts;
  compaction note (D107).
- 04: sections for M10–M16 security behaviour (file warnings and grants, pin and profile-photo receiver checks, app
  lock, network code); a seized node also knows map areas viewed (D141) and file sizes (D147); Argon2 is BouncyCastle,
  not argon2kt.
- 07: stack table (no Coil/CameraX/voice); screens list with pins, editor, profile photo, shared media; no CI exists.
- 08 / 11: missing commands (`network code`, `node list`, `manifest show`, `node env`); §9 table rows for M8–M10;
  `harden-report.sh` in the bundle list; disk sizing with 1 GiB files and the 2 GiB tile cache; record whether the
  signature v2 cut-over has been done on the real network; "not run against a real server yet" lines.
- 10: version/date and the "not yet working" preface; avatar sizes for the viewer and editor; desktop UI rules
  (three panes, right-click menus) in a short section.
- otter-android README (5 of 17 modules, features stop at M10); otter-server README (files, maps); otter-desktop
  README/CHANGELOG ("Windows: untested, installers in DSK3"), dsk2 row 13 (no MSI before DSK3).
- `otter-server/proto/otter/v1/records.proto:30` comment: signature covers more than the body since v2 (D109).

### A3. Keep it from drifting again (small tooling)

- `docs/scripts/docs-check.py` (run with the stats script after each merge): module list in 07 vs
  `settings.gradle.kts`, Room version vs `OtterDatabase`, metrics port and config keys in 06 vs the server, last
  versionCode in the android CHANGELOG, every proto commit in the server CHANGELOG. Report only.
- Rule for plans: the final task of each milestone updates README status, 07/06 sections it touches and both
  CHANGELOGs (M14–M16 plans updated only 00/02/09/10).

---

## Part B — product backlog

### B1. Security and correctness (small, do first)

**Done in M17** (server 0.14.0, app 0.20.0 (24), 2026-12-01; D163–D169): B1.1–B1.8. B1.4 was built as a per-phone source
sent by the relay in `PeerTunnelOpen.source` (no PROXY header), B1.5 as a proof of storage (nonce digest) rather than
a second `PeerHolds`, B1.6 for every new or changed password plus a one-time «Обновите защиту копии» prompt.

| # | Item | Source | Size |
|---|---|---|---|
| B1.1 ✔ done (M17) | **Signed prekey rotation** (new signed prekey every 7 days, keep the old one 30 days for in-flight sessions; restore and re-key paths) — the doc already promises it | 02:392, ✔ code | S, app only |
| B1.2 ✔ done (M17) | **Bounded WebSocket frames on the phone**: a hostile node can make OkHttp buffer one huge frame; own frame reader or size-checked socket | D93, 04:186 | M, app |
| B1.3 ✔ done (M17) | **App-version gate**: `otter-admin manifest sign --min-app`, and nodes report counts of app versions seen at login, so the v2 cut-over and future gates aren't checked phone by phone | D110, 08:389 | S, server + admin |
| B1.4 ✔ done (M17) | Restore tunnel: PROXY-header source so one guesser can't throttle every restore through the domestic node | D105, D114 | S, server |
| B1.5 ✔ done (M17) | `no_backups` handoff waits for a second confirmation (or re-checks by `blob.get`) before deleting | D113, 04:252 | S, server |
| B1.6 ✔ done (M17) | Move the backup to the stronger Argon2 profile on the next password change | 04:149 | S, app |
| B1.7 ✔ done (M17) | `otter-admin user list` flags invite chains created before the inviter's revocation / rights withdrawal (backdated invites) | D100, 04:215 | S, admin |
| B1.8 ✔ done (M17) | Emergency runbook for a leaked or lost network key (what can be re-signed, what needs re-inviting) | 08:293 | docs |

### B2. Operations (owner's admin machine; report only, never changes server settings)

- **Alerting**: a user timer on the admin machine runs `status.sh` daily and `harden-check.sh` monthly and shows a
  desktop notification on a failure (reports only — server choices stay the owner's).
- **Port probe** in `status.sh`: TCP 27443/3478/5349 and a TURN allocate, so a closed cloud-firewall port is found
  before a call fails.
- Missing metrics: TURN `rate_limited`, tile upstream errors, backup-handoff backlog, certificate age, revocation
  count per node (catches propagation lag).
- Persist endpoint ranking across restarts (today a restart re-tries frozen endpoints first).
- `add-node.sh` asks about the tiles upstream and `no_backups`, like the TURN question.
- Opt-in "send connectivity log to the admin" from the phone (V1.x, D74) — speeds up diagnosing blocks.
- Decide with data whether calls between the domestic and foreign nodes need media relayed over the mesh (`call:`
  netlog lines; V2 item in 05:520).

### B3. Messaging and media features (owner picks the order)

| Item | Notes / source |
|---|---|
| **Voice messages** | Goal since 01:5, D18; blobs already generic; recorder + player + waveform |
| **Several photos/files per send** (albums) | D47, m13 spec:203 |
| **In-chat search** + the profile «Поиск» button | D149, m13 spec:202 |
| **Reactions** and «печатает…» | D22, P15 — need small protocol contents like pins |
| **Edit / delete for everyone** | V2 list; same pattern as `PinMessage` (E2E content, receiver checks) |
| Group photos; news-chat avatar | D162 people only, m16 spec:78 |
| Timed mute; @mention breaks a mute | m12 spec:71 |
| «Видеозвонок» button starting with the camera on | m10 spec:146 (answering still never turns it on) |
| Inline video/audio players; link previews fetched through the user's own node | m13 spec:202 |
| Offline map area for trips; address search | m11 spec:164 |
| Optional **media in backups** (today photos/files live only on the phone after 30/7 days) | D24/D55, P9 |
| Pin whole chats in the chat list | m15 spec:90 |
| Editor: draw/text; edit photos sent as «Файл» | m14 spec:133 |

### B4. Desktop

- **DSK3** (planned): .deb/.msi from the nodes, signed update manifest, node 0.14.0.
- Trim libsignal native jars (image 380 MB → only the host's library).
- Photo editor and sending location on the desktop (engine already shared).
- Document the desktop's always-on WSS (the node learns online times) and the keyring-less fallback in 04.
- Windows code-signing certificate — owner decision (cost vs SmartScreen warning).

### B5. Larger / V2 (each needs its own design discussion)

- **Multi-device** (one account on phone + desktop): per-device keys, mailboxes and push, signed device records — the
  2026-11-28 findings are the starting point. Retires the second-account workaround.
- Group calls; media relay over the mesh.
- Sealed sender; encrypted display names (nodes see names today, D14/D39).
- Withheld-record detection between nodes (03:311) and a shorter 24 h re-send window.
- REALITY in the app / CDN-fronted WSS for phones — only if the domestic node stops being enough (D75); a plan for
  mobile whitelists that block even the domestic node (D70) and for inbound blocking of it (D132).
- Contact requests (approve before a stranger can write), m9.5 spec:139.

### B6. Open owner decisions (recorded, not urgent)

- Node refuses to start when the tiles cache can't open (D141) vs start without maps.
- MapLibre 13.x for a smaller APK (D144).
- Camera capturer kept open on lock (D127).
- Ringing on phones without Google services: any "instant mode" means a persistent connection, which the owner ruled
  out — stays closed unless the owner reopens it.
- TURN token bucket allows 2× `relay_kbps` bursts (D129).

---

## Suggested order

1. **DOC1** — Part A1 + A3 (one docs session; A2 alongside).
2. **M17 security pass** — B1.1–B1.8 (app 0.20.0, server 0.14.0; small, tested each with a hostile node) — **done 2026-12-01** (D163–D169).
3. **DSK3** — desktop installers and updates (already planned; needs server 0.14.0, can share the release with M17).
4. **Ops pass** — B2 (scripts only, no server behaviour change).
5. Features from B3 in the owner's order — suggested: voice messages → albums → in-chat search → reactions/edit.
6. Multi-device design discussion (B5) once the desktop has been in daily use.
