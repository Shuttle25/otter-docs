# M14 photo editor and alignment pass — design

Approved by the owner 2026-11-30 (brainstorm; mocks https://claude.ai/artifact/X7der39qRMQJPAgHSH5BPJ). App-only change:
**app 0.17.0 (versionCode 21)** — 0.16.0 (20) is the DSK1 engine split. Server unchanged (0.13.0), no protocol change.
New decisions **D159** (photo editor) and **D160** (alignment rules). Branch `m14-edit` (android + docs).

Follow-ups agreed in the same brainstorm, each its own milestone/spec later: **M15 pinned messages** (anyone can pin;
several pins; «только у меня» or «у обоих/у всех»; unpin the same way), **M16 avatars** (photo avatars, contacts only,
sent end-to-end encrypted; nodes never see them; reuses the M14 crop editor with a round 1:1 frame).

## Owner decisions

1. Photo editing before send: **crop + rotate + flip** (no drawing, no text).
2. Fix every alignment problem the audit found (25 items, below) — "check it everywhere".
3. Small releases first: M14 = editor + alignment, then M15, then M16.
4. Judgment calls taken by Claude, not objected to: the undecryptable message becomes a centred grey chip; the Welcome
   title and text are centred under the picture; «Создаём аккаунт…» / restore progress sit in the middle of the screen.

## Part A — photo editor (D159)

### What people get

- In the photo preview before sending (gallery pick and camera shot), a pill button **«Изменить»** (crop icon) in the
  top-right corner of the photo. Content description «Изменить фото».
- It opens a full-screen black **editor**:
  - top row: «Отмена» (left), «Сбросить» (middle, disabled while nothing changed), «Готово» (right, filled teal);
  - the photo, fit in the free space, with a **crop frame**: white 2 dp border, four L-shaped corner handles and four
    edge handles (touch targets 48 dp), outside of the frame dimmed 55 % black; rule-of-thirds lines appear only while
    a finger is down;
  - dragging inside the frame moves the frame; a corner or edge handle resizes it; it never leaves the photo;
  - two-finger pinch zooms the view 1×…4× (and pans while zoomed) to make fine crops; the zoom is only a view;
  - a row of ratio chips (single choice, horizontally scrollable): **Свободно · Исходный · 1:1 · 4:3 · 3:4 · 16:9**;
    default Свободно, frame = whole photo;
  - bottom: **«Повернуть»** (rotate 90° counter-clockwise; the frame turns with the photo; 4:3 ↔ 3:4 swap, 1:1 and
    Исходный stay, 16:9 becomes Свободно (the turned frame is kept)) and **«Отразить»** (mirror left↔right).
- «Готово» returns to the preview, which shows the edited photo and a small line «Изменено» at the bottom-left of the
  photo. «Изменить» again reopens the editor on the same settings (not on a re-encoded copy, so nothing degrades).
- «Отмена» or system Back leaves the editor without changes. Leaving the preview drops the edit.
- TalkBack: handles are not separate focus stops; instead the editor has actions on the photo: «Повернуть»,
  «Отразить», ratio chips as radio buttons, «Сбросить». Crop by touch only (as in Telegram/WhatsApp).
- Rotation of the phone keeps the edit (state in the view model / `rememberSaveable`).

### How it works

- `PhotoEdit` (pure Kotlin, `core/data/media`): `rotation` (0/90/180/270, counter-clockwise steps), `flipH`, and
  `crop` as a rectangle in **normalized coordinates of the oriented photo** (after EXIF orientation, rotation and flip;
  0…1, min side 0.05 and ≥ 64 source pixels). `isIdentity` when nothing changed. Parcelable/saveable.
- `CropGeometry` (pure, unit-tested): clamps the frame to the photo, enforces a ratio when resizing from a handle or
  edge, keeps the photo covering the frame under zoom/pan, maps the rectangle through rotation/flip.
- Editor UI `PhotoEditorScreen` (`feature/conversation`): works on the ≤ 2048 px preview bitmap already decoded by
  `PhotoPreview`; draws with Compose `Canvas` + `pointerInput` (`detectTransformGestures` for zoom/pan, drag detectors
  for handles). No new library.
- Sending: `PhotoPrep.prepare(source, maxEdge, edit: PhotoEdit?, quality)` (a default body keeps the desktop's `DesktopPhotoPrep` compiling) applies the edit to the **full-resolution** source:
  map the crop back to source pixels (undo flip/rotation/EXIF), decode only that region with `BitmapRegionDecoder`
  (with `inSampleSize` so the decoded region's long edge stays ≥ target), then rotate/flip with a `Matrix`, scale to
  `maxEdge` (2560 px as today, `PhotoPrep.MAX_EDGE`), encode JPEG. Peak memory stays near one target-size
  bitmap.
- **«Без сжатия» + edit**: the edited photo is rendered as **JPEG quality 95, long edge ≤ 4096 px** (memory stays
  bounded on 50 MP cameras) into a temp file and sent as an original photo (M13 FILE path) with `asIs = true` — it is
  already re-encoded without metadata, so the «Сжать / Отправить как есть» dialog (M13 `StripChoiceDialog`) is not
  shown; the temp file is deleted after sealing. An unedited original photo behaves exactly as in M13.
- Re-encoding means no EXIF at all in an edited photo (no location, no camera details) — same guarantee as today.
- Errors: a source that can't be decoded region-wise (e.g. some HEIF) falls back to a full decode with `inSampleSize`;
  if that fails, a snackbar «Не удалось изменить фото» and the editor stays open.

### Tests

- `CropGeometryTest`: ratio enforcement from every handle, clamping, rotate swaps ratio, flip mirrors crop, coverage
  under zoom, minimum size.
- `PhotoPrepEditTest` (Robolectric, real bitmaps with coloured quadrants): crop + rotate + flip produce the right
  quadrant in the right corner; EXIF-rotated sources; output has no EXIF; «Без сжатия» size equals the crop size.
- Roborazzi: editor default, 1:1 selected, rotated; preview with «Изменено».
- VM test: «Готово» stores the edit; send passes it to `PhotoPrep`; original+edit skips the strip dialog.

## Part B — alignment pass (D160)

The audit (Robolectric captures, light/dark, 411 and 360 dp, font scale 1.0 and 1.3) found the basics correct (icons
and text in rows, avatar initials, unread badges, ticks + time, top bars — all within 1 dp; nothing dark-only) and 25
real problems. All are fixed in M14:

| # | Screen | Fix |
|---|---|---|
| 1 | Composer | One axis: field `heightIn(min = 48.dp)`; 📎, camera, Send are 48 dp siblings in the bottom-aligned row |
| 2 | Composer, long draft | Camera moves out of `trailingIcon` into the row, so it stays at the bottom with 📎 and Send |
| 3 | Notice instead of composer | `textAlign = Center` |
| 4 | File bubble | One 48 dp leading slot for both the round action button and the type tile |
| 5 | File bubble, failed | Tile aligned to the top of the name; «Повторить» stays below |
| 6 | Undecryptable message | Centred grey chip like the system chips |
| 7 | Message info | State text `weight(1f, fill = false)`, name `maxLines = 2` + ellipsis |
| 8 | Group info header | Name centred alone; pencil placed to the right of it without shifting it |
| 9 | Group info rows | Action icons in a 40 dp slot + 12 dp gap, text starts where member names start (68 dp) |
| 10 | Call screen | Both button rows on one 3-column grid; a hidden button leaves its cell empty |
| 11 | Avatar initials | Font size from dp, not sp (does not grow with the font setting) |
| 12 | Chat list status icons | Bell/tick/clock size follows the text size (16 sp → dp) |
| 13 | New chat actions | «Новая группа», «Пригласить в семью» get a 48 dp tinted circle + 12 dp gap, like contacts |
| 14 | New chat, empty | Centred empty state (`OtterEmptyState`) |
| 15 | New chat search | Label `maxLines = 1` + ellipsis |
| 16 | Settings profile row | 12 dp gap after the 48 dp avatar |
| 17 | Settings trailing column | Chevron and switch end on the same 16 dp gutter (fixed end slot) |
| 18 | Notifications | Icons for «Показывать уведомления» / «Пробуждение через Google» (same `SwitchRow(icon=…)`) |
| 19 | Photo storage | One text indent for radio rows and the other rows |
| 20 | Network status | Node cards indented to the icon-row text column (leading icon) |
| 21 | Recovery phrase (settings) | Number column 28 dp, right-aligned, tabular digits |
| 22 | Phrase (onboarding) | Same number column; same column order everywhere (1–12 left, 13–24 right) |
| 23 | Full-width buttons (onboarding, location picker, person card, backup, phrase) | Label `textAlign = Center` |
| 24 | Welcome / Registering / Restoring | Welcome title + text centred; progress blocks centred in the screen |
| 25 | Restore words, live map | Word number as a `prefix` (always inside the field); «Открыть в картах» without inner start padding |

### Rules (D160, added to `10-otter-design-guidelines.md`)

1. A list screen has **one text start line**: icons sit in a slot as wide as the screen's avatars (40 or 48 dp) with a
   12 dp gap; rows without an icon get an empty slot.
2. Trailing controls (chevron, switch, badge) end on the 16 dp gutter.
3. Text that can wrap inside a centred container is `TextAlign.Center`.
4. Centre a thing alone; an attached action (edit pencil) is placed beside it, not centred with it.
5. Rows of round buttons that stack (call screen) share one grid.
6. Text drawn inside a fixed-size shape (initials) is sized in dp; icons next to text follow the text size.
7. Number columns: fixed width, right-aligned, tabular digits.

### Tests

- Every fixed screen gets a Roborazzi screenshot test at 411 dp and 360 dp + font scale 1.3 (light; dark where colours
  matter), recorded once after the fix and verified in CI-style `verifyRoborazzi` runs afterwards.
- Composable geometry tests (`onNodeWithTag(...).getBoundsInRoot()`) assert the key numbers so the problems can't come
  back unnoticed: composer button centres = field centre ± 1 dp (one line); group name centre = avatar centre ± 1 dp;
  call grid columns equal for both rows; text start lines equal within a screen (group info, new chat, notifications);
  initials size equal at font 1.0 and 1.3.
- The throwaway audit worktree `otter-android-audit` is not merged; the useful harness pieces (data-only screen
  versions) are rewritten inside the M14 tests.

## Not in M14

- Drawing, text, stickers, filters; editing video; editing already sent photos.
- Editing photos sent as files (M13 «Файл») — they go as-is.
- Pins (M15), avatars (M16).

## Rollout

App 0.17.0 (21) only: `deploy/release-apk.sh 0.17.0 dist/otter-app_0.17.0.apk` with news `dist/news/0.17.0.md`
(«Фото можно обрезать, повернуть и отразить перед отправкой»; «Выровняли кнопки и тексты на многих экранах»). Claude
builds the signed APK and news without stopping and hands over paths, sha256 and the command; merge after the owner
says "merge".
