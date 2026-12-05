# M18 Design polish — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers-extended-cc:subagent-driven-development (recommended) or superpowers-extended-cc:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the visual and consistency problems found in the 2026-12-01 screen tour of app 0.19.0/0.20.0, so every
screen uses Otter's own palette and the same few patterns.

**Architecture:** App-only release 0.21.0 (25), no server and no protocol change. The theme fix goes in `core/ui`;
screen fixes go in the feature modules. Two new shared components in `core/ui`: an intro layout and a search field.
Every changed screen gets Roborazzi captures at 360 and 411 dp, font 1.0 and 1.3, light and dark. Each task records
before/after captures; a "before" capture is taken first on the unchanged code.

**Tech Stack:** Kotlin, Jetpack Compose Material 3, Hilt, Robolectric + Roborazzi (approved 2026-11-26).

**Spec:** this plan's "Findings" section, taken from the 2026-12-01 screen tour (contact sheets of 26 screens). The
owner asked to plan M18 from it on 2026-12-01. There is no separate design doc: each finding below is the requirement.
The design rules live in `10-otter-design-guidelines.md` and D160 (alignment); new rules become D170.

**Versions:** app **0.21.0** (versionCode **25**). **Decision:** D170 (next free after M17's D163–D169). Room
unchanged. **Starts from `main` after the M17 merge** (M17 adds the outdated banner and the reprotect dialog, which
Task 1 recolours).

## Findings (the spec)

| # | Screen | Problem | Required result |
|---|---|---|---|
| F1 | Theme | `Theme.kt` `scheme()` copies only some colour roles. Every role it leaves out keeps Material's baseline purple, including the ones menus, dialogs, bottom sheets, switch tracks, the pin strip and the outdated banner use | Every `ColorScheme` role comes from `OtterPalette`, in light and dark; no baseline purple left anywhere |
| F2 | Settings | 13 rows in one flat list; switches and links mixed | Section headers: «Общие», «Приватность», «Данные», «Звонки», «Сеть» |
| F3 | Settings | The network row's title is the status («Нет подключения») | Title «Сеть», status as subtitle |
| F4 | Network status | Raw English `unreachable` etc. under the status; «Не ограничивать Otter» is a teal TextButton that looks like a section header | Reasons translated; the battery action is a normal settings row with a chevron |
| F5 | Conversation | The long-press menu opens top-right over the header; the pressed bubble isn't marked; the items have no icons, unlike the attach menu | Pressed bubble highlighted while the menu is open; menu anchored at the bubble; every item has an icon |
| F6 | Notifications | «Быстрые уведомления» has neither a switch nor a chevron, so its role is unclear | Shown as a status row: no ripple, a state subtitle, no chevron |
| F7 | Photos and storage | «Сохранять в галерею» is indented like a radio option; sizes («0 Б») are bold titles | The switch uses `SwitchRow`, on the gutter; storage rows have a title and the size as subtitle |
| F8 | Lock, Backup, Phrase | Bare text plus a full-width button; the phrase screen is a dead end ("turn on screen lock first", with no action) | One shared intro layout (icon, text, primary button); the phrase screen gets «Включить блокировку Otter» (opens Lock) |
| F9 | Buttons | Primary actions are full width on Lock and Backup but compact on Invite («Повторить») | Primary actions on intro/error screens all use the same full-width button |
| F10 | Naming | «Пригласить в семью» opens «Приглашение»; «Медиа, файлы и ссылки» opens «Вложения» | Each screen title equals the row or entry that opens it |
| F11 | Contact profile | The media row has its count inline («· 7»); «Места» has a trailing «7» | Both counts trailing, same style |
| F12 | New group | The member search field has no magnifier, unlike New chat's | One shared search field in both |
| F13 | Call screen | Buttons are icons only; the «Экономить трафик» icon is a plain circle | Short captions under each button; a data-saver icon |
| F14 | Empty states | Grey text only («Фото пока нет», empty pinned list, empty media tabs) | Small icon above the text, through `OtterEmptyState` |

## Global Constraints

- **F1 palette:** use no new hues. Every new role is derived from the existing `OtterPalette` values:
  - surface containers step between `surface` and `surfaceVariant`;
  - `secondary`/`tertiary` reuse `primary` and the outgoing-bubble pair;
  - `inverse*` swap light and dark;
  - `scrim` is black.
  - The exact mapping table is in Task 1 and is binding.
- **D160 alignment stays:**
  - text on the 16 dp gutter (`Dimens.screenGutter`);
  - trailing controls on the trailing 16 dp edge;
  - icons in `LeadingSlot`;
  - touch targets ≥ 48 dp.
- **Strings:** Russian is the default (`values/`), English is in `values-en/`. Every new string needs both. Change no existing string unless the finding names it.
- **Screenshots:** for every changed screen, Roborazzi at 360 dp and 411 dp, font 1.0 and 1.3, light and dark.
  - Use the existing setup in `feature/settings/src/test/.../CallSettingsScreenshotTest.kt`.
  - Name files `<screen>_<width>_<font>_<theme>.png`.
  - Baselines are committed only where the module already records baselines; otherwise the PNGs are build outputs and the report lists their paths.
- Behaviour changes only where a finding says so. No navigation changes except F8 (phrase → lock) and F10 (titles).
- Shared engine code (`core/data/src/main`, `core/network`, `core/signal`, `core/crypto`) is untouched.
- **Project rules:**
  - work only in the `-m18` worktrees;
  - commit with `oc` (UTC 12:00:SS), ending with `-m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`, with no `Claude-Session:` line and no git hooks;
  - Gradle with 4 workers under nice, one heavy job at a time, never Gradle and an emulator together;
  - `JAVA_HOME` = JDK 21 (via `oc.sh`; the system JDK 25.0.5.1 breaks Kotlin);
  - run `scripts/secrets-check.sh` before any push;
  - merge `--no-ff` only after the owner says "merge";
  - after the docs merge, run `scripts/overview-stats.py`.

**User decisions (already made):**
- "check all the screens if design could be improved" → the tour's findings F1–F14 (2026-12-01).
- "plan it as M18 after implementing M17" → M18 starts after M17 is merged.
- Robolectric/Roborazzi screenshots for UI checks, approved 2026-11-18 and 2026-11-26.

## Review Focus

1. **Dark theme contrast after F1:** the new container colours must keep text ≥ 4.5 : 1 on menus, dialogs, sheets and the outdated banner in dark mode. Task 1 has a contrast test over every on/container pair.
2. **Font 1.3 + Russian in the new settings section headers and call-button captions:** no clipping and no overlap; Tasks 2 and 9 capture at 360 dp and font 1.3.
3. **The highlighted bubble when the menu closes by back, by outside tap, or after an action:** the highlight must always clear. Task 4 tests all three.
4. **F8 phrase → lock round trip:** after turning the lock on and pressing back, the phrase screen must show the phrase, not the old "turn on lock" text. Task 5 tests that the screen re-reads the state on resume.
5. **TalkBack:**
   - a status row (F6) must not announce "button";
   - call captions (F13) must not double-announce, so caption plus contentDescription is read once;
   - Tasks 6 and 9 assert the semantics.

---

## Branches, worktrees, commits

```bash
cd ~/Documents/Projects/OttterMSG
for r in otter-android docs; do
  git -C $r fetch origin && git -C $r worktree add ../$r-m18 -b m18-design origin/main
done
cp otter-android/local.properties otter-android-m18/local.properties
source ~/Documents/otter-private/tools/oc.sh     # Go/JDK 21 PATH, oc, $G
```

## File map

| File | Responsibility |
|---|---|
| `core/ui/.../theme/Color.kt`, `Theme.kt` | full colour scheme (F1) |
| `core/ui/.../components/OtterSectionHeader.kt` (new) | settings section header (F2) |
| `core/ui/.../components/OtterIntro.kt` (new) | intro layout: icon, text, primary button (F8, F9) |
| `core/ui/.../components/OtterSearchField.kt` (new) | shared search field (F12) |
| `core/ui/.../components/OtterSettingsRow.kt` | `trailing` count text and a non-clickable status variant (F6, F11) |
| `core/ui/.../components/AnchoredMenu.kt` | menu items with icons (F5) |
| `feature/settings/...` | SettingsScreen, NetworkStatusScreen, NotificationsScreen, PhotoStorageScreen, AppLockScreen, BackupScreen, RecoveryPhraseScreen |
| `feature/conversation/...` | ConversationScreen and MessageBubble (F5), PinnedListScreen empty state (F14) |
| `feature/chats/.../InviteScreen.kt`, `NewChatScreen.kt` | F9, F10, F12 |
| `feature/media/...` | SharedMediaScreen title and empty tabs, ContactProfileScreen counts (F10, F11, F14) |
| `feature/groups/.../NewGroupScreen.kt` | F12 |
| `feature/calls/.../CallScreen.kt` | F13 |

---

### Task 0: Branches and version

**Goal:** `-m18` worktrees on `m18-design` from `origin/main` (after the M17 merge); app 0.21.0 (25).

**Files:** Modify `otter-android-m18/app/build.gradle.kts`, setting `versionCode = 25; versionName = "0.21.0"`.

**Acceptance Criteria:**
- [ ] `git -C otter-android log origin/main --oneline | grep -m1 "Merge M17"` prints a line (M17 is merged).
- [ ] Two worktrees exist on `m18-design`; the version commit is in otter-android-m18.

**Verify:** `grep -n versionCode otter-android-m18/app/build.gradle.kts` → `versionCode = 25; versionName = "0.21.0"`

**Steps:**
- [ ] **Step 1:** If M17 is not merged yet, stop and tell the owner; M18 must not branch from the M17 branch.
- [ ] **Step 2:** Run the worktree block, edit the version, then `oc -am "app 0.21.0 (versionCode 25)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 1: Full Otter colour scheme (F1)

**Goal:** Every Material 3 colour role comes from Otter's palette, in light and dark.

**Files:**
- Modify: `core/ui/src/main/kotlin/app/ottermsg/core/ui/theme/Color.kt` (new `OtterPalette` fields), `Theme.kt` (`scheme()`)
- Test: `core/ui/src/test/.../theme/ColorSchemeTest.kt`, `core/ui/src/test/.../theme/ThemeSurfacesScreenshotTest.kt`

**Mapping (binding):**

| Role | Light | Dark |
|---|---|---|
| `surfaceContainerLowest` | `0xFFFFFFFF` | `0xFF111715` |
| `surfaceContainerLow` | `0xFFF7F8F5` | `0xFF1B2320` |
| `surfaceContainer` | `0xFFF2F4F0` | `0xFF202925` (= surface) |
| `surfaceContainerHigh` | `0xFFEDF0EB` | `0xFF26302B` |
| `surfaceContainerHighest` | `0xFFE7EBE6` | `0xFF2A3530` (= surfaceVariant) |
| `surfaceBright` / `surfaceDim` | `0xFFFFFFFF` / `0xFFE3E7E2` | `0xFF303B36` / `0xFF151B19` |
| `surfaceTint` | `primary` | `primary` |
| `secondary` / `onSecondary` | `primary` / `onPrimary` | `primary` / `onPrimary` |
| `secondaryContainer` / `onSecondaryContainer` | `outgoingContainer` / `onOutgoingContainer` | same |
| `tertiary` / `onTertiary` | `primary` / `onPrimary` | same |
| `tertiaryContainer` / `onTertiaryContainer` | `outgoingContainer` / `onOutgoingContainer` | same |
| `inverseSurface` / `inverseOnSurface` | `0xFF2E3532` / `0xFFF0F4F1` | `0xFFE3E9E5` / `0xFF202724` |
| `inversePrimary` | `0xFF83D5C4` | `0xFF006B60` |
| `onError` | `0xFFFFFFFF` | `0xFF690005` |
| `scrim` | `0xFF000000` | `0xFF000000` |

**Acceptance Criteria:**
- [ ] `ColorSchemeTest.noBaselinePurpleLeft`: for light and dark, every `ColorScheme` property (read by reflection over its `Color` getters) is either listed in the mapping above or already set by `scheme()`. None equals the value from Material's `lightColorScheme()` / `darkColorScheme()` defaults, except roles where Otter's value coincides by design (`scrim`, white `surfaceContainerLowest`), which are listed in the test.
- [ ] `ColorSchemeTest.contrastPairs`: every on/container pair has contrast ≥ 4.5 : 1 in both themes (surface containers vs onSurface; secondaryContainer vs onSecondaryContainer; inverseSurface vs inverseOnSurface; errorContainer vs onErrorContainer).
- [ ] Roborazzi `ThemeSurfacesScreenshotTest`:
  - renders a `DropdownMenu`, an `AlertDialog`, a `ModalBottomSheet` content, an unchecked and a checked `Switch`, and `OtterStatusBanner`;
  - renders them before and after, light and dark, at 360 dp and font 1.0;
  - the "after" images show no lilac.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*ColorScheme*' --tests '*ThemeSurfaces*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1:** Record the "before" screenshots on the unchanged theme (`-Proborazzi.test.record=true`); keep them under `build/outputs/roborazzi/before/`.
- [ ] **Step 2:** Write the two failing tests → FAIL.
- [ ] **Step 3:** Add the palette fields and pass every role in `scheme()`, using the table above.
- [ ] **Step 4:** Tests pass, then record the "after" screenshots.
- [ ] **Step 5:** `oc -m "theme: every colour role from Otter's palette, no baseline purple (D170, F1)"`.

---

### Task 2: Settings sections and the «Сеть» row (F2, F3)

**Goal:** Settings is grouped under five section headers, and the network row is titled «Сеть» with the status as its subtitle.

**Files:**
- Create: `core/ui/.../components/OtterSectionHeader.kt`, `fun OtterSectionHeader(text: String, modifier: Modifier = Modifier)`, using `labelLarge` in `primary`, padding: gutter start, 24 dp top, 8 dp bottom, `heading()` semantics.
- Modify: `feature/settings/.../SettingsScreen.kt`, `feature/settings/src/main/res/values{,-en}/strings.xml`
- Test: `feature/settings/src/test/.../SettingsSectionsTest.kt`, `SettingsScreenshotTest.kt`

**Order (binding):**
- the profile row;
- «Общие»: Пригласить в семью, Уведомления, Оформление, Фото и память;
- «Приватность»: Блокировка приложения, Запрет скриншотов, Показывать меня в каталоге сети;
- «Данные»: Резервная копия, Фраза восстановления;
- «Звонки»: Звонки только через сервер, Экономить трафик в видеозвонках, and the FSI row when shown;
- «Сеть»: «Сеть» with the subtitle «Подключено · x · WSS» / «Нет подключения» / the existing status text;
- the version footer.

Strings: `settings_section_general` «Общие» / "General", `settings_section_privacy` «Приватность» / "Privacy", `settings_section_data` «Данные» / "Data", `settings_section_calls` «Звонки» / "Calls", `settings_section_network` «Сеть» / "Network", `settings_network` «Сеть» / "Network".

**Acceptance Criteria:**
- [ ] `sectionsInOrder`: the node tree has the five headers in that order, each with `heading()` semantics, and each row sits under its header.
- [ ] `networkRowTitleIsNetwork`: the row title is «Сеть» in every connection state; the status is in the subtitle; tapping the row still opens Network status.
- [ ] Screenshots at 360/411, font 1.0/1.3, light and dark: headers on the 16 dp gutter, no clipped header at font 1.3.

**Verify:** `$G :feature:settings:testDebugUnitTest --tests '*SettingsSections*' --tests '*SettingsScreenshot*'` → BUILD SUCCESSFUL

**Steps:** before screenshots → failing tests → implement → pass → after screenshots → `oc -m "settings: section headers and a «Сеть» row (D170, F2, F3)"`.

---

### Task 3: Network status texts and the battery row (F4)

**Goal:** No raw English reason codes on the Network status screen; the battery action is a normal row.

**Files:**
- Modify: `feature/settings/.../NetworkStatusScreen.kt` (the `subtitle = maskIps(c.reason)` call around l.234 and the battery `TextButton` around l.195), strings.
- Create: `feature/settings/.../NetworkReasonText.kt`, `@StringRes fun reasonText(reason: String): Int?`. It maps the known codes to strings and returns `null` for unknown codes, which then show the masked raw text as before.
- Test: `NetworkReasonTextTest.kt`, `NetworkStatusScreenshotTest.kt`

**Mapping (binding):**

| Code | ru | en |
|---|---|---|
| `unreachable` | «Узел недоступен» | "Node unreachable" |
| `refused` | «Узел отклонил соединение» | "Connection refused" |
| `timeout` | «Нет ответа» | "No answer" |
| `tls` | «Ошибка защищённого соединения» | "Secure connection failed" |
| `limit: frame` | «Слишком большое сообщение от узла» | "Oversized message from node" |
| `limit: http` | «Неверный ответ узла» | "Bad answer from node" |

Find the actual code strings at the source of `c.reason` (NodeSelector or ConnectionManager) and map the ones that exist. List any codes found that aren't in this table in the report.

**Acceptance Criteria:**
- [ ] `knownCodesTranslated` / `unknownCodeFallsBack`.
- [ ] The battery action is `OtterSettingsRow(stringResource(R.string.network_battery_unrestrict), icon = Icons.Outlined.BatterySaver, onClick = onBattery)` with a chevron, on the gutter. The text stays «Не ограничивать Otter».
- [ ] Screenshots before and after (light and dark, 360 dp, font 1.3).

**Verify:** `$G :feature:settings:testDebugUnitTest --tests '*NetworkReason*' --tests '*NetworkStatusScreenshot*'` → BUILD SUCCESSFUL

**Steps:** before screenshots → failing tests → implement → pass → after → `oc -m "network status: readable reasons, battery row (F4)"`.

---

### Task 4: Message long-press: highlight, anchor, icons (F5)

**Goal:** The menu opens next to the pressed bubble, the bubble is highlighted while the menu is open, and every item has an icon.

**Files:**
- Modify: `core/ui/.../components/AnchoredMenu.kt`. Items get an optional `icon: ImageVector?`. The menu anchors to the bounds of the composable that opened it.
- Modify: `feature/conversation/.../ConversationScreen.kt`, `MessageBubble.kt` (`onLongPress` passes the bubble's bounds; the selected message id is kept in screen state).
- Test: `feature/conversation/src/test/.../MessageMenuTest.kt`, `MessageMenuScreenshotTest.kt`

**Icons (binding):**

| Action | Icon |
|---|---|
| Копировать | `Icons.Outlined.ContentCopy` |
| Закрепить / Открепить | `Icons.Outlined.PushPin` |
| Ответить, if present | `Icons.AutoMirrored.Outlined.Reply` |
| Переслать, if present | `Icons.AutoMirrored.Outlined.Forward` |
| Информация | `Icons.Outlined.Info` |
| Удалить у меня / у всех | `Icons.Outlined.Delete`, tinted `error` |

**Highlight:** `primary` at 12 % alpha over the full row width behind the bubble.

**Acceptance Criteria:**
- [ ] `longPressHighlightsAndOpensMenuAtBubble`: after a long press the row has `SemanticsProperties.Selected = true`, and the menu's top is within 8 dp of the bubble's bottom, or of its top when there's no room below.
- [ ] `highlightClearsOnDismiss`: it clears after back, after an outside tap, and after choosing «Копировать» (Review Focus 3).
- [ ] `everyItemHasIcon`.
- [ ] Screenshots at 360/411, light and dark, for a bubble at the top, middle and bottom of the list.

**Verify:** `$G :feature:conversation:testDebugUnitTest --tests '*MessageMenu*'` → BUILD SUCCESSFUL

**Steps:** before screenshots → failing tests → implement → pass → after → `oc -m "conversation: message menu at the bubble, highlight, icons (D170, F5)"`.

---

### Task 5: Intro layout for Lock, Backup and Phrase; phrase → lock (F8, F9)

**Goal:** One intro pattern for "feature off" screens. The phrase screen offers a way to turn on the lock.

**Files:**
- Create: `core/ui/.../components/OtterIntro.kt`, `fun OtterIntro(icon: ImageVector, text: String, action: String, onAction: () -> Unit, modifier: Modifier = Modifier, secondary: String? = null, onSecondary: () -> Unit = {})`. The layout:
  - a 48 dp icon in `primary` inside a 96 dp `secondaryContainer` circle, centred;
  - 24 dp gap;
  - `bodyLarge` text, centred, on the gutters;
  - 32 dp gap;
  - a full-width `Button` (height ≥ 48 dp) on the gutters;
  - an optional `TextButton` below it.
- Modify:
  - `AppLockScreen.kt`, off state: `Icons.Outlined.Lock`, existing text, «Включить»;
  - `BackupScreen.kt`, off state: `Icons.Outlined.CloudUpload`, existing text, «Включить»;
  - `RecoveryPhraseScreen.kt`, needs-lock state: `Icons.Outlined.Key`, existing text, action «Включить блокировку Otter», which navigates to Lock;
  - `feature/chats/.../InviteScreen.kt`: the error state's «Повторить» uses the same full-width `Button`.
  - Add a nav callback for phrase → lock in `AppNavHost.kt`.
- Strings: `phrase_enable_lock` «Включить блокировку Otter» / "Turn on Otter lock".
- Test: `OtterIntroTest.kt` (core/ui), `IntroScreensScreenshotTest.kt` (feature/settings), `PhraseLockRoundTripTest.kt`

**Acceptance Criteria:**
- [ ] `OtterIntro` keeps the button ≥ 48 dp tall and on the gutters at 360 dp and font 1.3.
- [ ] `phraseNeedsLockOffersLock`: tapping the action calls `onOpenLock`.
- [ ] `phraseRereadsLockStateOnResume` (Review Focus 4): with a fake lock state flipping to on, the screen shows the phrase gate (the existing PIN or auth flow), not the needs-lock text.
- [ ] Screenshots of Lock, Backup, Phrase and Invite-error, before and after, light and dark, 360/411, font 1.0/1.3.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*OtterIntro*' :feature:settings:testDebugUnitTest --tests '*IntroScreens*' --tests '*PhraseLock*' :feature:chats:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:** before screenshots → failing tests → implement → pass → after → `oc -m "settings: one intro layout; phrase screen offers the lock (D170, F8, F9)"`.

---

### Task 6: Notifications status row; Photos and storage layout (F6, F7)

**Goal:** Status rows read as status, and the Photos and storage screen lines up with the rest of Settings.

**Files:**
- Modify: `core/ui/.../components/OtterSettingsRow.kt`. Add `fun OtterStatusRow(title: String, status: String, icon: ImageVector? = null)`: no click, no ripple, no chevron, the status in `bodyMedium` `onSurfaceVariant`, and semantics that merge without a Button role.
- Modify: `NotificationsScreen.kt`. «Быстрые уведомления» becomes an `OtterStatusRow` with status «Работают» / «Недоступны» from the existing state, using the existing strings if they exist.
- Modify: `PhotoStorageScreen.kt`:
  - «Сохранять в галерею» becomes `SwitchRow` on the gutter;
  - «Временные файлы» becomes a row titled «Временные файлы», subtitle «<size> · фото в чатах не удаляются», with a trailing «Очистить» text button;
  - «Фото на телефоне» becomes a row titled «Фото на телефоне» with the size as subtitle.
- Test: `StatusRowSemanticsTest.kt` (core/ui), `NotificationsScreenshotTest.kt`, `PhotoStorageScreenshotTest.kt`

**Acceptance Criteria:**
- [ ] `statusRowHasNoClickAndNoButtonRole` (Review Focus 5).
- [ ] Photos and storage: every title starts at the same x as the section header; no bold size titles.
- [ ] Screenshots before and after, light and dark, 360/411, font 1.0/1.3.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*StatusRow*' :feature:settings:testDebugUnitTest --tests '*NotificationsScreenshot*' --tests '*PhotoStorageScreenshot*'` → BUILD SUCCESSFUL

**Steps:** before → failing tests → implement → pass → after → `oc -m "settings: status rows; photos and storage aligned (F6, F7)"`.

---

### Task 7: Titles, counts and the shared search field (F10, F11, F12)

**Goal:** Each screen title matches its entry, the counts look the same, and both search fields look the same.

**Files:**
- Modify:
  - `feature/chats/.../InviteScreen.kt`: title `settings_invite` «Пригласить в семью»;
  - `feature/media/.../SharedMediaScreen.kt`: title «Медиа, файлы и ссылки», reusing the profile row's string;
  - `feature/media/.../ContactProfileScreen.kt`: the media row title «Медиа, файлы и ссылки» with a trailing count, the same as «Места».
- Modify `OtterSettingsRow`: add `trailing: String? = null`, the text before the chevron in `bodyMedium` `onSurfaceVariant`.
- Create: `core/ui/.../components/OtterSearchField.kt`, `fun OtterSearchField(value: String, onValueChange: (String) -> Unit, placeholder: String, modifier: Modifier = Modifier)`. It's an `OutlinedTextField` with a leading `Icons.Outlined.Search`, a single line, `ImeAction.Search`, and a clear button when not empty. Use it in `NewChatScreen.kt` and `NewGroupScreen.kt`.
- Test: `OtterSearchFieldTest.kt`, `TitlesTest.kt` (feature/media, feature/chats), screenshots.

**Acceptance Criteria:**
- [ ] `inviteTitleMatchesSettingsRow`, `mediaTitleMatchesProfileRow`.
- [ ] `countsAreTrailing`: both profile rows expose their count as a trailing text node, not inside the title.
- [ ] `searchFieldHasIconAndClear`, used by both screens; the New group screenshot shows the magnifier.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*OtterSearchField*' :feature:media:testDebugUnitTest :feature:chats:testDebugUnitTest :feature:groups:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:** before → failing tests → implement → pass → after → `oc -m "ui: matching titles, trailing counts, one search field (F10–F12)"`.

---

### Task 8: Empty states with an icon (F14)

**Goal:** Empty lists show a small icon above the text.

**Files:**
- Modify: `core/ui/.../components/OtterEmptyState.kt`. Add an `icon: ImageVector? = null` parameter: 40 dp in `onSurfaceVariant`, 12 dp above the text. It is used when there's no illustration.
- Modify:
  - SharedMediaScreen tabs: «Фото пока нет» → `Icons.Outlined.PhotoLibrary`; files → `Icons.Outlined.Description`; links → `Icons.Outlined.Link`; places → `Icons.Outlined.Place`;
  - PinnedListScreen empty → `Icons.Outlined.PushPin`;
  - any other plain-text empty state found by `grep -rn "OtterEmptyState(" feature`. List them in the report.
- Test: `EmptyStateIconTest.kt`, screenshots.

**Acceptance Criteria:**
- [ ] Every `OtterEmptyState` call in `feature/` without an illustration passes an icon. A test or lint-like grep check in the report shows none is left.
- [ ] Screenshots before and after for the media tabs and the pinned list, light and dark.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*EmptyState*' :feature:media:testDebugUnitTest :feature:conversation:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:** before → failing tests → implement → pass → after → `oc -m "ui: empty states with an icon (F14)"`.

---

### Task 9: Call screen captions (F13)

**Goal:** Every call control has a short caption, and data saver has a recognisable icon.

**Files:**
- Modify: `feature/calls/.../CallScreen.kt`, strings.
- Captions (ru / en):
  - «Микрофон» / "Mic"
  - «Завершить» / "End"
  - «Динамик» / "Speaker"
  - «Камера» / "Camera"
  - «Экономия» / "Data saver"
- Icon: data saver uses `Icons.Outlined.DataSaverOn`.
- Each caption is 12 sp `labelSmall` in `onSurfaceVariant`, centred, 4 dp under its button, with a max of 1 line plus an ellipsis. The button's `contentDescription` stays the full existing text; the caption is `clearAndSetSemantics {}` so TalkBack reads one label.
- Test: `CallScreenScreenshotTest.kt` (extend the existing one), `CallCaptionsSemanticsTest.kt`

**Acceptance Criteria:**
- [ ] `eachControlHasOneAccessibleLabel` (Review Focus 5).
- [ ] At 360 dp, font 1.3, Russian, no caption is clipped or overlaps its neighbour. Screenshots in audio and video modes, light (the call screen is always dark).

**Verify:** `$G :feature:calls:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:** before → failing tests → implement → pass → after → `oc -m "calls: captions under controls, data-saver icon (F13)"`.

---

### Task 10: Docs, full checks, emulator acceptance, release build

**Goal:** D170 recorded, all tests green, an emulator walk-through of every changed screen, and the release APK and news.

**Files:**
- docs-m18:
  - `00-decisions.md`: D170 "Otter design polish". It covers the full palette mapping (F1), settings sections, the intro layout, status rows, the search field, captions and empty-state icons.
  - `10-otter-design-guidelines.md`: new patterns with screenshots referenced by name.
  - `09-roadmap.md`: the M18 row.
- otter-android-m18: `CHANGELOG.md` 0.21.0 (25), and `docs/m18-manual-test.md` with one row per finding F1–F14 on the emulator in light and dark.

**Acceptance Criteria:**
- [ ] `$G test lintDebug` green; secrets-check ok in both repos.
- [ ] otter-desktop compiles against otter-android-m18 (`-Potter.android.dir=../otter-android-m18 :app:compileKotlin`), with no desktop change (core/ui is Android-only; the desktop is unaffected).
- [ ] Emulator walk-through on m8_api34 in light and dark, plus m8_api30 at font 1.3: every F row PASS, with screenshots in the manual-test doc's notes.
- [ ] Release APK `otter-server/dist/otter-app_0.21.0.apk` (+ `SHA256SUMS`), news `dist/news/0.21.0.md` (ru + en: «Обновили оформление: …»), log `~/Documents/otter-private/releases/<date>-0.21.0.md`.
- [ ] Rollout commands for the owner: `deploy/release-apk.sh 0.21.0 dist/otter-app_0.21.0.apk`. No node change.

**Verify:** `cd otter-android-m18 && $G test lintDebug` → BUILD SUCCESSFUL; `scripts/secrets-check.sh` → `secrets check: ok`

**Steps:**
- [ ] **Step 1:** Docs and CHANGELOG; commit per repo.
- [ ] **Step 2:** Full tests and lint, then the desktop compile (one job at a time).
- [ ] **Step 3:** Emulator walk-through (no Gradle running); fill in the rows.
- [ ] **Step 4:** Release build, sha256, news and release log; tell the owner.
- [ ] **Step 5:** Wait for "merge". Then per repo: merge `--no-ff` "Merge M18: design polish (app 0.21.0)", secrets-check, push; remove the worktrees; run `scripts/overview-stats.py` and commit OVERVIEW.md.
