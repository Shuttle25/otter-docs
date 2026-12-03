# 09 — Roadmap

## Repository layout (monorepo)

```
proto/        shared .proto files (single source of truth)
server/       Go: otter-node, otter-admin
android/      Kotlin app
docs/         this documentation
deploy/       systemd units, Caddy examples, docker-compose for local 3-node mesh
```

## V1 milestones

Each milestone ends with something runnable and tested.

| # | Milestone | Server | Android | Done when |
|---|-----------|--------|---------|-----------|
| M0 | Foundations | proto schemas, `records` validation, `store` + migrations, `otter-admin network init / manifest sign` | project skeleton, modules, DI, Room+SQLCipher, seed/BIP-39, Ed25519 | unit tests green; manifest signed by CLI verifies in Kotlin test — **done 2026-11-10** |
| M1 | Single node, 1:1 text | gateway over plain WSS, auth, register via invite, directory, prekeys, mailbox, ACK | onboarding (invite scan, phrase, username), libsignal 1:1, outbox, chat list, conversation | two phones chat via one node; ✓/✓✓/read — **done 2026-11-11** (see M1 notes) |
| M1.5 | Deployment + profile | `dns records`/`dns check`, `node set-ip`/`rotate-tls`/`drop-old-pins`/`env`, `probe`/`check`/`backup`, `make release`, deploy scripts + VM test ([11](11-deployment.md) §10), `directory.update`, `registered_ms`. Pinning moved to M2 | profile editing (display name, offline-first), `feature:settings` | node installed on a VPS from a bundle; app connects over pinned TLS; upgrade with rollback tested — **code done 2026-11-11, VM run passed; VPS run open** (see M1.5 notes) |
| M1.6 | Server scripts | hosts registry, add-node.sh, status.sh, upgrade-all.sh, otter-node stats, two-VM e2e | — | add a node / upgrade all / status with one command each, proven on two VMs — **done 2026-11-12** (see M1.6 notes) |
| M2 | Mesh | replication (peer sessions, cursors, no snapshots), pinned TLS, prekey ownership, janitor, `manifest publish`, meshsim tests | pinned TLS, NodeSelector race + stats, manifest updates, 24 h resend | kill any node of 3 → chat continues; partition A↔C → messages flow via B — **done 2026-11-11** (see M2 notes) |
| M3 | Groups | fan-out envelopes | sender keys, group state, group UI | group of 5 with add/remove + key rotation — **done 2026-11-11** (see M3 notes; two-phone checks open) |
| M4 | Photos | blobs (generic), chunk upload/download, peer pull/proxy, quotas | photo send (gallery/camera), preview+caption, image viewer, save to gallery, cache rules (D24) | 20 MB photo through mesh while a node is down — **done 2026-11-11** (see M4 notes; two-phone checks open) |
| M5 | Push | `PUSH_TOKEN`, FCM HTTP v1 sender, coalescing, `push_capable` rule (D58), `push-key.sh`, `node set-push` | one build (Firebase optional), FCM wake + battery-saver fallback (no Instant mode in V1), notifications with reply/read, app version | message wakes a sleeping phone in < 5 s on FCM — **done 2026-11-12** (see M5 notes; owner rows 12–17 incl. the < 5 s measurement open) |
| M6 | Backup & restore | backup meta, auth, rate limits, eager replication | password backup, restore flow, session reset | wipe phone → restore with username + password → history back, contacts can keep chatting — **done 2026-11-12** (see M6 notes; two-phone checks open) |
| M6.5 | Otter news | `ANNOUNCEMENT` record signed by a news key listed in the manifest, validation + replication, `otter-admin announce`, push to all, APK served by the nodes | read-only «Новости Выдры» chat, optional «Обновить» button (APK from the nodes, SHA-256 checked), notification | admin sends one announcement from the PC → every member's app shows it (and a notification on FCM phones) within seconds; a forged announcement is rejected — **done 2026-11-13** (see M6.5 notes; two-phone and production rows open) |
| M7 | DPI transports | embedded Xray REALITY inbound/outbound between nodes, `dial_out_only` domestic node (for Russia superseded by D132: dialed from abroad), per-endpoint ranked dialing + demotion, connectivity log, `reality-setup.sh` (CDN-WSS postponed, D75) | failure classes + demotion on throttling, «Журнал подключений» (no REALITY in the app, D75) | with direct WSS domestic → foreign blocked, messages flow phone ↔ domestic node ↔ REALITY ↔ foreign node ↔ phone; probes see the camouflage site — **done 2026-11-13** (see M7 notes; real-network rows open) |
| M8 | 1:1 audio calls | TURN relay embedded in `otter-node` (Pion; UDP 3478 + TCP/TLS fallback), `turn.credentials` (short-lived HMAC, logged-in non-revoked members only), allocation/bandwidth limits, call results in `netlog`, firewall step in `add-node.sh`/`upgrade.sh` | WebRTC (Opus), signaling as Signal-encrypted 1:1 contents (`call_offer`/`call_answer`/`ice_candidate`/`call_hangup`, offer is urgent → FCM), DTLS fingerprints inside the encrypted offer, ICE with every path (direct, both relays, TCP), «Звонки только через сервер» (default on, hides IPs), CallStyle full-screen ringing + `phoneCall` FGS + Telecom `ConnectionService`, call screen, missed-call entries; SAVER phones can't ring (caller is told) | phone on RU mobile (domestic node) ↔ phone on foreign Wi-Fi (eeee) hold a 5-min relay-only call; the relay can't decrypt; UDP blocked → call still works over TCP/TLS; a revoked user gets no TURN credentials — **done 2026-11-13** (see M8 notes; real-network rows open) |
| M8.1 | Review fixes (after M8, owner 2026-11-13) | (2) `REVOCATION` records are validated and replicated but never applied (`users.revoked` is never set): apply them on accept/replicate, or reject them until M9 (owner picks); publish-safety (D57): commits carry timezone `+0100` and hour-of-day patterns, 61 commits per server/android repo (15 in docs) carry `Claude-Session:` URLs — decide on a history rewrite + force-push (already public, so it only limits further spread) and on dropping the trailer for new commits; strip C2PA provenance metadata (ChatGPT image generation, 2026-11-11T01:00:05Z) from the four PNGs in `otter-android/design/source-assets/assets/` and add a metadata check to `secrets-check.sh` | (1) **high**: restore takes the Argon2 cost from the node (`RestoreManager.kt` `backup.auth`), so a malicious or hacked node can ask for a cheap hash and guess the backup password offline fast: refuse cost below m = 64 MiB, t = 3, p = 1 and salts ≠ 16 bytes (test with a fake node) | a node answering with a low KDF cost makes the restore fail and learns nothing new; a signed revocation is enforced (or refused); `secrets-check.sh` fails on C2PA/EXIF metadata, and the history decision is recorded |
| M9 | Security & ops hardening (**discuss with the owner before planning**) | user revocation (`otter-admin user revoke/list`, `can_invite` revoke), per-user quotas + per-IP limits + disk floor, replication keep-alive ping (25 s) with `netlog`, monitoring in `status.sh` + `otter-node status` + `/metrics` (lag, backlog, disk, push errors), deployment guide | groups drop revoked members and rotate sender keys, app lock (PIN/biometric, optional `FLAG_SECURE`), network status screen + battery-optimization helper, WebSocket ping 30 s, settings polish, ~~username-conflict rename screen (D31)~~ dropped (D122); optional invite-unlocked APK download (changes the M6.5 rule) | lost phone cut off by one admin command; 3-node deployment guide followed from scratch by someone else |
| M9.0 | Server hotfix (server 0.8.3; plan `superpowers/plans/2026-11-14-m9-security-hardening.md` Tasks 1–9, 74) | 32-byte blob keys, `apk.Dir` regular files only, root never handles otter's files (import, release-apk, install, upgrade rollback), backups 0600 in a 0700 dir with 3 copies kept, netlog purged after 7 days, secrets-check rules (D82–D85) | — | **done**: both nodes on 0.8.3 (2026-11-14) |
| M9.1 | The phone trusts no node (server 0.9.0, app 0.9.0 (11); same plan, Tasks 10–29) | signed `INSTALL` record, decoy backup metas, `PushToken.messages_off` / `withdrawn`, envelope events ≤ 768 KiB (D86–D98) | client-owned KDF profiles, restore verifies signed metas and directory entries, «Этот телефон снова главный», envelopes seen only after verification, manifest fallback rule, receive limits, bounded picture decoding, secure secret screens, unconfirmed link inviter, redacted shared log, release key required, push switches («Пробуждение через Google») | **done**: nodes and app 0.9.0 rolled out 2026-11-15 |
| M9.0b | Frozen peer links (server 0.9.1, released together with M9.1; 0.9.2 = one dial per peer, D133) | replication ping 25 s / 60 s, frozen session or handshake ranks the endpoint down (D130), `otter-admin node add-wss` / `remove-endpoint`, CDN-fronted WSS for eeee (D131); 0.9.2: `dialMissing` never starts a second dial to a peer while one is in flight (a second dial used to replace the first session on slow links, D133) | — | ru-1 ↔ eeee sessions hold over the CDN endpoint; no `peer session down` for 30 min — **outcome 2026-11-15:** the ping caught every freeze, but the CDN route froze from ru-1 too; what works is eeee dialing ru-1 (dial-out-only off, manifest v7): ru-1 caught up within 5 min with no ping failures (D132) |
| M9.2 | Membership checked by every node and phone (server 0.9.3, app 0.9.1 (12); plan `superpowers/plans/2026-11-14-m9-security-hardening.md` Tasks 30–49) | revocation and invite rights applied as state (`network.publish`, TURN refuses revoked users, sessions closed, D99); invite chain verified on registration and replication, `founding_members`, no invite secret on the wire (D100); every member may invite unless `INVITE_RIGHTS` withdrew it (D101); single use network-wide, losers and their invitees disabled (D102); clash rank fixed at admission, `backup.auth` candidates (D103); `otter-admin user list/revoke/invite-rights/found`; restore attempts reserved and throttled per (account, source), no node-wide lock (D105); blob limits reserved (D106); record budgets, compaction, `compacted` / `prekey_floor` (D107); call pushes 8 per sender/recipient device per minute, no push for future-dated envelopes (D108); peer batches applied off the read loop; migrations 0011–0014 | phones verify invite chains, revocations and rights (D104); «Участник удалён», outbox/receiver drop revoked contacts, groups rotate and the lowest admin removes them; links carry the signed invite and redeem key; clashed-name restore tries ≤ 4 `name#tag`; bounded TURN answers, revoked/future-dated callers do not ring, only the offer is urgent; bounded `prekeys_low` refills (D108, D107) | a hostile node cannot add a member, reuse an invite, undo a revocation or lock a restore; a revoked member is cut off everywhere by one admin command — **built 2026-11-15; rolled out 2026-11-16** (both nodes on server 0.9.3, the 3 existing accounts made founding members in manifest v10, app 0.9.1 released) |
| M9.3 | Bound to the network, lost phones, backups away from exposed nodes (server 0.10.0, app 0.10.0 (13); plan `superpowers/plans/2026-11-14-m9-security-hardening.md` Tasks 50–59) | record signature v2 bound to the network id, `Manifest.sig_v1_until_ms`, `otter-admin manifest sign --sig-v1-until` (once), nodes/admin/news key sign v2 after the cut-over (D109, D110); `REKEY` record (type 18) revokes the old account and hands name, rank and admission to the new one, `network.publish` takes `REKEY` and network-authored `INVITE`, `otter-admin user rekey NAME --old` / `--new` (D111); `NodeInfo.no_backups`, `otter-admin node set-no-backups`, backup handoff with `PeerHoldsQuery`/`PeerHolds` to `min(2, other nodes)` (D113); restore tunnel `<path>/tunnel?to=` riding the peer session with `PeerTunnel*` frames, TLS ends inside the target node (D114); migration 0015 | v1/v2 verification and v2 signing after the cut-over (`SigContext`); `RekeyVerifier`/`RekeyApplier` (Room v9 `rekeys`): chat moves to the new account, «ключ безопасности изменился» (`SYSTEM_KEY_CHANGED`), «Код аккаунта» in Профиль; groups swap a re-keyed member by one deterministic phone, a `rekey` revocation waits ≤ 14 days (D112); group states of revoked or re-keyed signers refused (D134); restore through a `no_backups` node's tunnel with TLS pinned to the target, retried over the tunnel after a direct freeze (D114) | a record from another network is refused after the cut-over; a lost phone's account moves to a new phone in two admin steps and contacts keep chatting; a backup never rests on a `no_backups` node and a phone in Russia restores through it — **built 2026-11-16; rollout pending** (nodes 0.10.0 → app 0.10.0 → every phone updated → cut-over manifest; then `no_backups` for the node in Russia) |
| M9.4 | Operations hardening (server 0.10.1, app 0.10.1 (14); plan `superpowers/plans/2026-11-14-m9-security-hardening.md` Tasks 61–72) | disk floor with low/critical/full levels (D118); per-IP connection, request and public-method limits, per-user write rate (D116); 256 MiB undelivered messages per author (D117); `status.json`, `otter-node status`, `/metrics` on loopback, health block in `status.sh` (D119); sandboxed units 3.8 → 1.5 / 9.0 → 0.5, `sandbox-setup.sh`, read-only `harden-check.sh` (D120); replication keep-alive was already done (D115 = D130); no DB migration | app lock with PIN/biometric, private notifications while locked, «Запрет скриншотов» (D121); «Состояние сети» with per-node history and the battery helper (D123); «Оформление», «Фраза восстановления», settings in the guide's order (D124); no rename screen (D122) | [11](11-deployment.md) §14 takes a reader from an empty admin machine to two phones chatting through three nodes; limits, disk floor and monitoring hold on a VM; the app lock cannot be bypassed from notifications or recents — **merged 2026-11-18** (VM and emulator acceptance passed; on Android 13+ recents opened from inside the unlocked app shows the live window, owner tests later); **rollout pending** (Task 73: nodes 0.10.1 with `sandbox-setup.sh`, then app 0.10.1; see M9.4 notes) |
| M9.5 | Member privacy and the network code (server 0.11.0, app 0.11.0 (15); after M9.4, before M10; spec `superpowers/specs/2026-11-15-m9-5-member-privacy-design.md`, plan `superpowers/plans/2026-11-18-m9-5-member-privacy.md`) | `directory.sync` and new `directory.list` return the caller's visible set with invite ancestry (D135); `directory.get` by id (≤ 256) and `directory.lookup` exact username, 30/h and 200/day per account (D137); `DirectoryEntry.listed` (12); `LoginResponse.server_version` (4) for members only; `otter-admin network code` (D139); the `directory` event stays a broadcast (D138); no DB migration | catalog of listed, related, chat and group contacts in «Написать» and the group pickers (D136, Room v10); search with «Найти @name» and a person card; tappable `@username` in messages; «Поделиться именем пользователя»; «Показывать меня в каталоге сети» (off by default); unknown senders, recipients and group members fetched by id; network code on the join screen and in «Состояние сети» with each node's version; «Сеть изменилась» warning (D139) | a member of family A cannot see family B in «Написать»; `@username` sent in a chat opens that person — **built 2026-11-19; owner test and rollout pending** (every node first, then the APK) |
| M10 | 1:1 video calls (server 0.12.0, app 0.12.0 (16); after M9, owner 2026-11-15; was M8.5; spec `superpowers/specs/2026-11-15-m10-video-calls-design.md`, plan `superpowers/plans/2026-11-15-m10-video-calls.md`) | camera on/off at any time in any call (first offer audio-only, video added by one re-offer after the answer, then `setTrack` only, D125), TURN `relay_kbps` 200 → 2000, per-call bitrate logging | 720p ≤ 1.5 Mbit/s with automatic downgrade, manual «Экономить трафик» (360p ≤ 500 kbit/s), front/back switch, picture-in-picture, audio-only pause on throttled links; camera starts only on the user's tap, answering never turns it on | same two phones hold a 5-min video call over the relays; throttled link degrades to audio instead of dropping — **done 2026-11-26** (see M10 notes; real-network rows open) |
| M11 | Location sharing (server 0.13.0, app 0.13.0 (17); after M10; spec `superpowers/specs/2026-11-25-m11-location-sharing-design.md`, plan `superpowers/plans/2026-11-26-m11-location-sharing.md`) | proto `DataMessage.location`, `Content.location_update` (nodes see ordinary envelopes, D140); phone RPC `tiles.get` (members, z ≤ 14, 600/min, 4 slots per session → `RETRY_LATER`), LRU disk cache `<data_dir>/tiles`, HTTPS upstream (`[tiles] upstream`, TileJSON or template, 20/s, 32 in flight), peer frames `PeerTileGet` / `PeerTile` for nodes without upstream, never forwarded (D141); `tiles=` in `status --line`, `otter_tiles_*` metrics; `[tiles]` in 0.13.0+ bundles, `deploy/tiles-upstream.sh`; no DB migration | 📎 menu «Фото» / «Местоположение» (D143); pin or live share (15 min / 30 min / 1 h / 8 h / until stopped) in 1:1 and group chats; `LiveLocationService` (location FGS, no lease, D142); MapLibre 11.13.5 drawn only through `TileBridge` → `tiles.get` (D144); location bubble with a map snapshot or the coordinates card, live map, sharing strip; Room v11 (`live_locations`, `LOCATION`); group outbox expiry fixed (D140) | a pin and a 15-min live share between two phones, the watcher sees the dot move and the end; the node in Russia gets map pieces only through a foreign peer — **built 2026-11-26; owner phone test, rollout (nodes, `tiles-upstream.sh` on the foreign node, APK) and merge open**
| M12 | Per-chat mute (app 0.14.0 (18), server unchanged 0.13.0 — proto copy only; after M11; spec `superpowers/specs/2026-11-26-m12-chat-mute-design.md`, plan `superpowers/plans/2026-11-26-m12-chat-mute.md`) | `backup.proto`: `BackupConversation.muted = 9`, `BackupSnapshot.news_muted = 14`; nodes never told (D146); no server code change | Room v12 `conversations.muted`; bell in every chat's top bar (news too); chat list 🔕, grey badge, long-press «Без звука» / «Включить уведомления»; `MessageNotifier` skips muted chats, calls still ring | a muted chat makes no sound and no notification while its grey count grows; a call from it rings |
| M13 | Files and shared media (app 0.15.0 (19), server unchanged 0.13.0 — proto copy only; after M12; spec `superpowers/specs/2026-11-28-m13-files-and-shared-media-design.md`, plan `superpowers/plans/2026-11-28-m13-files-and-shared-media.md`) | `content.proto`: `DataMessage.file = 6` → `FileShare` (D147); parts are ordinary blobs (≤ 100 MiB, 7-day expiry), nodes see nothing new; no server code change | any file up to 1 GB in 1–11 parts of 99 MiB with fallback text for older apps, receiver checks, risky-file warning, never auto-downloaded (D147); original-quality photos without location or camera details (`ExifStripper`); `FileContentProvider` proxy descriptor (no plaintext on disk), «Сохранить в Загрузки», «Поделиться»; `FileTransferService` (`dataSync`, lease only while parts move, D148); `:feature:media`: contact profile from the 1:1 header, group info card, «Вложения» tabs Фото / Файлы / Ссылки / Места (D149); Room v13 (`attachments.part_index`, `FILE`) | a 300 MB file goes between two phones with the receiver in the background (notification shows, then disappears); a 1.2 GB file is refused; an original photo arrives without GPS; an `.apk` warns; profile and tabs list the chat's items; a 0.14 app shows the fallback text |
| M14 | Photo editor and alignment pass (app 0.17.0 (21), server unchanged 0.13.0, no protocol change; after DSK1 (0.16.0); spec `superpowers/specs/2026-11-30-m14-photo-editor-and-alignment-design.md`, plan `superpowers/plans/2026-11-30-m14-photo-editor-and-alignment.md`) | none (app only) | «Изменить» in the photo preview: crop (Свободно · Исходный · 1:1 · 4:3 · 3:4 · 16:9), «Повернуть», «Отразить», applied at full resolution at send time, no metadata; «Без сжатия» + edit = q95 ≤ 4096 px without the strip question (D159); 25 alignment fixes from the 2026-11-30 audit — composer axis, file bubble slot, undecryptable chip, group header, call grid, settings text/trailing columns, initials in dp, phrase grid, centred labels (D160) | a gallery photo cropped to 1:1 arrives square; turn + mirror arrive as shown; an edited original has no location and no «Сжать / как есть» question; composer buttons on one line; group name centred; call buttons on one grid |
| M15 | Pinned messages (app 0.18.0 (22), server unchanged 0.13.0 — proto copy only; after M14; spec `superpowers/specs/2026-11-30-m15-pinned-messages-design.md`, plan `superpowers/plans/2026-11-30-m15-pinned-messages.md`) | `content.proto`: `Content.pin = 8` → `PinMessage` (D161); `backup.proto`: `BackupSnapshot.pins = 15`; no server code change | long-press «Закрепить» only for me or for both/everyone, «Открепить» the same way; strip under the chat header with jump and cycle; «Закреплённые сообщения» list; ≤ 10 per chat; silent grey lines; pending pins; Room v14; backup (D161) | a pin for both shows on the other phone with a grey line and no sound; a pin «только у меня» stays local; an 11th pin drops the oldest on both phones |
| M16 | Profile photos (app 0.19.0 (23), server unchanged 0.13.0 — proto copy only; after M15; spec `superpowers/specs/2026-11-30-m16-avatars-design.md`, plan `superpowers/plans/2026-11-30-m16-avatars.md`) | `content.proto`: `Content.profile = 9` → `ProfileUpdate` (D162); `backup.proto`: `BackupSnapshot.avatars = 16`; no server code change | Settings → Профиль: choose / take / remove a photo, round 1:1 crop in the M14 editor; ≤ 640 px, ≤ 96 KiB JPEG without metadata; sent E2E to chat partners and group members (eager on change + catch-up before the next message); receiver checks; photo instead of initials wherever a person is shown; full-screen viewer; Room v15; backup (D162) | A sets a photo → B sees it in the list, header, profile and viewer; a group member sees it without a 1:1 chat; removing it brings back initials; people found only in search keep initials |
| M17 | Security pass (server 0.14.0, app 0.20.0 (24); after M16; source [12](12-improvement-plan.md) B1.1–B1.8; spec `superpowers/specs/2026-12-01-m17-security-pass-design.md`, plan `superpowers/plans/2026-12-01-m17-security-pass.md`) | proto `LoginRequest.app_version`/`client`, `ClientKind`, `PeerTunnelOpen.source`, `PeerProveQuery`/`PeerProve` (peer frames 18/19), `FirstSeen`; migration 0016 (`prekeys.created_ms`/`record_key`, `first_seen`, `app_versions`); newest `created_ms` keeps the signed/Kyber prekeys, `register` refuses far-future prekeys, replicated ones > 24 h ahead never replace them (D163); `apps=` in `status --line`, `otter_app_versions`, `manifest sign --min-app` (D165); per-phone restore sources through the tunnel with a 4× relay cap (D166); proof of storage before a `no_backups` node deletes a backup blob, `handoff=waiting:N` (D167); unknown names and decoys answer Argon2 P2 (D168); `admin.first_seen` and `user list` backdated-invite flags (D169); network-key runbook in [08](08-operations.md) | signed + Kyber prekey rotation every 7 days, 30-day retention, ids wrap to 2 (D163); frame guard on every node connection, no connection reuse (D164); login sends version and client, «Приложение устарело для этой сети» banner (D165); Argon2 P2 (128 MiB, t 4), largeHeap, decoy republished with P2, «Обновите защиту копии» once per install + row dot (D168) | a 2 GiB frame header fails before the payload; a lying or relaying peer cannot make the `no_backups` node drop a backup; one guesser through the tunnel no longer slows other phones; rotation after a clock jump of 8 days; banner after `--min-app 25`; `user list` flags a fixture account |
| M18 | Design polish (app 0.21.0 (25), server unchanged 0.14.0, no protocol change, Room unchanged; after M17; plan `superpowers/plans/2026-12-01-m18-design-polish.md`, findings F1–F14 from the 2026-12-01 screen tour) | none (app only) | every Material 3 colour role from `OtterPalette` (no baseline lilac); Settings section headers and a «Сеть» row; readable network reasons and a battery row; message menu at the bubble with a highlight and icons; status row for «Быстрые уведомления»; one intro layout (Lock, Backup, Phrase with «Включить блокировку Otter», Invite error); matching titles and trailing counts; one search field (New chat, New group, Add members); call captions and a data-saver icon; empty states with icons (D170) | Roborazzi at 360/411 dp, font 1.0/1.3, light and dark; emulator walk-through m8_api34 (light, dark) and m8_api30 at font 1.3: every F row, video captions readable in the light theme, the menu on the latest, a mid-screen and a tall message, phrase → lock → back |

Recommended build order is M0→M9 (M6.5 before M7; calls M8 before hardening M9, video M10 after M9 (owner 2026-11-15), location M11 after M10, owner request 2026-11-13); M7 can move earlier if blocking is immediate
(the transport interface exists from M1, so only the REALITY implementation is deferred).

## V1.x (after M9)

* **Instant mode**: optional persistent connection (foreground service, adaptive keep-alive) for phones where FCM is
  late or missing; also lets SAVER phones ring for calls (P8, D61).

* Voice messages in the UI (protocol/node already support generic blobs; D18). Files: done in M13 (D147).
* Other services on the owner's servers (not Otter): keep them off the public internet (owner, any time).
* REALITY in the app (libXray via gomobile, SOCKS5 on `127.0.0.1` with random per-session credentials), if a
  domestic node is not enough (D75).
* CDN-fronted WSS (`via_cdn`), if phones ever need to reach a foreign node directly (D75).
* Optional upload of the phone's connectivity log to a node (today: view + share only, D74).

## V2 (later)

* Group calls; media relay between nodes over the mesh / REALITY (1:1 calls are M8/M10).
* Multi-device (phone + tablet/desktop): per-device keys, already addressable.
* Desktop client.
* Sealed sender (hide sender from nodes).
* Disappearing messages, typing indicators, reactions, message edit/delete-for-everyone.
* Avatars and encrypted profiles (the display name is editable since M1.5, D39).

## Resolved questions

See D13–D17 in [00](00-decisions.md): name **OtterMSG**; display names visible to nodes;
**APK** distribution; admin = owner + one shared copy of the admin key; **all messages kept**
on the phone.

## Open questions

None currently.

## M11 notes (2026-11-26)

Built (D140–D144): server — proto `Location`, `LocationUpdate`, `TileRequest` / `TileResponse`, `PeerTileGet` /
`PeerTile`; `internal/tiles` (`Valid`, `Check`, LRU `Cache`, HTTPS `Upstream`), `internal/replication/tiles.go`
(`FetchTile`, `serveTile`), `internal/service/tiles.go` (`TilesGet`, `Tiles.Local`), gateway `tiles.get`, metrics and
`status --line` `tiles=served/hits`, `deploy/templates/node.toml.tiles`, `make-bundle.sh` (0.13.0+ only),
`deploy/tiles-upstream.sh`. App — `NodeApi.tile` (`TileBusyException`), `core/data/location` (`LocationCodec`,
`UpdatePolicy`, `LocationSender`, `LiveLocationApplier`, `LiveShares`, `LiveShareLoop`, `PositionSource`), Room v11,
`LiveLocationService`, `PositionSources` (fused / platform, `CoarseFixFilter`), `StopShareReceiver`, channel
`location`, `:feature:location` (MapLibre 11.13.5, `MapInit`, `TileBridge`, picker, live map, bubble, strip), the
📎 menu, fixed «📍» labels in the chat list, notifications and message info.

Build-time facts and deviations from the spec and the plan:
* Server: the cache root is resolved through symlinks (a restart finds the pieces again); unreadable entries are
  skipped on open. Tile error texts never contain coordinates, and `Tiles.Local` (what a peer is answered from) returns
  plain sentinels. At most 32 distinct pieces are fetched from the upstream at once (memory bound against a slow
  upstream). `tiles.get` runs off the session's read loop in 4 slots per session; when all 4 are busy the request is
  answered `RETRY_LATER` at once (a map view asks for many pieces together). Peers never forward a `PeerTileGet`. A peer that let a
  piece request time out is skipped for 10 min; a new session to that peer clears the mark (a short outage costs no
  10 min without pieces). If
  the tiles cache cannot be opened at start, the node does not start (as built; the owner may prefer "start without
  maps").
* The tiles config is a `[tiles]` section of `node.toml` (not `tiles_upstream` / `tiles_cache_mb` keys), written
  only into 0.13.0+ bundles with the header active and the keys commented; the upstream is switched on per node with `tiles-upstream.sh` (not by
  `add-node.sh` / `upgrade.sh` defaults). The peer used is any live peer, not one that "advertises upstream access".
* App: group outbox items now honour their expiry (the D140 gap: group envelopes never expired); parked group
  envelopes whose record expired are dropped quietly. A live share's end is counted from `min(sent_ms, received_ms)`
  (the spec said `sent_ms`). A start with an unknown period becomes a pin. The author's stop counts after they left
  the group; leaving stops our shares there first (the stop is encrypted before the leave, so it still goes out; every other group message queued before the leave is sealed the same way and sent instead of failing), a stored group record is re-checked before each send and re-signed without any recipient revoked or removed since it was sealed (D104; the 1:1 path already refused revoked recipients), and
  a phone applying a removal (or a revocation / re-key) ends that member's shares itself (final review I1). A timed
  share sends no stop at its end (receivers end it by their clock). The map's OkHttp client asks at most 4 pieces at
  once (the node's 4 tile slots per session). Location sends keep the composer draft. The 📎 attach menu is new (D143; the spec assumed one existed).
* `LiveLocationService` declares `location|shortService`: the short-service type only satisfies a start Android
  refused for location, then the service stops (the loop never runs under it). Fixes without an accuracy are dropped;
  `CoarseFixFilter` drops a fix more than 4× worse than the best of the last 30 s.
* Map: glyphs are bundled but requested through `TileBridge` (an unbundled range → empty 200, `no-store`); gzip
  pieces are unzipped by the bridge (MapLibre parses only plain pieces; found in the emulator run, `e3fe8ea`); the
  map zooms in when the first position arrives (`50f0c68`); MapLibre logging is silenced (it names tile coordinates).
  No app-side disk cache of our own: MapLibre's cache keeps bridge answers 30 days.
* The APK grows by ~24 MB (MapLibre's native library for two ABIs). MapLibre 13.x exists; switching is an owner
  decision.

Local results (2026-11-26; checklist `otter-android/docs/m11-manual-test.md`): two emulators (`m8_api34`, `m8_api30`)
on a throwaway two-node network on 127.0.0.1 (the PC's OpenSnitch drops new binaries' LAN connections; phones reach
their nodes with `adb reverse`), node `x` with an HTTPS stub upstream (self-signed, trusted via `SSL_CERT_FILE` for
that process only; no test switch added to the node), node `y` without upstream. Rows 1–6 PASS: pin with a map
picture, 15-min live share following a 10-point `geo fix` walk (`y`: `tiles_peer 30`, `tiles_upstream 0`), stop from
the notification, reboot of the sharing emulator → share ended 11 s after the app started, lock-screen
«📍 Местоположение» without coordinates, permission refusals → «Открыть настройки». No tile coordinates and no WARN /
ERROR lines in the node logs. Map text needs `-gpu host` on emulators (SwiftShader draws no MapLibre text).

Open (owner): phone rows 7–13 on the real nodes, rollout, the merge. Rollout order: upgrade the foreign nodes first
(`upgrade-all.sh 0.13.0 --only LABEL`) and turn their upstream on (`deploy/tiles-upstream.sh LABEL on`) **before**
ru-1 (which stays off and asks its peers); at least one foreign node must have the upstream on, or no maps load
anywhere. Then ru-1, `release-apk.sh 0.13.0`, news. Decisions to revisit: tiles cache failure stops the node;
MapLibre 13.x for a smaller APK.

## M10 notes (2026-11-26)

Built (D125–D129): server — `[turn] relay_kbps` default 2000 (the `turn on` line shows it), one `turn allocation
closed` line per allocation with avg/peak kbit/s and limiter drops per direction (`internal/turnsrv/relay.go`, meshsim
`TestTurnRelayLogsBitRatesWhenAnAllocationCloses`), `deploy/turn-kbps.sh LABEL KBPS`, proto `CallMessage.media`
(`CallMedia`), `CallOffer.video` / `add_video`, `CallAnswer.video`. App — `VideoState` and the add-video negotiation in
`CallStateMachine`, `VideoWatchdog`, `CallManager` (`CallMedia` non-urgent, saver default, stats sampling),
`MediaEngine.addVideo/setCamera/setPaused/switchCamera/setSaver/stats/peerVideo`, `WebRtcEngine` video (shared
`EglBase`, caps, camera switch), `VideoSinks`, the call screen (remote video, draggable mirrored tile, camera / switch /
saver buttons, notices), camera permission on the first tap, `camera` FGS type while on, pause when hidden or locked,
picture-in-picture, «Экономить трафик в видеозвонках» (the row under «Звонки только через сервер»), privacy guards
(`VideoPrivacyTest`, `CameraEntryPointsTest`, notifications without pictures), instrumented `VideoLoopbackTest`.
Robolectric + **Roborazzi 1.59.0** screenshots were added (test-only; PNGs under `build/`, not committed).

Deviations from the spec and the plan:
* **The JSEP/`recvonly` finding (amendment A, D125).** The spec assumed an app before 0.12.0 answers a video offer with
  `recvonly`. On the emulator (Task 11) a 0.11 app instead **crashed natively** in `setRemoteDescription`
  (libwebrtc `front() called on an empty vector`, SIGABRT): its factory has no video codecs. So the first offer stays
  audio-only in every call; 0.12 apps announce `video` in offers and answers, and the caller adds video with one
  `add_video` re-offer after the answer (10 s caller / 20 s callee timeout → no video in that call). The camera button
  stays disabled until the exchange ends (≈ 1 s). Also confirmed: the answerer must make the transceiver created by
  the remote offer `sendrecv` itself (JSEP matches only `addTrack` transceivers).
* **Test bursts (D126, owner question 1).** The estimate cannot rise while only audio flows, so a paused call sends
  short bursts of video (15 s, 30 s, 60 s, then every 2 min; ≤ 5 s unless ≥ 400 kbit/s; 15 s ≥ 400 resumes).
* While the screen is off or locked, sending stops but the capturer stays open (camera indicator on, D127); the unlock
  needed an **exported** `USER_PRESENT` receiver on Android 14 (fix `75ec9ef`, found in the emulator run).
* The camera is optional hardware (`uses-feature … required="false"`); no Room change.
* The relay's one-second token bucket lets a busiest-second peak reach up to 2 × `relay_kbps` without drops (D129).

Local results (2026-11-26; checklists `otter-android/docs/m10-manual-test.md`, `otter-server/docs/m10-manual-test.md`):
two emulators (API 34 and API 30) on a throwaway two-node network with TURN, relay-only. Phone rows 1–12 PASS: camera
dialog on the first tap, peer video ~2 s after the tap, avatar < 1 s after camera off, camera switch, no video while
ringing or locked and the answering phone's camera off (row 4 adapted: since amendment A the caller's camera cannot
be on before the answer), camera refusal and «Настройки», in-call and Settings saver (capture 640×360@20), PiP 9:16
with a working end-call action on both API levels, lock/unlock (after `75ec9ef`), weak-link pause on a 200 kbit/s
throttle in 10–19 s and video back 133–143 s after the limit was lifted, 0.11.0 ↔ 0.12.0 calls audio-only both ways
with «У собеседника старая версия» and no crash, `adb install -r` over 0.11.0 keeping account and chats. FGS types
`phoneCall|microphone` → `+camera` while the camera is on. Server rows 1–3 PASS: `make check`, meshsim TURN tests ×3,
`scripts_test.sh` in a copy; `turn on … "relay_kbps":2000` with no setting; one closed line per allocation, no names
or addresses, `rate_limited` false everywhere; peaks 0–835 kbit/s except one line with a single 3152 kbit/s second
(average 129, 0 drops; see D129; a repeat peaked at 515). Emulator scenes are mostly static, so the encoder used far
less than the caps.

Open (owner, real phones and nodes): phone rows 13–18 (5-min relay video call, ~200 kbit/s hotspot, answering while
the caller's camera is on, Bluetooth headset, «Запрет скриншотов» with PiP, node log peaks after row 13) and server rows
4–6 (`upgrade-all.sh 0.12.0` on every node, `turn-kbps.sh LABEL 2000` on every node, `turn allocation closed` lines
after the call). Rollout: every node, then the rate, then the APK and the 0.12.0 news (plan Task 19). Noted, not
changed: the owner may want the capturer stopped on lock; a ~0.5 s black frame before the avatar when the remote camera
turns off.

## M9.5 notes (2026-11-19)

Built: server — `internal/service/visibility.go` (`VisibleDirectory`, `DirectoryGet`, `LookupUsername`, D135, D137),
`internal/store/visibility.go` (inviters, invitees, rivals, re-key links), gateway `directory.list/get/lookup`,
`LoginResponse.server_version` (D139), package `internal/netcode` and `otter-admin network code`. App — `NodeApi`
`directoryList/Get/Lookup` with the old-node fallback, `DirectorySync` (visible set, then chat and group partners by
id, `listed` / `related`, own `listed` restored from a newer own entry), Room v10 (`contacts.listed`,
`contacts.related`), `UsernameLookup` and `PersonFinder`, `PersonCard` (`core/ui`), «Написать» search, `@username`
links in messages, «Поделиться именем пользователя», the settings switch, network code on the join screen and in
«Состояние сети» with node versions, «Сеть изменилась».

Deviations from the spec: the clash tag has 8 hex digits; `directory.list` has no `since`; the `directory` event stays a
broadcast (D138); answers carry the invite ancestry (D135); the node version travels in the login answer, not in
`hello`; «Сеть изменилась» is a dismissable warning, not a stop screen; the switch sits in the settings list after
«Запрет скриншотов» (no «Приватность» section); no `Manifest.directory_full_until_ms` (no transition period).

Known limits: apps up to 0.10.1 show ancestry entries in their lists until updated and cannot read messages from a
sender outside their visible set (the messages wait on the node until the update); a phone that stores only the losing
account of a username clash answers the plain name from its store with that account (`name#tag` is exact); the
«Сеть изменилась» warning rarely shows, because a node of another network usually refuses the login first.

## M9.4 notes (2026-11-18)

Built: server — `internal/service/disk.go` (`DiskGuard`, levels ok/low/critical/full, 64 MiB reserve, `[limits]
disk_floor`, D118); package `internal/limits` (keyed token buckets, per-source connection limit with 429, IPv6 per
/64, counters → `otter_rejected_total{kind}`), gateway request / public-method / per-user write limits,
`[limits] conns_per_ip`, `requests_per_ip` (D116); `Store.PendingEnvelopeBytes` and `[limits] user_pending` (D117);
package `internal/metrics`, `status.json`, `otter-node status [--line|--json]`, `[metrics] listen` on loopback (D119);
deploy — `status.sh` health block, `harden-check.sh` + `bundle/harden-report.sh`, sandboxed `otter-node.service` /
`otter-backup.service`, `sandbox-setup.sh`, `upgrade-all.sh --no-sandbox` (D120). App — `AppLock` (Argon2id PIN,
timeouts, persistent backoff), lock screen, biometric (`androidx.biometric 1.1.0`, `fragment 1.8.9`, `MainActivity` is a
`FragmentActivity`), private notifications while locked, app-wide «Запрет скриншотов» on a counted `SecureWindow`
(D121); «Состояние сети» + battery helper, «Журнал подключений» moved inside (D123); «Оформление», «Фраза
восстановления», settings order (D124). Docs — [11](11-deployment.md) §8 security checklist (firewall table,
provider-neutral cloud firewall, SSH/updates commands that `harden-check.sh` reads, shared hosts, sandbox) and §14
three nodes from scratch; [08](08-operations.md) Monitoring; D115–D124.

Deviations from the plan: Task 60 (replication ping) was built in M9.0b (D130), so D115 only points there; no
migration `0016_records_author` (the 0013 index `records_type_author` already serves the per-author sum); acks pass at
the critical disk level (they free space); the public-method limit also covers `network.publish` and `admin.users`;
backlog counts only records the peer would accept (no false lag for a `no_backups` peer); no `ProcSubset=pid` on the
node unit (hides `somaxconn`); `fragment 1.8.9` instead of 1.9.1; no rename screen (D122); owner defaults 2026-11-18:
app lock without a phone screen lock warns instead of refusing, Android ≤ 12 blocks screenshots while the lock is on,
call notifications keep the caller's name. The §14 guide follows D132: the node in the censored network is **not**
dial-out-only (the plan's "one of them dial-out-only" is kept only as a variant for a node behind NAT).

Open (Task 72 and later): the fresh-agent run of §14 on three local VMs (plan Task 71 Step 3: commands were checked
against the scripts' usage lines and code, not yet executed), `deploy/test/e2e-mesh.sh` with the sandbox, emulator rows
of the app lock, «Состояние сети» and «Оформление», versions 0.10.1 / 14, rollout to the real nodes (`upgrade-all.sh
0.10.1` installs the sandbox), then `harden-check.sh` on every node.
Checklists: `otter-server/docs/m9.4-manual-test.md`, `otter-android/docs/m9.4-manual-test.md`.
Commits: server `b366cb2`, `f3ef83e`, `916d143`, `3e046c0`, `8dff443`, `3673f36`; android `22d859a`, `141bed0`,
`452c018`, `00570c2`.

## M8 notes (2026-11-13)

**After the first real-network run (2026-11-14):** (1) TURN did not start on `eeee`: pion's relay allocator lists
network interfaces (netlink) and the systemd unit allowed only `AF_INET AF_INET6 AF_UNIX` → `turn-setup.sh` adds a
drop-in with `AF_NETLINK`, the unit template allows it (server). (2) Calls crashed in the **release** APK: R8 removed
WebRTC's `org.webrtc` / `org.jni_zero` classes that its native code looks up (`JNI DETECTED ERROR … java_class ==
null` in `JNI_OnLoad`); the emulator acceptance used unshrunk debug builds → keep rules in `proguard-rules.pro`,
verified with the R8 `staging` build on two emulators; app **0.8.1 (9)**. Lesson: acceptance runs must include a
shrunk build and a node under the real systemd unit.

Built: server — `Content.call = 6` (`CallMessage`), `STATUS_UNAVAILABLE = 9`, `TurnCredentials`, `PushStatus`
(02-protocol); `Store.Mailbox` skips and the janitor purges envelopes past `expires_ms`; optional `[turn]` config,
`otter-node turn keygen`, `check` line; netlog classes `auth`, `quota`, `listen`; `internal/turnsrv` (embedded Pion
TURN v5: TURN-REST credentials, own expiry check, per-user quota with reservations, per-node cap, per-allocation rate
cap, UDP-only IPv4 relays, peer deny list, own addresses blocked except own relay ports, stats file); RPCs
`turn.credentials` / `push.status`; relay started before WSS, a start failure leaves the node running; meshsim relay
across two nodes over UDP, TCP and TLS; deploy — `templates/node.toml.turn` in 0.8.0+ bundles, `install.sh` secret +
ufw question, `turn-setup.sh`, `upgrade-all.sh --no-turn`, TURN column in `status.sh`, `version_ge`, `TURN_PORTS`.
App — WebRTC M150 + core-telecom, `:feature:calls`, release ABIs arm64-v8a + armeabi-v7a, pure `CallStateMachine`,
`CallManager` (event loop, `CallLink`, `CallAlerts`, `CallStarter`), `TurnCache`, `WebRtcEngine` (relay-only, Opus
DTX), Room v8 (`call_outcome`, `call_duration_s`, `outbox.expires_ms`), call signaling through the outbox, call lines
in chats and the chat list, CallStyle full-screen ringing, `CallService` (`phoneCall|microphone`, Telecom, audio
fallback), call screen, chat call button, missed-call notifications, call lines in «Журнал подключений», «Звонки
только через сервер», full-screen-permission row, 0.8.0 / versionCode 8. Decisions D76–D81 (D6 revised). Plan:
`docs/superpowers/plans/2026-11-13-m8-audio-calls.md`; spec: `docs/superpowers/specs/2026-11-13-m8-audio-calls-design.md`.
Checklists: `otter-server/docs/m8-manual-test.md`, `otter-android/docs/m8-manual-test.md`.
Commits: server `8623d65`, `df6f716`, `2546f54`, `a4e7113`, `0cc988c`, `17c0d6c`, `6b9d305`, `bc65d8d`, `97f5922`,
`188c75a` (checklist); android `dee48ee`, `dfab2b5`, `60b3ff3`, `c3760a2`, `32a3eb1`, `51a6df4`, `d057138`,
`8def0e9`, `fbee406`, `dc98cce`, `c05ab41` (fixes from the acceptance run), `91acbe4` (checklist); docs `80e6c03`.

Versions: `github.com/pion/turn/v5 v5.1.3` (with `pion/stun/v4 v4.0.1`, `pion/transport/v5 v5.1.1`; MVS raises
`golang.org/x/time` 0.12.0 → 0.14.0), `io.github.webrtc-sdk:android:150.7871.04` (WebRTC M150),
`androidx.core:core-telecom:1.0.1`. `otter-node` (`-s -w`): amd64 **20.0 MB** (20 037 794 bytes, +0.48 MB), arm64
**18.6 MB** (18 612 386 bytes, +0.39 MB). Release APK ≈ **52.4 MB** (0.7.0: 51.5 MB; WebRTC adds 12.3 MB arm64 /
6.8 MB armv7 of native code, dropping x86_64 from release offsets most of it; the spec expected 70–80 MB); debug APK
111 MB (x86_64 included).

Local run (2026-11-13, development PC, throwaway two-node network `x` + `y` with TURN on the LAN address
`192.168.x.y`, one shared relay port range, `allow_private_peers`; two emulators, API 34 and API 30): two phones on
one node talked 2:55 (353 036 bytes relayed, allocations back to 0), cross-node call 0:55 with bytes on both relays;
UDP blocked inside the emulators → `call:relay-tcp`; relay-only off → `call:direct`; decline, no answer (45 s), busy
(emulator GSM call), full-screen ringing on a locked API 30 and API 34 phone, full-screen intents denied →
notification only + the Settings row; a 0.7.0 phone got no ringing and an empty chat (as the news says), and after
`adb install -r` of 0.8.0 (Room 7 → 8) kept its account and chats and rang. TURN over TLS was covered only by meshsim
(the local nodes have no TLS certificate).

Deviations / findings:
- **Pion v5 instead of v4** (v5 is the maintained line) and **webrtc-sdk M150 instead of stream-webrtc** (current
  milestone, 16 KB-aligned libraries), D76/D77.
- **Expiry check of our own** on every authenticated TURN request (pion's `OnAuth` does not fire for an expired or
  malformed username); pion's auth logger silenced; netlog lines rate limited (burst 20, then 1/s).
- **Quota reservations**: a slot is reserved in the quota handler and confirmed on allocation (stale after 5 s), so
  parallel Allocates on several connections cannot overshoot. Relays are UDP/IPv4 only; RFC 6062 TCP relays and
  RESERVATION-TOKEN ports outside the range are refused. The deny list also covers `0/8`, `192.0.0.0/24`,
  `198.18/15`, `240/4`, NAT64, 6to4, Teredo and `100::/64`.
- **Own addresses**: the relay drops writes to any address of the node except its own relay ports, so two phones on
  one node can talk; in meshsim (and the local run) all nodes share one relay port range because every relay has the
  same IP there.
- **TURN credentials on every call** (`dc98cce`, found in acceptance): with TURN switched off the phone kept dialing
  with cached credentials (up to 11 h) and the call failed after ringing instead of «Звонки недоступны»; the same
  would happen after `turn keygen --force`. The cache is now only a fallback when the request fails. Revises the
  spec's "cached until 1 h before expiry" (D79).
- `fbee406`: a call the other side ended was logged as `call:none` (no selected pair any more); the path seen 2 s
  after ICE connected is kept.
- `c05ab41`: the «Звонки недоступны» notice was emitted before the call screen subscribed (blank screen that closed);
  the last notice is replayed and cleared when a new call starts.
- `CallLink` with a `Provider<SyncEngine>` avoids a Dagger cycle (SyncEngine → MailboxReceiver → CallInbox →
  CallLink). Without Telecom the call still runs with a plain `AudioManager` fallback; a refused background
  foreground-service start rings with the notification alone and starts the service on Accept.
- `config`: `turn.relay_ip` must be IPv4; `tls_listen` defaults to `:5349` only when `[wss]` has TLS.
- Deploy: ufw is changed only on an explicit yes (default No), cloud firewalls by hand; a TURN failure in
  `upgrade-all.sh` is reported (`TURN NOT ENABLED`) but does not stop the rollout.
- Lint: `LocalDate.ofInstant` is API 34 (desugaring only in `:app`) → `atZone(...).toLocalDate()` (`d057138`).
- The 0.7.0 app acks an unknown `Content.call`, shows nothing, but creates an empty direct chat if none exists:
  accepted, told in the 0.8.0 news.

Open:
- Real-network rows: `upgrade-all.sh 0.8.0` on eeee and the domestic node, cloud firewalls, `status.sh` TURN on,
  packet capture on the relay (only DTLS/SRTP; needs root), RU mobile ↔ foreign Wi-Fi 5-min call, RU ↔ RU via the
  domestic node (waits for M7 Task 13), abroad ↔ abroad via eeee, ringing with the app swiped away (FCM), Bluetooth /
  speaker / proximity, Wi-Fi → mobile mid-call, a phone without push, release 0.8.0 via «Обновить» with news kept.
- Not fixed: a phone without push drops its connection seconds after leaving the screen, so it cannot ring (D61;
  Instant mode is V1.x). `push.status` only knows whether a push token exists, not whether any node can push. The
  «Звонки недоступны» screen shows no peer name. One full `./gradlew test` run failed intermittently and passed on
  the rerun.
- ~~Revoked users: `turn.credentials` must refuse them once revocation is applied (M8.1 / M9).~~ → built in M9.2 (D99, D108; rollout pending).

## M7 notes (2026-11-13)

Built: server — `NodeInfo.dial_out_only` (6) + `otter-admin node set-dial-out-only` / `node add-reality` (`node list`
shows the flags); `internal/netlog` (failure classes, `Classify`) and the merged 200-line `netlog` table (migration
0008); per-endpoint ranked dialing with demotion (`replication.MultiDialer`, `Ranker`), inbound/outbound/throttle
logging, `dial_out_only` skipping; `internal/reality` (embedded Xray-core REALITY server and client, keygen,
camouflage check); `[reality]` config, `otter-node reality keygen` / `reality-check` / `netlog`, `otter-node check`
verifies the key file; meshsim REALITY / fallback / probe / dial-out-only tests; deploy — `reality-setup.sh`,
`add-node.sh` dial-out-only question, `upgrade.sh` config rollback, netlog in `status.sh`, `CAP_NET_BIND_SERVICE` in
the unit. App — `FailureClass` + throttling demotion in `NodeSelector` / `ConnectionManager`, `NetLog` hooks, Room v7
(`net_log`, throttle columns in `endpoint_stats`, migration 6 → 7), Settings → «Журнал подключений» with
«Поделиться», 0.7.0 / versionCode 7. Decisions D70–D75 (D26 revised for REALITY). Plan:
`docs/superpowers/plans/2026-11-13-m7-dpi-transports.md`; spec:
`docs/superpowers/specs/2026-11-13-m7-dpi-transports-design.md`. Checklists: `otter-server/docs/m7-manual-test.md`,
`otter-android/docs/m7-manual-test.md`.
Commits: server `7587991`, `dada893`, `b90ec17`, `e49f19b`, `f44b3f3`, `a3ef6d1`, `4e68ec8`, `44b7a40`, `ecd3858`
(fixes from the local run), `0f1322b` (checklists), `6fb5022` (race fix from the final check); android `a957374`, `caca10a`, `7b14110`, `61d4a76` (checklist).

Versions: `github.com/xtls/xray-core v1.260327.0` (Xray 26.3.27); it requires `golang.org/x/oauth2` 0.30 → **0.34.0**
and `cloud.google.com/go/compute/metadata` 0.3 → 0.9. `otter-node` (`-s -w`): amd64 14.3 → **19.6 MB** (19 558 562
bytes), arm64 **18.2 MB** (18 219 170 bytes, +4.8 MB); the plan expected +20–30 MB. 564 app tests green.

Local run (2026-11-13, development PC, throwaway two-node network `fi` + `ru`): `ru` (dial-out-only) could not reach
`fi` over ws (manifest port closed), replicated over REALITY; a curl probe of the REALITY port saw the camouflage
certificate (`CN=*.google.com`); stats equal on both nodes. Emulator: 0.6.0 → 0.7.0 by `adb install -r` kept account
and chats; «Журнал подключений» and «Поделиться» work; switching to `fi` logged the refused `ru` attempt.

Deviations / findings:
- **Xray without its JSON loader:** `core.Config` is built as protobuf with only dispatcher, proxyman, policy, VLESS
  in/out, freedom, TCP and REALITY (no `infra/conf`, no `distro/all`) → +5 MB instead of +20–30 MB. Xray logs go to
  slog at warn/error only. `serverConfig` validates every field.
- **Idle timeout 24 h** instead of Xray's 300 s: peer sessions have no keep-alive and would be cut.
- **REALITY client:** `core.Dial` with `context.WithoutCancel` (core.Dial ties the tunnel to the context; the dial
  timeout's cancel would kill established links); no SOCKS5 inbound as the spec described. One Xray instance per
  endpoint config for the process lifetime. The first REALITY connection after start may wait ≤ 5 s (the reality
  library probes `dest` once). Two concurrent REALITY dials at `ru` start, dedup kept one (cosmetic).
- **Camouflage limit:** `www.microsoft.com` passed the TLS 1.3 / h2 / certificate checks but REALITY cannot mirror it
  (8273-byte Certificate record > xtls/reality's 8192 limit → "handshake did not complete"). `reality-check` now runs
  a loopback REALITY handshake through the site (`ecd3858`); examples in scripts and docs use `dl.google.com`.
- Xray's `core.New` writes `transport/internet` package globals; the node creates its REALITY server and client
  instances concurrently → data race (final `make check`). Instance creation is serialized by a package mutex (`6fb5022`).
- `nodecheck`: a REALITY endpoint shares the WSS secret path, so the endpoint check matched it and failed on pins;
  REALITY endpoints are now skipped there, and the check verifies the key file against the manifest's public key.
- `add-reality` refused `--plain` dev nodes (path only from WSS); now also from `WS_PLAIN` (`44b7a40`).
- Ranking/logging: netlog trimmed by `last_ms DESC, id DESC` (merging lines survive); a cancelled context
  (shutdown) is neither logged nor ranked; inbound handshake failures are logged by host without port (so they
  merge); a node-handshake failure after a successful dial is logged, not ranked down; an outbound session dropped
  < 2 min after ≥ 1 KB counts as `reset_after_kb`. Server ranking is in memory (restart = fresh).
- Fixed on the way: the flaky `TestRetryLaterDoesNotLoseRecords` (race in the test harness gates) and a real data race
  between the session cursor and `Status()` (`setCursor`).
- meshsim: the censor acts only after the first ru → fi session (else a race); the fallback test first teaches the
  ranking REALITY, then flips (WSS is first in the endpoint list).
- Deploy: `otter-admin node env` prints `OTTER_IP`; `reality-setup.sh` validates `--dest`/`--port`, cleans up with a
  trap, sends `health.sh` output to stderr, uses `grep >/dev/null` instead of `-q` (SIGPIPE under pipefail), runs
  `ufw allow` when ufw is active and reminds about the cloud firewall. `status.sh` uses one SSH call per node.
  Re-running `push.sh` / `add-node.sh` writes `node.toml` without `[reality]` → `reality-setup.sh --force` (key kept).
- App: `core:network` stays plain Kotlin; `ConnectionManager` ignores `CancellationException` closes (its own
  reconnect is not throttling), throttle window 2 min; the throttle window restarts when the count is 0; network type
  from `core.data.network.CurrentNetwork`; Room columns snake_case, schema `7.json` + `migrate6To7` test; demotion is
  per endpoint, not per network; icon `AutoMirrored.ListAlt`.

Open:
- Real-network rows (server checklist and phone rows 10–14): eeee with REALITY on :443 (other services untouched), the
  domestic node installed as dial-out-only (2026-11-15: wrong for Russia, every link ru-1 started froze; the node is
  dialed from abroad instead, D132), REALITY carrying replication with direct WSS blocked, a day on MTS /
  Beeline mobile, both phones on 0.7.0 via the news update. The VM e2e was not run for M7.
- News across the 0.6.0 → 0.7.0 update not checked on the emulator (no news key on the local network); check on the
  phones.
- Two concurrent REALITY dials at start (cosmetic, see above).
- The old `TestGraph` coroutine leak in the Android tests makes `runTest` flaky (`RoomNetLogTest` uses
  `runBlocking`); not fixed.
- No admin command to remove a REALITY endpoint (`add-reality` can only replace it).

## M6.5 notes (2026-11-13)

Built: server — records `ANNOUNCEMENT` (15) / `ANNOUNCEMENT_DELETED` (16) with validation against `Manifest.news_keys`
(6), store with `news_deleted` and revocation (`DropNewsExcept`), `news.publish` / `news.list` / event `news`, news push
under the D58 duty rule, APK store + `apk.get` + `otter-node apk import`; admin — `news init|show|revoke` (keyring,
go-keyring v0.2.6), `announce` (to every node, `--list`, `--delete`), manifest news keys; deploy —
`release-apk.sh`, `news-dialog.sh`, `upgrade-all.sh --no-news`; meshsim news tests. App — `AnnouncementVerifier`,
`NewsRepository` (news as `NEWS` messages, DB stays v6), news chat UI with link confirmation, channel «Новости»,
`ApkUpdater`/`ApkInstaller`, release signing via `keystore.properties`, 0.6.0 / versionCode 6. Decisions D64–D69.
Plan: `docs/superpowers/plans/2026-11-12-m6-5-otter-news.md`; spec:
`docs/superpowers/specs/2026-11-12-m6-5-otter-news-design.md`. Checklist: `otter-android/docs/m6.5-manual-test.md`.
Commits: server `508bb2e`, `af622a6`, `166dae0`, `07d704b`, `493ab6e`, `6eff863`, `c7e3218`, `f8751d1`; android
`ba8748a`, `4399a4c`, `f1b88fe`, `9326ce1` (build fix), `2329855`, `bcf10ea`, `2cccbff`, `6160bfb`, `6918f8c` (fixes
from the emulator run), `9fac69b` (checklist).

Emulator run (2026-11-13, `Medium_Phone_API_35`, dev mesh): rows 1, 2, 4–10 pass; 3 (FCM timing) and 11 (TalkBack walk)
need real phones. Update flow: corrupt APK on the nodes → «Файл повреждён» and the file deleted; correct APK → installer
→ 0.6.1 (7) with account and news kept. Battery-saver build got the notification after 12 min 25 s.

Deviations / findings:
- An announcement is named by the hex of its 16-byte record id (the plan's author‖id prefix is the same for every
  announcement of one key). Records no node accepted are not kept in the admin dir; deletions are saved as
  `news/<target>.del` and listed as [deleted]. `announce` validates locally before signing.
- `Store.Apply` returns true for an announcement already deleted (removed at once), so the push decision checks that
  the announcement is still visible. Fixed a data race in `Store.DropNewsExcept` (count captured after ctx cancel →
  atomic); the janitor and `TakePrekeys` use the same capture pattern and are worth a look.
- `otter-node apk import` does not open the DB (as root next to a running node it would leave root-owned -wal/-shm).
- `news-dialog.sh`: Latin `p` also skips, EOF cancels, edits are saved back to the draft, `--apk` requires
  `--version-code`; a failed or cancelled dialog does not fail the release. `release-apk.sh` checks every SSH target
  first and prints the dialog command when run without a terminal.
- Build: the owner's `google-services.json` has no `app.ottermsg.staging` client; variants whose applicationId is not
  in it now build without google-services and with `FIREBASE = false` (`9326ce1`).
- App: the APK FileProvider is a subclass `ApkFileProvider` (the manifest merger would clash with the photos provider),
  authority `${applicationId}.files`, cache path `apk/`. News notifications use their own query (newest unread NEWS
  within 3 days). Strings are duplicated per module. Release builds without `keystore.properties` are debug-signed.
- Emulator fixes: the news chat is dated by its newest announcement, not by arrival (a later member saw it on top);
  it is hidden while empty; its notification is cleared on delete/revoke.
- Dev mesh: `manifest publish` and `announce` need `--allow-plain` (plain `ws://`).
- Open: the downloaded APK stays in the app cache until the next update replaces it or Android clears the cache.
- Exported WebP assets total ~580 KB (over the 400 KB note already before the news avatar).

Production (Task 14, 2026-11-13, done by the owner): release keystore (`CN=Otter`), eeee 0.5.0 → 0.6.0 (all checks
PASS, push on), real news key + manifest v3, both phones moved to release signing via backup/restore, first
announcement `c9c08920d257` with the 0.6.0 APK on eeee. A message sent to a phone while its app was uninstalled is
lost («Could not read the message…», D53) — expected. Open: FCM timing of a news push, TalkBack walk (rows 3, 11).

## M1 notes (2026-11-11)

Verified: server `make check` green; Android `assembleDebug assembleRelease test` green (136 test runs);
`LiveNodeTest` green against `scripts/dev-node.sh`; manual checklist (`otter-android/docs/m1-manual-test.md`)
passed on two real phones (phone A, phone B) through one dev node: steps 1–13 pass, 14 (TalkBack) not tested.
APK: release (R8, unsigned) 46 MB, debug 66 MB.

Deviations from the M1 plan:
- Client subscribes to node events before `auth.login` (the node pushes queued envelopes right after login).
- `ConnectionManager.onConnected` runs with a per-connection session scope; `NodeApi` exposes the hello node id.
- Receipts only advance messages in the receipt sender's conversation.
- libsignal 0.106.2: `SessionBuilder(store, remote, local)` but `SessionCipher(store, local, remote)`; core library desugaring required.
- `invite.proto` / `prekeys.proto` set `java_outer_classname` (Java codegen name clashes).
- Build: Gradle must run on JDK 21 (system default JDK 25 is unsupported by Gradle 8.14); Ubuntu's OpenJDK 21.0.13 C2 JIT
  crashed during R8 — `gradle.properties` excludes the method and disables core dumps; Temurin 21 is the proven daemon JVM.

Open issues for M2 (all resolved in M2):
- ~~Replicated records must apply leniently~~ → merge rules in [03](03-mesh-replication.md#merge-rules-for-replicated-records).
- ~~`dev-node.sh` without `--keep` replaces the network~~ → reuse is the default; `--reset` asks for confirmation.
- ~~`RpcClient` event buffer can back-pressure the reader~~ → unlimited event channel, single collector.
- Debug APK above the 60 MB target (unminified dex, material-icons-extended).
- TalkBack pass of the M1 screens still to do.

## M2 notes (2026-11-11)

Verified: server `make check` green (16 packages, incl. `meshsim` scenarios 1–8 and replication tests, repeated runs
under `-race`); Android `./gradlew test assembleDebug` green; `LiveMeshTest` green twice against `scripts/dev-mesh.sh`
(the node the client uses is stopped; the client fails over within 15 s; the conversation reaches READ).
Manual checklist (`otter-android/docs/m2-manual-test.md`) on two real phones (phone A, phone B) against a
3-node `dev-mesh.sh`: steps 1–6 and 9 pass (failover of one phone, of both phones at once, the phones on different nodes,
full outage with messages kept PENDING and sent once afterwards) and step 8 (Wi-Fi switch). Steps 7 (manifest removing a
node) and 10 (force-stop) not tested manually; 7 is covered by `meshsim`/`SyncEngineManifestTest` only.
Found on the device and fixed: missing `ACCESS_NETWORK_STATE` permission crashed the app at start (Robolectric does not
enforce permissions).

Deviations from the M2 plan:
- Replication receiver skips only invalid records; any other apply error (retry-later or transient) ends the session
  without advancing the cursor (the plan skipped all non-retry errors, which could lose records).
- The created_ms retention guard applies to replicated records only.
- `NodeSelector.race`: a hello timeout counts as a failure (the plan's version hung the race); losers that connected just
  before cancellation are closed.
- Manifest fallback endpoints are kept for 7 days counted from when the **new** manifest arrived.
- A failed 24 h resend is not retried again (one attempt), so the outbox worker cannot spin.
- Data race fixed in `Store.Expire` (stats read after a cancelled write); `Replicator.ctx` is mutex-guarded.
- Gateway registers every connection at connect time so manifest events reach clients that have not logged in.

Open issues for M3+:
- Endpoint failure classification/demotion and the FCM wake-up path (docs/05) — M5/M7.
- Username conflicts (`name#xxxx`) have no UI yet — M9.
- ~~`PREKEY_CONSUMED` from a node not in the receiver's manifest version stalls that peer session~~ → skipped (M3).
- Debug APK above 60 MB (unchanged from M1).
- ~~Returning to the app during a reconnect backoff waits out the rest of the pause~~ → `ForegroundSync` retries at once (M3).
- ~~Instrumented smoke test on a device/emulator~~ → `SmokeTest` (M3).

## M3 notes (2026-11-11)

Verified: server `make check` green (16 packages under `-race`, incl. the SENDER_KEY validator cases, the skipped
unknown-node `PREKEY_CONSUMED`, gateway fan-out to 4 recipients and `meshsim` scenario 9). Android `./gradlew test
assembleDebug assembleRelease` green (221 tests; skipped: the live tests); `GroupFlowTest` (5 clients, real libsignal,
the plan's 8 scenarios) repeated 3× without failure; `LiveGroupTest` green against `dev-mesh.sh` (one client per node:
messages from each, READ aggregates, removal → the removed member cannot decrypt, the others keep chatting);
`SmokeTest` green on the AVD; `scripts/export-assets.py --check` green.
On the emulator (`Medium_Phone_API_35`) with two scripted members: welcome/no-chats art (light/dark, 200 % text), family
group creation, author names per series, aggregate statuses, menu above own/incoming bubbles, message info "2 of 2",
promote/remove/leave (last-admin hand-over), read-only state, coloured initials; the same group flow on the `staging`
(R8) build. Results per step in `otter-android/docs/m3-manual-test.md`; the steps needing two real phones are open.
APK: release (R8, unsigned) 48.96 MB, debug 69.5 MB; the design assets account for ≈ 0.63 MB.

How to run the instrumented smoke test: start the emulator (`~/Android/Sdk/emulator/emulator -avd Medium_Phone_API_35`),
uninstall any previous build (`adb uninstall app.ottermsg`), then
`JAVA_HOME=~/.gradle/jdks/eclipse_adoptium-21-amd64-linux.2 ./gradlew :app:connectedDebugAndroidTest`.
A fresh bootstrap invite for an existing dev mesh (for `LiveGroupTest`/`LiveMeshTest`) without `--reset`:
`OTTER_ADMIN_PASSPHRASE=dev-only-passphrase bin/otter-admin --dir .dev-mesh/admin invite bootstrap`, then
`bin/otter-node import --config .dev-mesh/a.toml <the printed Record file>`; the `otter://join/…` line is the invite.

Deviations from the M3 plan:
- `GroupRules`: with no local state, a version > 1 signed by an admin **of that state** is accepted (trust on first use)
  — members added later never receive version 1, so parking would lock them out. Version 1 not signed by its creator is
  rejected (it can never become valid). Recorded in D36.
- Group messages whose sender is not (yet) a member in our state are parked and retried after the next accepted state
  instead of dropped (dropped only when we are no longer a member); they are kept decrypted, because a sender key
  decrypts each message once (`pending_group_envelopes.decrypted`, `sent_ms`). Unplaceable entries after 7 days become an
  "undecryptable" event in the group's chat (by group id; else the only group containing the sender; else the direct chat).
- Sender-key distributions are outbox rows sent right before the group message in the same pass; a failing one keeps its
  own backoff and that member parks the message until the key arrives (the group is not blocked). A permanently failing
  one forgets the share so the next message queues it again.
- Receipts never create a direct chat (group members send receipts 1:1). READ receipts go one per author.
- Tasks 7 and 8 landed as one commit (they share `MailboxReceiver`/`Outbox`). `NewGroup` lives in `feature:groups`
  (shares the member picker; no feature→feature dependency). `GroupStore` also exposes contacts and the own id/name
  so the group ViewModels test against one fake. `core:ui` depends on `core:proto` to render `GroupEvent`s.
- Event texts use the "(а)" verb form and undeclined names (the actor's gender is unknown).
- The chat list's empty state waits for the first directory sync, or shows when the app cannot sync (offline/waiting),
  so it never stays blank. The "Написать" FAB is hidden while the empty state shows its own button.
- The four WebP drawables total 559 KB (plan expected < 400 KB); lossless 880 px kept (APK growth stays < 1 MB).
- Found in Task 13: the release build crashed when onboarding started — `Bip39` loaded its word list by a path relative
  to the class, which R8 repackages (latent since M1: the release APK had never been run). Fixed with an absolute path.
  New build type **`staging`** (release + R8, debug-signed, `app.ottermsg.staging`, plaintext allowed) to run R8 builds
  against dev meshes; the group flow was run on it.
- `dev-mesh.sh` on a LAN IP cannot be reached from the emulator (host firewall drops the emulator's TCP to the LAN IP);
  emulator runs used a mesh advertised as `127.0.0.1` plus `adb reverse tcp:<port> tcp:<port>`.

Open issues for M4+:
- Two-phone run 2026-11-11: rename, statuses/Сведения, add, remove, offline catch-up passed. Found: when the network
  came back while a connect attempt was in flight, the app ignored the change and waited out its backoff (≤ 72 s) —
  fixed (`ConnectionManager.networkChanged`: always re-race, backoff reset); retest Wi-Fi off/on with the app open.
- Still unchecked on phones (`m3-manual-test.md` rows 8, 19–21): menu at the top edge, splash, empty conversation art,
  TalkBack; themed launcher icon on a launcher with themed icons on.
- ~~The "Написать" FAB uses Material's default `primaryContainer` (lavender)~~ — fixed in M1.5 (outgoing-bubble pair).
- Group state is not part of any backup yet (M6); a restored phone will need the groups re-sent by an admin.
- Debug APK still above 60 MB.

## M1.5 notes (2026-11-11)

Built: `make release` (static, version-stamped, `SHA256SUMS`); `otter-node probe|check|backup`; `otter-admin dns
records|check`, `node set-ip|rotate-tls|drop-old-pins|env`, `version`; `deploy/` (`make-bundle.sh`, `push.sh`,
`upgrade.sh`, `check.sh`, bundle `install.sh`/`uninstall.sh`/`backup.sh`/`health.sh`, templates, `README.md`);
`directory.update` + `DirectoryEntry.registered_ms` (D39–D43); Android profile editing (`ProfileRepository`,
`feature:settings` with Settings/Profile/Edit name); the FAB colour fix.

Verified: server `make check` green; `deploy/test/bundle_test.sh` ok; **`deploy/test/e2e.sh` passed against a Debian 12
VM** (install, idempotent reinstall, upgrade 0.0.1→0.0.2, broken binary → exit 2 and still 0.0.2, checks all PASS,
daily backup, uninstall keeps data, reinstall over kept data, purge). Android `LiveNodeTest` and `LiveProfileTest`
passed against the VM over pinned TLS (IP-literal host). Android `./gradlew test` green (102 debug unit tests incl.
`ProfileTest` ×5, settings VM/Compose tests); `assembleRelease assembleStaging` under R8 without new keep rules;
SmokeTest green. Emulator (staging build, scratch mesh): rename online reached a scripted member; rename with all
nodes down showed the pending note, published ~12 s after they came back; 200 % font / 320 dp / dark fit.

Deviations / findings:
- `otter-node check` prints 5 lines: config, node key, manifest, **endpoint**, TLS pin (the plan's code had 4).
- `make-bundle.sh` checks the manifest by the bundle certificate's pin only (unique per node, so it also proves the
  node is listed); there is no separate node-id grep.
- `install.sh` imports invites through a copy in `/var/lib/otter` (the `otter` user can't read the root-only bundle
  directory) — found by the VM run.
- VM seed: cloud-init 22.4 fell back to `DataSourceNone` with the SMBIOS/HTTP NoCloud seed (sshd without host keys);
  `vm.sh` uses a vfat `CIDATA` disk instead (no seed HTTP server, no port 8099).
- A member who lost a replicated username clash (`name#hex`) can still publish profile updates: the store ranks such
  a local update like a replicated one instead of `ErrUsernameTaken`; `store.User.UsernameConflict` added.
- `DirectorySync` adopts the own entry's name only if its version is ≥ the local `entryVersion` (never an older one).
- Edit name: the cursor starts at the end (found on the emulator).
- SmokeTest fails with "No compose hierarchies" when the emulator screen is off: `adb shell svc power stayon true`.

Open issues:
- **VPS run** (Task 11): the owner deploys it from `otter-server/deploy/FIRST-DEPLOY.md` (new network, own
  domain, chosen later); results go into `m1.5-manual-test.md` rows 15–18. Until then the VM run stands in.
- Two-phone checks of `m1.5-manual-test.md` rows 10–13 (rename seen in groups, airplane mode, TalkBack, FAB with chats).
- ~~The M2 dev mesh still runs the M3 build~~ — restarted on the M4 build (which includes M1.5) on 2026-11-11.

## M1.6 notes (2026-11-12)

Built: `~/.otter-admin/hosts` (`label target [port]`, 0600) managed by `deploy/hosts.sh set|get|list|rm`;
`deploy/add-node.sh`, `deploy/status.sh`, `deploy/upgrade-all.sh`; `otter-node stats --config F`; tests
`deploy/test/scripts_test.sh` (offline), `deploy/test/e2e-mesh.sh` (two VMs), `make deploy-test`; `vm.sh` named
instances. Decision D49. Plan: `docs/superpowers/plans/2026-11-12-m1-6-server-scripts.md`; spec:
`docs/superpowers/specs/2026-11-12-ops-scripts-and-backup-design.md`. Procedure: [11](11-deployment.md) §11.

Deviations from the plan:
- `add-node.sh` gained `--version V` (tests must not bundle the owner's real release in `dist/`) and signs whenever
  the signed manifest lacks the node's pin, so a re-run after a failed sign works.
- A failure prints a one-line "re-run the same command" hint.
- `upgrade-all.sh` refuses unknown `--only` labels.
- The e2e-mesh bridge runs `apt-get update` before installing nftables.
- The replication check in e2e-mesh compares record counts: b starts with only the manifest from its bundle, so
  reaching a's 3 records means it pulled from a. A stronger check that writes user data on a is left for later.

## M4 notes (2026-11-11)

Built: server — `BLOB_META`/`BLOB_FETCHED` records with validation (D44), blob tables + chunk files + fetch-based
deletion with tombstones (D45), `blob.create|put|get|ack` with chunk verification and quotas (`[limits]`,
`[replication]`), peer chunk frames, background puller and on-demand proxy. App — `BlobCipher` (Tink streaming,
D46), DB v5 (`attachments`, held outbox rows, photo settings), `PhotoPrep` (D47), `MediaTransfers`, receive/download/ack,
composer gallery + camera, preview with caption, photo bubbles with honest states, viewer with zoom, save to gallery,
Settings → «Фото и память», chat-list «Фото» previews.

Verified: server `make check` green incl. meshsim: **20 MiB through the mesh with the upload node down** (acceptance),
proxy, not-yet-replicated → `RETRY_LATER`, partition A↔C via B, garbage chunks from a peer rejected. Android
`./gradlew test` green (incl. `PhotoFlowTest` ×9: send/download/decrypt/ack, offline upload before envelope, quota +
retry, manual policy and GONE, Wi-Fi-only, group of 3 with one blob, restart mid-upload, delete, unreadable source);
release/staging under R8 without new keep rules; SmokeTest green. Real processes: dev mesh restarted on the M4 build;
`LiveNodeTest`, `LiveGroupTest`, `LiveBlobTest` (20 MiB, clients on nodes a and c, 8.6 s) green; with node b killed
`LiveBlobTest` passed (8.4 s) and b, restarted, holds no rows or files for the blob. Emulator (staging): gallery and
camera photos to a scripted member, viewer zoom, save (Pictures/Otter, 1920×2560, no EXIF/GPS), camera denied dialog,
manual policy, clear cache keeps photos, offline send → delivered after reconnect (`m4-manual-test.md`).

Deviations / findings:
- Puller retry for a blob no peer has yet: 1 s doubling to 30 s (plan: a flat 30 s) — the meta replicates before the
  upload finishes, so a flat 30 s delayed every first pull.
- A node that was down while a blob lived and died gets only the `BLOB_FETCHED` (the meta record is deleted
  everywhere): no rows, no files, no tombstone; its fetch rows delete a late meta on arrival.
- `PhotoLoader` returns `android.graphics.Bitmap` (plan: `ImageBitmap`) so `core:data` has no Compose; the UI converts.
- `InputStream.readNBytes` needs API 33; `BlobCipher` reads chunks with its own loop (minSdk 26).
- Text messages: «Удалить у меня» still leaves their outbox row (as before); a photo still uploading also drops its held
  envelope. Receivers accept thumbnails up to 16 KiB (senders produce ≤ 4 KiB).
- `MessageRepository.queuePhoto`/`sendEncryptedFile` split out of `sendPhoto` (`LiveBlobTest` queues a raw 20 MiB file).
- `PhotoStore` also imports picked images and hands out camera files, so the ViewModel needs no Context.
- SmokeTest checks the merged camera FileProvider and the CAMERA permission (a fresh install shows onboarding, so the
  composer can't be reached).
- Found on the emulator and fixed: the preview showed the raw orientation; the preview overlay let touches and TalkBack
  reach the chat behind it (now a full-screen dialog); caption time left-aligned; tonal buttons in Material lavender;
  a duplicate «Фото и память» label in Settings (section now «Медиа»).
- Gradle treats a test task whose only change is environment variables as up to date: live re-runs need `--rerun`.
- A full `make check` once failed in meshsim while the emulator was also running (details lost; not reproduced in 9
  later runs); the multi-MiB blob scenarios now wait up to 1 minute instead of 10 s.
- APK: debug 70.1 MB (M1.5: 69.5), release 49.09 MB (48.98); no new heavy libraries (exifinterface only).

Open issues:
- Two-phone rows of `m4-manual-test.md` (11–17): photos both ways, group of 3, Wi-Fi-only on mobile data, a real
  portrait camera photo, TalkBack, 200 % font, Android 8–9 storage permission.
- No «Ответить» (quotes) for any message yet; several photos per send, video, files, voice — after V1 (D18).
- M6 backup blobs will need eager replication and a backup rule for `/var/lib/otter/blobs`.
- The VPS run of M1.5 is still open (`otter-server/deploy/FIRST-DEPLOY.md`).

## M6 notes (2026-11-12)

Built: server — persistent blobs (`BlobMeta.persistent`, ≤ 3 live per user), `BACKUP_META` validation and
latest-wins storage with superseded-blob deletion (D50), public `backup.auth` / `backup.fetch` with fake salts, rate
limits and a per-connection blob grant (D51), `backup.publish`, `PreKeys.installed_ms` and the install rule,
`LoginResponse` (D52), janitor rules (orphan persistent blobs after 7 days, `auth_failures` after 24 h), cut-off of
replaced installs (D56); migration 0005. App — `BackupKeys`, `PasswordPolicy`, `SnapshotCodec`, `BackupManager`,
`RestoreManager`, `InstallGuard`, `SessionResets` (D53), DB v6, Settings → «Резервная копия», restore onboarding
steps, `SupersededScreen`, «восстановил(а) аккаунт» chip, «Нет в резервной копии» photos (D54, D55). Decisions
D50–D56. Plan: `docs/superpowers/plans/2026-11-12-m6-backup-restore.md`; spec:
`docs/superpowers/specs/2026-11-12-ops-scripts-and-backup-design.md` Part 2. Checklist: `otter-android/docs/m6-manual-test.md`.

Verified: server `make check` green, incl. meshsim backup scenarios. Android unit suite green. Real processes:
`LiveRestoreTest` via nodes a→c, again with node b killed, and again after the gateway fix; `LiveNodeTest` and
`LiveGroupTest` green on the M6 mesh. Emulator (staging): rows 1–10 and 13 of `m6-manual-test.md` pass. Instrumented
`SmokeTest` 3/3. APKs: debug 70.69 MB (M4: 70.1), release 48.49 MB (49.09).

Deviations / findings:
- zxcvbn Maven coordinate is `com.nulab-inc:zxcvbn:1.9.0` (plan: `com.nulabinc`); it loads its dictionaries by absolute
  path, which is R8-safe.
- `FakeNode`: republishing a backup meta whose blob is gone answers INVALID, as the Go node does; the test was adjusted.
- `BackupManager` takes `Provider<OnlineApi>` (cycle SyncEngine → BackupManager → OnlineApi) and has a test-only
  `derive` hook for cheap Argon2 parameters; `RestoreManager` has the same hook and refuses when an account is
  already installed.
- `InstallGuard` syncs the directory before sending resets (a words-only restore has no contacts yet).
- `SnapshotCodec.import` merges (existing conversation reused, newer group state kept, entry version = max), so
  `addHistory` after a words restore works.
- All restore screens live in `screens/RestoreScreens.kt`; restoring shows a single «Ищем копию…» (no separate
  «Расшифровываем…» phase: `Restorer` has no progress API). `InviteScreen` takes a title and text for the link step.
- Found on the emulator and fixed (server commit 46a8759, D56): an online old install kept its session after a restore
  elsewhere and could take and ack the new install's mail. The gateway now closes replaced installs and refuses their acks.
- Restoring through a node the backup hasn't reached yet answers like a wrong password and counts a failed attempt
  (the node can't tell; D51). `LiveRestoreTest` waits for the real salt first.
- Bot incident: a scripted test member sent one message «привет от бота» to the owner's dev-mesh account (first contact
  in the directory) before the bot was limited to the emulator account.

Open issues:
- Two-phone rows 14–17 of `m6-manual-test.md`. Rows 11–12 are covered by unit tests only.
- Known limits: fake salts differ per node (someone reaching two nodes can tell which usernames have backups);
  messages that arrived for the old install after the last backup are lost (they trigger a reset); no media in
  backups; backups only while the app is in the foreground (no WorkManager).
- The VPS run of M1.5 is still open.
- Next: M5 (push), then M7.

## M5 notes (2026-11-12)

Built: repos — `.gitignore` for every private file, `.gitleaks.toml`, `scripts/secrets-check.sh` in both repos, history
rewrite of the author identity (D57). Server — `PushToken` payload + validation, migration 0006 and newest-wins storage
(D60), FCM HTTP v1 client and coalescing `Pusher` (D59), `[push] fcm_credentials`, `otter-node check` push line,
`pushDuty`/`maybePush` with the sending-peer rule (D58), `Gateway.Online`, `push.register`, `otter-admin node set-push`,
`deploy/push-key.sh`, PUSH column in `deploy/status.sh`. App — version footer (D63), `PushRegistrar`, `PushMonitor`
(FAST/SAVER), `SyncEngine` leases, 2 s head start in `NodeSelector.race`, `BackgroundSync`, `OtterMessagingService`,
`WakeWorker`/`SaverWorker`/`WakeScheduler`, `MessageNotifier` + `NotificationActionReceiver` + channels, notification
permission once, tap → chat, Settings → «Уведомления», `ic_stat_otter` (D61, D62). Decisions D57–D63. Plan:
`docs/superpowers/plans/2026-11-12-m5-push.md`; spec: `docs/superpowers/specs/2026-11-12-m5-push-design.md`.
Checklist: `otter-android/docs/m5-manual-test.md`. Commits: server `6385ab8`, `d44e7fa`, `70898dd`, `0a8bcbe`; android
`32d37d1`, `ff282d3`, `ad50623`, `c73c9c7`, `6946656`, `683988e`, `bbcdcc4` (fix), `4b88e16` (tests).

Versions actually used: server `golang.org/x/oauth2 v0.30.0` (+ indirect `cloud.google.com/go/compute/metadata
v0.3.0`). App `firebase-bom 34.0.0` (→ `firebase-messaging 25.0.0`), Gradle plugin `com.google.gms.google-services
4.4.3`, `androidx.work:work-runtime-ktx` + `work-testing` **2.11.2** (plan: 2.10.1, see the bug below),
`androidx.hilt:hilt-work` + `hilt-compiler 1.3.0`, plus `play-services-base 18.1.0` (`GoogleApiAvailability`, the
version firebase-messaging already pulls in) and `room-runtime` in `:app` (the notifier reads the DB). Tools: gitleaks
v8.24.0 (`go install`; the binary prints "version is set by build process"), git-filter-repo 2.47.0 (scratch venv,
`pip --user` is blocked by PEP 668).

Publish safety (Task 1):
- gitleaks found only the cross-language test vectors (server `testdata/vectors/v1.json`; android
  `core/{crypto,network,signal}/src/test/resources/vectors/v1.json`) → allowlisted by path. `.dev-mesh/`, `.vm/`,
  `dist/`, `local.properties` were never committed; no VPS or LAN address in the history.
- Owner's decision (2026-11-12): «Переписать историю на анонимный адрес». git-filter-repo with a mailmap to
  `al <al@users.noreply.invalid>` and replace-text `~/` → `~/` (an old line in android `gradle.properties`).
  Every hash changed; content otherwise unchanged. New `main` heads: server `24c3713`, android `ae3049f`. Old → new
  hashes: `.git/filter-repo/commit-map` in each repo. Repo-local `user.name=al`, `user.email=al@users.noreply.invalid`.
- **The pre-rewrite bundle backups were NOT created** (wrong bundle path; the loop did not stop on the error). The
  commit maps are the only link to the old hashes.

Deviations / findings:
- Server: `nodecheck.Run` split into `checkTLS`/`checkPush` (same "ok …" output); `service.Capable(m, id)` exported
  (nil-safe) for the start-up warning "manifest says push_capable but no FCM key is installed"; `maybePush` uses the
  already decoded envelope; `Pusher.Wake` copies the user id (the send runs after the caller returns).
- D58: the origin node is approximated by the **sending peer** (`ApplyReplicated(from)`); locally imported records
  count as local.
- `push-key.sh LABEL KEY` takes the SSH target from the hosts registry, streams the key over ssh stdin with
  `umask 077` (no scp temp file), adds `[push]` to an old `node.toml`, runs `otter-node check`, restarts and looks for
  `"push on"` only in the log lines after the restart. `status.sh` PUSH = the last `push on`/`push off` line of the
  current boot (`off` when there is none), `-` if unreachable. **Neither has run against a real server yet.**
- `/usr/bin/gofmt` is older than the Go toolchain: not used for reformatting.
- App: `PushToken` proto first added by hand; `sync-proto.sh` from server `0a8bcbe` later gave no diff. The head-start
  test clock starts at 1000 (`lastSuccessMs = 0` means never). New test `FakeNodeTransport` serves `FakeNode` over the
  real frame protocol (`TestGraph` uses it); `BackgroundSyncTest` uses a real-time ticker for the `TestClock`;
  `ForegroundSync`'s internal constructor parameter order changed; `PushRegistrar` skips an empty token.
- `MailboxReceiver` raises the alert after the transaction commits. Background processes (push, workers, notification
  actions) call `accounts.load()` first; `OtterApp` applies the FAST/SAVER mode only once an account exists.
- `ic_stat_otter`: icon bounds are parsed per SVG path command (the plan's even/odd number split broke on arcs).
  `onRead` matches `notification.group`. Robolectric app tests use `application = Application` (`OtterApp` opens
  SQLCipher). WorkManager names: unique `wake` (one-time, expedited, KEEP) and `saver` (periodic 15 min, CONNECTED, KEEP).
- `WakeFlowTest` needs `core:data`'s `FakeNode`/`TestGraph`: `:app` unit tests get `core:data`'s compiled unit-test
  classes as a per-variant jar (internal names are mangled per variant: debug ↔ debug, release/staging ↔ release).
- Firebase-on build checked in a scratch worktree with a dummy `google-services.json`: `FIREBASE = true`, the
  google-services values are generated, the file is ignored by `.gitignore`; the worktree was removed.
- **Bug found on the emulator and fixed (`bbcdcc4`):** Android 15 blocks the network of a cached app process
  (`dumpsys netpolicy`: `blocked=APP_BACKGROUND`). WorkManager 2.10.1's in-process `GreedyScheduler` ran `SaverWorker`
  in such a process; the drain could not connect, timed out after 60 s and posted nothing. WorkManager ≥ 2.11.1 treats
  a blocked network as an unmet constraint («Constraints not met»), so the run happens as a JobScheduler job, which may
  use the network. Push and notification actions use the expedited `wake` job, which gets network anyway.
- Known limit: with no push-capable node in the network a Firebase build stays in FAST until 3 missed wake-ups within
  24 h are seen, and returns to FAST when they age out.

Emulator run (2026-11-12, `Medium_Phone_API_35`, Android 15, debug build **without** Firebase → SAVER, Russian via
`adb shell cmd locale set-app-locales app.ottermsg --locales ru-RU`), against the 3-node dev mesh restarted on
`dev-0a8bcbe` (data kept) with a scripted JVM contact «Бот M5»: rows 1–9 and 11 of `m5-manual-test.md` pass, row 10
(photo) only by unit test.
- Battery saver, send → notification **11 min 47 s** (the job started 3.4 s before the notification). The periodic
  job cannot be forced: `adb shell cmd jobscheduler run -f -n androidx.work.systemjobscheduler app.ottermsg <id>`
  (id from `adb shell dumpsys jobscheduler | grep 'JobStatus{.*app.ottermsg'`) is refused by WorkManager («executed
  before schedule») and re-queued, so the real period was waited out (`TIME=+…` in the dumpsys line is the time left).
- «Ответить» and «Прочитано» from the notification: the contact saw the reply / ✓✓ read after ~1 s.
- Notifications read with `adb shell dumpsys notification --noredact`. The owner tapped the emulator once during
  run 3 (launcher start + «Прочитано»).
- APKs: debug 79.40 MB (M6: 70.69), release 51.42 MB (48.49) — Firebase, Play services base and WorkManager.

Flaky tests seen once, both pre-existing, not reproduced: server
`internal/replication TestRetryLaterDoesNotLoseRecords` (data race in `Replicator.dialMissing`, `replicator.go:143`;
0 of 8 re-runs); android `ProfileTest.offlineEditIsPublishedWhenOnlineAndOthersSeeIt` (`ProfileRepository` writes
`profilePending` before it updates the pending flow).

Extra dev-mesh accounts created by the tests: three `m5bot_*` («Бот M5», the scripted contacts) and the emulator
account `m5emu2549`.

Open issues:
- Owner rows 12–17 of `m5-manual-test.md` (Task 14 of the plan): Firebase project and `google-services.json`, the
  key on `eeee` via `push-key.sh` + `node set-push` + manifest sign/publish, PUSH = on in `status.sh`, «Быстрые
  уведомления» on phone A, the < 5 s measurement (screen off and Doze), phone B, TalkBack. The acceptance
  "< 5 s on FCM" is **not** proven yet; the dev mesh has no FCM key and never pushes.
- Two-phone rows of M3/M4/M6 and the M1.5 VPS rows (phones join `eeee`, upgrade/rollback test) remain open.
- `eeee` runs 0.3.0 (M6): upgrade it to a release with M5 (`deploy/upgrade-all.sh`) **before** `deploy/push-key.sh`.
  A pre-M5 `otter-node` refuses unknown config keys; `push-key.sh` runs `otter-node check` on a copy of `node.toml`
  with `[push]` added and only then replaces the live file, so on an old binary it stops with `node.toml` unchanged
  (the key file is installed but ignored).
- Next: M7 (DPI transports).
