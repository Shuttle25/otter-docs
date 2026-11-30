# M16 profile photos (avatars) — design

Approved by the owner 2026-11-30 (brainstorm). App change **app 0.19.0 (versionCode 23)**, after M15 (0.18.0) and
using the M14 photo editor. Server stays 0.13.0 — only its copies of `content.proto` and `backup.proto` change. New
decision **D162**. Room v15. Branch `m16-avatars` (server, android, docs).

## Owner decisions

1. Photo avatars for **people only** (groups keep initials / the family otter picture).
2. **Everyone I chat with** gets my photo: 1:1 contacts and members of my groups. People who only find me in search
   (directory, «Новая переписка» catalog) still see initials.
3. Sent **end-to-end encrypted** inside messages; nodes never see the picture.
4. **Tap to enlarge**: the photo is 640 × 640 so the full-screen view looks sharp.

## What people get

- **Settings → Профиль**: the big avatar at the top gets a camera badge. Tap → sheet «Выбрать фото» / «Сделать фото» /
  «Удалить фото» (the last only when a photo is set). After picking, the **M14 editor** opens with the frame locked to
  1:1 and a round mask (no ratio chips; «Повернуть», «Отразить», «Сбросить» stay). «Готово» → saved and sent.
- My photo appears instead of initials everywhere `OtterAvatar` is drawn for a person: chat list, chat header, group
  members, message info, contact profile (M13), call screen, new-chat list (only for people whose photo I have),
  incoming-call notification large icon.
- **Tap a person's avatar** in the contact profile (M13) or my own in Settings → full-screen viewer (black, pinch to
  zoom, Back closes). No save/share button (it is someone's face; screenshots remain possible, as everywhere).
- Changing the photo shows a snackbar «Фото обновлено». Removing it → initials for everyone after delivery.

## Protocol (D162)

```proto
// content.proto, Content.body
ProfileUpdate profile = 9;   // M16 (D162)

// M16 (D162): the sender's profile photo. Not urgent, no receipts, never shown as a message, never creates a chat.
message ProfileUpdate {
  uint64 version = 1;       // sender's change time in ms; receivers keep only a larger version
  bytes avatar_jpeg = 2;    // JPEG, 64..640 px each side, <= 96 KiB; empty with removed = true
  bool removed = 3;         // photo deleted
  GroupContext group = 4;   // set when sent to a group (SENDER_KEY envelope)
}
```

- **Making the photo**: M14 `PhotoPrep.prepare(source, 640, edit(1:1 crop), 85)`; if > 96 KiB, quality 75, then 65;
  still too big → «Не удалось сохранить фото». No metadata (re-encoded). Stored locally as my row in `avatars`.
- **Eager send on change**: one `ProfileUpdate` to each 1:1 conversation peer (not revoked) and one per group I'm a
  member of (group outbox). `urgent = false`, record expiry 30 days (`expiresMs = now + 30 d`).
- **Lazy catch-up**: before any `DataMessage` is queued to a 1:1 peer or a group, if my avatar version is newer than
  what that target was last sent (`avatar_sent` table), a `ProfileUpdate` is queued first. A group's row is reset
  when its membership grows (new members get it with my next group message).
- **Receiving** (1:1 in `MailboxReceiver`, group in `GroupReceiver.place`, outside the message transaction like
  location updates):
  - sender is a verified, non-revoked contact; 1:1: I have a conversation with them **or** we share a group where both
    are members; group: I'm a member and the sender is a current member (never parked);
  - `version` > stored version for that user (replays and rollbacks ignored); `version` ≤ now + 1 day;
  - `removed` → store a tombstone (version, no picture);
  - else `avatar_jpeg` ≤ 96 KiB, starts with a JPEG SOI, the frame header (SOF0/1/2) says 64..640 × 64..640 —
    parsed by a small pure `JpegHeader` reader (shared engine, no Android); then decoded once on Android
    (`BitmapFactory`, `inSampleSize` to 256 px for lists); a decode failure drops it.
- A revoked contact's avatar row is deleted (D104 revocation path).
- **Backup**: `BackupSnapshot.avatars = 16` (`repeated BackupAvatar { bytes user_id = 1; uint64 version = 2;
  bytes jpeg = 3; }`) — my own and contacts' photos (≤ 96 KiB each; a family network stays a few MB). After a restore
  nothing is re-sent; `avatar_sent` is not backed up, so my next message to each target re-sends my photo once.

## Storage (Room v15)

- `avatars(user_id BLOB PK, version INT, jpeg BLOB NULL, updated_ms INT)` — includes my own row.
- `avatar_sent(target BLOB, is_group INT, version INT, PK(target, is_group))`.

## Display

- `OtterAvatar` gains photo support without touching its ~15 call sites: a `LocalAvatarPhotos` CompositionLocal
  (interface `AvatarPhotos { fun small(userId: ByteArray): ImageBitmap? }`) provided at the app root from an in-memory
  cache fed by `AvatarDao.observeAll()` (decoded at ≤ 256 px). When the seed is a person with a photo, the photo is
  drawn `ContentScale.Crop` in the circle; otherwise initials as today. Groups/news/family unchanged.
- Full-screen viewer loads the 640 px JPEG on demand.

## Not in M16

Group photos; avatars in the desktop UI (engine stores them); avatar for the «Новости Выдры» chat; showing photos to
search results.

## Tests

- `JpegHeaderTest` (pure): real JPEG dims, progressive JPEG, PNG/garbage rejected, truncated header, 4000 px rejected.
- `AvatarReceiverTest` (Robolectric DB), hostile: older version replay, 200 KiB / 5 MB payload, non-JPEG, 4000 px JPEG,
  stranger (contact without chat or shared group), group update from a non-member, revoked sender — all ignored;
  valid update stored; `removed` tombstone; version far in the future rejected.
- `AvatarSenderTest`: eager fan-out targets (peers + groups, not revoked, not news); lazy catch-up before a
  `DataMessage`; group reset on membership growth; no re-send when versions match.
- UI: profile sheet, editor in round 1:1 mode (M14 editor `fixedRatio = 1f, round = true`), avatar drawn from the
  CompositionLocal, viewer; Roborazzi `m16_profile_photo`, `m16_editor_round`, `m16_chatlist_photos`,
  `m16_group_members`, `m16_viewer`.
- Backup round-trip; migration 14 → 15.

## Rollout

`deploy/release-apk.sh 0.19.0 dist/otter-app_0.19.0.apk`; news «Можно поставить фото профиля: Настройки → Профиль.
Фото видят только те, с кем вы переписываетесь, — сервер его не видит.» Claude builds the APK and news without
stopping; merge after the owner says "merge".
