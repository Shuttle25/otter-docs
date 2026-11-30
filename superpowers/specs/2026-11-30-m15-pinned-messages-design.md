# M15 pinned messages — design

Approved by the owner 2026-11-30 (brainstorm). App change **app 0.18.0 (versionCode 22)**, after M14 (0.17.0). Server
stays 0.13.0 — only its copies of `content.proto` and `backup.proto` change (generated code; the node binary is not
rebuilt or redeployed). New decision **D161**. Room v14. Branch `m15-pins` (server, android, docs).

## Owner decisions

1. **Anyone can pin** (no admin restriction in groups).
2. **Pin only for me, or for everyone** in the chat (1:1: «у меня и у <имя>»; group: «у всех»). **Unpin the same way**.
3. **Up to 10 pins per chat**; pinning an 11th removes the oldest.
4. A pin for everyone shows a **silent grey line** «Анна закрепила «…»» in the chat — no notification, no unread.

## What people get

- **Long-press a message** → menu item **«Закрепить»** (pinned message: **«Открепить»**). Works for text, photo, file,
  location; not for system lines, call lines or undecryptable messages.
  - 1:1 chat: dialog «Закрепить сообщение?» with «У меня и у Анны» / «Только у меня» / «Отмена».
  - Group: «У всех» / «Только у меня» / «Отмена».
  - «Новости Выдры»: no dialog, the pin is always local.
  - «Открепить» on a pin only I made → unpinned at once. On a shared pin → «Открепить у всех» / «Только у меня» / «Отмена»;
    «Только у меня» hides it on this phone (others keep it).
- **Pin strip** under the chat's top bar when the chat has visible pins: a 3 dp teal bar on the left (segmented when
  several), «Закреплённое сообщение» (or «Закреплено · 2 из 3»), one line of the message (photo: «📷 Фото» + caption,
  file: «📎 name», location: «📍 Местоположение»), and a list icon on the right.
  - Tap the strip → the chat scrolls to that message (M13 focus) and highlights it; the strip then shows the next older
    pin (cycles back to the newest after the oldest).
  - List icon → **«Закреплённые сообщения»** screen: newest first, each row with sender, date, snippet and an
    «Открепить» icon (same dialog rules); tap a row → back to the chat at that message. Empty → «Нет закреплённых
    сообщений».
- A shared pin/unpin by someone else adds a system line in the chat: «Анна закрепила «Купить хлеб…»» / «Анна открепила
  «…»» (my own: «Вы закрепили…»). Local pins add no line. Lines are silent: no notification, no unread count, no chat-list
  preview change.
- TalkBack: the strip reads «Закреплённое сообщение 2 из 3: <snippet>. Нажмите, чтобы перейти»; custom action «Все
  закреплённые».

## Protocol (D161)

```proto
// content.proto, Content.body
PinMessage pin = 8;          // M15 (D161)

// M15 (D161): pin or unpin a message for everyone in the chat. Not urgent, no receipts, no fallback text
// (apps before 0.18.0 ignore it). Old/new conflicts: the larger Content.sent_ms wins per message.
message PinMessage {
  bytes message_id = 1;      // the pinned message's DataMessage.message_id
  bytes author = 2;          // that message's sender user id (message ids are chosen by senders)
  bool pinned = 3;           // true = pin, false = unpin
  GroupContext group = 4;    // set in groups (SENDER_KEY envelope)
}
```

- Sent like M11 live-location updates: 1:1 as a Signal envelope to the peer, in a group through the group outbox
  (sender key). `urgent = false`, normal record expiry. Never creates a chat (an unknown 1:1 conversation → dropped).
- Receiver checks (every check has a hostile-node test):
  - 1:1: the conversation with the sender exists; the target message is in **that** conversation (by `message_id`
    + `author`, where `author` must be me or the sender).
  - Group: I am a member and the sender is a current member (else dropped, never parked); the target is a stored
    message of that group's conversation (by `message_id` + `author`).
  - Target not yet received → kept as a **pending pin** (max 50 per chat, 7 days) and applied when the message arrives.
  - `sent_ms` is clamped to `now + 5 min`; an event older than or equal to the stored `updated_ms` for that message is
    ignored (replay of an old pin can't undo a newer unpin).
- Backup: `BackupSnapshot.pins = 15` (`repeated BackupPin`); `BackupPin { int64 conversation_id = 1; bytes message_id = 2;
  bytes author = 3; bool shared = 4; bool hidden = 5; bytes pinned_by = 6; int64 pinned_ms = 7; int64 updated_ms = 8;
  bool active = 9; }`. Pending pins are not backed up.

## Storage (Room v14)

Table `pins` (AutoMigration 13 → 14):

| column | meaning |
|---|---|
| `conversation_id` (PK part, FK → conversations, cascade) | chat |
| `message_id` BLOB (PK part) | target `DataMessage.message_id` |
| `author` BLOB | target sender |
| `shared` INT | 1 = pinned for everyone, 0 = only on this phone |
| `hidden` INT | 1 = a shared pin I hid with «Только у меня» |
| `active` INT | 1 = pinned, 0 = unpinned (row kept for `updated_ms` ordering) |
| `pinned_by` BLOB | who pinned (me for local) |
| `pinned_ms` INT | when it was pinned (orders the strip and the 10-cap) |
| `updated_ms` INT | last applied event time (conflict rule) |
| `pending` INT | 1 = target message not received yet |

Visible pins = `active AND NOT hidden AND NOT pending`, ordered by `pinned_ms DESC, message_id`. The cap: after any
change, visible pins beyond 10 (oldest by that order) get `active = 0` locally (every phone computes the same order, so
shared pins converge without extra messages). A new shared pin by someone clears my `hidden` for that message.
System lines: `MessageKind.SYSTEM_PIN = 11`, `sender_id` = actor, `system_data` = the `PinMessage` bytes; the text is
built at display time from the stored target («…» = first 40 chars).

## Not in M15

Pin notifications, pin limits per role, pinning in the chat list (pinning whole chats), pins on the desktop UI (the
engine stores them; display later).

## Tests

- `PinRulesTest` (pure): conflict by `sent_ms`, clamp, the 10-cap order, hidden reset by a new shared pin, pending
  apply.
- `PinReceiverTest` (Robolectric DB): hostile cases — non-member group pin, target from another conversation, author
  not me/sender in 1:1, replayed older pin after an unpin, 1:1 pin from someone without a chat — all ignored; valid
  pins create the silent line (no `incrementUnread`, no alert).
- VM/UI: menu items per message kind; dialogs per chat type; strip cycling; list screen; Roborazzi
  (`m15_strip_1`, `m15_strip_3`, `m15_dialog_1to1`, `m15_dialog_group`, `m15_list`, `m15_system_line`).
- Backup round-trip of pins; migration 13 → 14 test.

## Rollout

`deploy/release-apk.sh 0.18.0 dist/otter-app_0.18.0.apk`; news «Сообщения можно закреплять — у себя или у всех в чате:
долгое нажатие → «Закрепить».» Claude builds the APK and news without stopping; merge after the owner says "merge".
