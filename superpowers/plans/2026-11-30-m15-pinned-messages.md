# M15 Pinned messages — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers-extended-cc:subagent-driven-development (recommended) or superpowers-extended-cc:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Any message can be pinned for me or for everyone in the chat (up to 10), shown in a strip under the chat
header and in a list, and unpinned the same way.

**Architecture:** A new E2E content kind `PinMessage` (Content.body = 8) travels like M11 live-location updates (1:1
Signal envelope / group sender key, not urgent). A `pins` table (Room v14) holds local and shared pins with a
last-writer-wins `updated_ms`; pure `PinRules` decides conflicts, the 10-cap and pending pins. The conversation screen
gets menu items, dialogs, a strip and a list screen. Nodes see nothing new.

**Tech Stack:** Kotlin, Compose M3, Room (AutoMigration), Hilt, protobuf (buf/`make gen` in otter-server), Robolectric + Roborazzi.

**Spec:** `docs/superpowers/specs/2026-11-30-m15-pinned-messages-design.md` (approved 2026-11-30).
**Versions:** app **0.18.0** (versionCode **22**); server stays **0.13.0** (proto copies + generated code only).
**Decision:** **D161**. Room **13 → 14**.
**Precondition:** M14 merged into main (`git -C otter-android log origin/main --oneline | grep -m1 "Merge M14"`). If it
is not merged yet, stop and tell the owner — M15 branches from main after M14.

---

## Facts from the code (main 2026-11-30)

| Question | Answer | Source |
|---|---|---|
| Content kinds | `Content.body` oneof up to `location_update = 7`; `sent_ms = 10` | `otter-server/proto/otter/v1/content.proto:8-19` |
| 1:1 receive | `MailboxReceiver.handle`: per-kind `when` before the DB tx (CALL, LOCATION_UPDATE, GROUP_UPDATE, …: `markSeen(key); acks += key; continue`), then `handleContent` in a tx for DATA/RECEIPT | `core/data/.../messaging/MailboxReceiver.kt:107-160` |
| Group receive | `GroupReceiver.place(sender, recordKey, content, envelopeSentMs, receivedMs)`: LOCATION_UPDATE applied only if sender is a current member; then DATA only | `GroupReceiver.kt:186-200` |
| Non-message send | `LocationSender.update`: `OutboxEntity(recipientUserId = if (gid != null) ByteArray(0) else peer, groupId = gid, contentBytes, messageLocalId = null, urgent = false, createdMs, expiresMs)` + `outbox.kick()` | `core/data/.../location/LocationSender.kt:64-95` |
| Message lookup | `MessageEntity(messageId, conversationId, senderId, outgoing, sentMs, body, kind, systemData, …)`; `MessageDao.byMessageId(id)` | `core/database/.../entity/MessageEntity.kt`, `dao/MessageDao.kt:25` |
| Kinds | `MessageKind` … `LOCATION = 9`, `FILE = 10` | `core/database/.../model/MessageStatus.kt:5-20` |
| Room | version 13, AutoMigrations 1→…→13, `MigrationTest` | `core/database/.../OtterDatabase.kt:44-55` |
| Message menu | `AnchoredMenu(actions = buildList { … MenuAction(label) { … } })` and matching TalkBack `CustomAccessibilityAction`s | `feature/conversation/.../ConversationScreen.kt:500-530` |
| Focus a message | route `conversation/{id}?focus=<localId>` (M13 «Показать в чате») | `grep -rn "focus" feature/conversation/src/main` |
| Backup | `SnapshotCodec` export/import; `BackupSnapshot` last field `news_muted = 14` | `core/data/.../backup/SnapshotCodec.kt`, `backup.proto:9-24` |
| Proto copies | edit in `otter-server/proto/otter/v1/`, `make gen`; app copies with `otter-android/scripts/sync-proto.sh` (`OTTER_SERVER_DIR` overrides the source) | `otter-server/Makefile`, `scripts/sync-proto.sh` |

## Branches, worktrees, commits

```bash
cd ~/Documents/Projects/OttterMSG
for r in otter-server otter-android docs; do
  git -C $r fetch origin && git -C $r worktree add ../$r-m15 -b m15-pins origin/main
done
cp otter-android/local.properties otter-android-m15/local.properties
source ~/Documents/otter-private/tools/oc.sh     # oc, JAVA_HOME, PATH, $G
```
Work only in `otter-server-m15`, `otter-android-m15`, `docs-m15`. Commit with `oc` (UTC 12:00:SS, D57); every message
ends with `-m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`; no `Claude-Session:` line; no hooks.
**Laptop limits:** `$G` (= `nice -n 15 ionice -c3 ./gradlew --max-workers=4`), `go test -p 4`, one heavy job at a time,
module/`--tests` filters while iterating, never Gradle and an emulator together. Never create, print or commit
`google-services.json`, `fcm*.json`, `release.jks`, `keystore.properties`. Never connect to the owner's servers.

## File map

| File | Responsibility |
|---|---|
| `otter-server-m15/proto/otter/v1/content.proto`, `backup.proto` | `PinMessage`, `BackupPin` |
| `core/database/.../entity/PinEntity.kt`, `dao/PinDao.kt` (new) | storage |
| `core/data/.../pins/PinRules.kt` (new, pure) | conflict rule, clamp, cap |
| `core/data/.../pins/PinRepository.kt` (new) | pin/unpin (local + shared send), incoming apply with checks, pending apply, observe |
| `MailboxReceiver.kt`, `GroupReceiver.kt` | route `PIN` content; apply pending pins after a message insert |
| `feature/conversation/.../PinStrip.kt`, `PinDialogs.kt`, `PinnedListScreen.kt` (new) | UI |
| `ConversationViewModel.kt`, `ConversationScreen.kt`, `MessageBubble.kt`/`SystemEventChip.kt` | menu, strip, system line |
| `SnapshotCodec.kt` | backup |

---

### Task 0: Branches and version

**Goal:** Worktrees on `m15-pins`; app 0.18.0 (22).

**Files:** Modify `otter-android-m15/app/build.gradle.kts` (`versionCode = 22; versionName = "0.18.0"`)

**Acceptance Criteria:**
- [ ] Three worktrees exist from `origin/main` (which contains "Merge M14").
- [ ] Version 0.18.0 (22) committed.

**Verify:** `grep -n versionCode otter-android-m15/app/build.gradle.kts` → `versionCode = 22; versionName = "0.18.0"`

**Steps:**
- [ ] **Step 1:** Precondition check, then the worktree commands above.
- [ ] **Step 2:** Edit the version line; `oc -am "app 0.18.0 (versionCode 22)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 1: Protocol — PinMessage and BackupPin

**Goal:** The new messages exist in the server's proto (with generated Go) and in the app's copy.

**Files:**
- Modify: `otter-server-m15/proto/otter/v1/content.proto`, `otter-server-m15/proto/otter/v1/backup.proto`
- Generated: `otter-server-m15/internal/proto/otterv1/*.pb.go`
- Copy: `otter-android-m15/core/proto/src/main/proto/otter/v1/*.proto` (via `scripts/sync-proto.sh`; check the script for the exact target dir)

**Acceptance Criteria:**
- [ ] `Content.pin = 8` (`PinMessage {message_id=1, author=2, pinned=3, group=4}`); `BackupSnapshot.pins = 15`, `BackupPin` fields 1–9 as in the spec.
- [ ] `make gen` clean; `nice -n 15 go test -p 4 -count=1 ./...` all ok; app `$G :core:proto:build` (or the module that compiles protos) ok.

**Verify:** `cd otter-server-m15 && make gen && nice -n 15 go test -p 4 -count=1 ./... 2>&1 | tail -3` → `ok` lines, no FAIL

**Steps:**
- [ ] **Step 1:** In `content.proto`, inside `Content.body` after `LocationUpdate location_update = 7; // M11 (D140)` add
  `PinMessage pin = 8;           // M15 (D161)`, and after the `LocationUpdate` message add:

```proto
// M15 (D161): pin or unpin a message for everyone in the chat. Not urgent, no receipts, never shown as a message,
// never creates a chat; apps before 0.18.0 ignore it. Conflicts: the larger Content.sent_ms wins per message.
message PinMessage {
  bytes message_id = 1;    // the pinned message's DataMessage.message_id
  bytes author = 2;        // that message's sender user id
  bool pinned = 3;         // true = pin, false = unpin
  GroupContext group = 4;  // set in groups (SENDER_KEY envelope)
}
```
- [ ] **Step 2:** In `backup.proto`, `BackupSnapshot` add `repeated BackupPin pins = 15;  // D161` and:

```proto
message BackupPin {
  int64 conversation_id = 1; bytes message_id = 2; bytes author = 3; bool shared = 4; bool hidden = 5;
  bytes pinned_by = 6; int64 pinned_ms = 7; int64 updated_ms = 8; bool active = 9;
}
```
- [ ] **Step 3:** `make gen`, go tests; `oc -am "proto: PinMessage and BackupPin (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` in otter-server-m15.
- [ ] **Step 4:** `cd ../otter-android-m15 && OTTER_SERVER_DIR=../otter-server-m15 scripts/sync-proto.sh`; build the proto module; `oc -am "proto: sync PinMessage (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 2: Room v14 — pins table and SYSTEM_PIN kind

**Goal:** `pins` table, `PinDao`, migration 13 → 14, `MessageKind.SYSTEM_PIN = 11`.

**Files:**
- Create: `otter-android-m15/core/database/src/main/kotlin/app/ottermsg/core/database/entity/PinEntity.kt`
- Create: `otter-android-m15/core/database/src/main/kotlin/app/ottermsg/core/database/dao/PinDao.kt`
- Modify: `OtterDatabase.kt` (entity, version 14, `AutoMigration(from = 13, to = 14)`, `abstract fun pinDao(): PinDao`), `model/MessageStatus.kt` (`SYSTEM_PIN`)
- Generated: `core/database/schemas/app.ottermsg.core.database.OtterDatabase/14.json`
- Test: `core/database/src/test/.../PinDaoTest.kt`; extend `MigrationTest` with 13 → 14

**Acceptance Criteria:**
- [ ] Visible pins query returns `active AND NOT hidden AND NOT pending` ordered `pinned_ms DESC, message_id`.
- [ ] Deleting a conversation deletes its pins (FK cascade).
- [ ] Migration 13 → 14 keeps all data.

**Verify:** `$G :core:database:testDebugUnitTest --tests '*PinDaoTest*' --tests '*MigrationTest*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Failing test** `PinDaoTest` (in-memory Room as in the existing DAO tests): insert a conversation, 3
  pins (one hidden, one pending, one active) → `visible(cid)` returns only the active one; `delete conversation` →
  `all(cid)` empty; `upsert` replaces by (conversation_id, message_id).
- [ ] **Step 2: Entity and DAO:**

```kotlin
@Entity(tableName = "pins", primaryKeys = ["conversation_id", "message_id"],
    foreignKeys = [ForeignKey(entity = ConversationEntity::class, parentColumns = ["id"], childColumns = ["conversation_id"], onDelete = ForeignKey.CASCADE)])
data class PinEntity(
    @ColumnInfo(name = "conversation_id") val conversationId: Long,
    @ColumnInfo(name = "message_id") val messageId: ByteArray,
    val author: ByteArray,
    val shared: Boolean,
    val hidden: Boolean = false,
    val active: Boolean = true,
    @ColumnInfo(name = "pinned_by") val pinnedBy: ByteArray,
    @ColumnInfo(name = "pinned_ms") val pinnedMs: Long,
    @ColumnInfo(name = "updated_ms") val updatedMs: Long,
    val pending: Boolean = false,
)
```
  (Check `ConversationEntity`'s primary-key column name and use it in `parentColumns`. Add `equals/hashCode` over
  `conversationId + messageId.contentHashCode()` like other ByteArray entities do.)

```kotlin
@Dao
interface PinDao {
    @Upsert suspend fun upsert(p: PinEntity)
    @Query("SELECT * FROM pins WHERE conversation_id = :cid AND message_id = :messageId") suspend fun get(cid: Long, messageId: ByteArray): PinEntity?
    @Query("SELECT * FROM pins WHERE conversation_id = :cid") suspend fun all(cid: Long): List<PinEntity>
    @Query("""SELECT * FROM pins WHERE conversation_id = :cid AND active = 1 AND hidden = 0 AND pending = 0
              ORDER BY pinned_ms DESC, message_id""") fun observeVisible(cid: Long): Flow<List<PinEntity>>
    @Query("""SELECT * FROM pins WHERE conversation_id = :cid AND active = 1 AND hidden = 0 AND pending = 0
              ORDER BY pinned_ms DESC, message_id""") suspend fun visible(cid: Long): List<PinEntity>
    @Query("SELECT * FROM pins WHERE pending = 1 AND message_id = :messageId") suspend fun pendingFor(messageId: ByteArray): List<PinEntity>
    @Query("SELECT COUNT(*) FROM pins WHERE conversation_id = :cid AND pending = 1") suspend fun pendingCount(cid: Long): Int
    @Query("DELETE FROM pins WHERE pending = 1 AND updated_ms < :beforeMs") suspend fun dropOldPending(beforeMs: Long): Int
    @Query("SELECT * FROM pins") suspend fun everything(): List<PinEntity>
}
```
- [ ] **Step 3:** `MessageKind`: `/** M15 (D161): a shared pin/unpin line; sender = actor, system_data = PinMessage bytes. Local, silent. */ const val SYSTEM_PIN = 11`.
- [ ] **Step 4:** Database changes; build to export `14.json`; MigrationTest 13 → 14; run Verify → PASS.
- [ ] **Step 5:** `oc -am "db: pins table, Room v14 (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` (add new files first).

---

### Task 3: PinRules (pure)

**Goal:** One tested place for the conflict rule, the clamp, the cap and pending limits.

**Files:**
- Create: `otter-android-m15/core/data/src/main/kotlin/app/ottermsg/core/data/pins/PinRules.kt`
- Test: `otter-android-m15/core/data/src/test/kotlin/app/ottermsg/core/data/pins/PinRulesTest.kt`

**Acceptance Criteria:**
- [ ] `accept(stored, eventMs)` false when `eventMs <= stored.updatedMs`.
- [ ] `clamp(sentMs, now)` = `min(sentMs, now + 5 min)`, and `now` when `sentMs <= 0`.
- [ ] `overCap(visible)` returns the pins beyond the newest 10 (same order as the DAO).
- [ ] Pending limit 50 per chat, 7 days.

**Verify:** `$G :core:data:testDebugUnitTest --tests '*PinRulesTest*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Test:**

```kotlin
class PinRulesTest {
    private fun pin(ms: Long, id: Int) = PinEntity(1, byteArrayOf(id.toByte()), byteArrayOf(9), shared = true,
        pinnedBy = byteArrayOf(9), pinnedMs = ms, updatedMs = ms)

    @Test fun newerWins() {
        assertTrue(PinRules.accept(null, 5)); assertTrue(PinRules.accept(pin(4, 1), 5))
        assertFalse(PinRules.accept(pin(5, 1), 5)); assertFalse(PinRules.accept(pin(6, 1), 5))
    }
    @Test fun clamp() {
        assertEquals(1_000L, PinRules.clamp(1_000, 2_000))
        assertEquals(2_000L + PinRules.FUTURE_MS, PinRules.clamp(Long.MAX_VALUE, 2_000))
        assertEquals(2_000L, PinRules.clamp(0, 2_000))
    }
    @Test fun capKeepsNewestTen() {
        val v = (1..12).map { pin(it.toLong(), it) }.sortedWith(PinRules.ORDER)
        assertEquals(listOf(2L, 1L), PinRules.overCap(v).map { it.pinnedMs })
    }
}
```
- [ ] **Step 2: Implementation:**

```kotlin
package app.ottermsg.core.data.pins

/** D161: pure rules for pins. */
object PinRules {
    const val MAX_VISIBLE = 10
    const val MAX_PENDING = 50
    const val PENDING_TTL_MS = 7L * 24 * 3600 * 1000
    const val FUTURE_MS = 5L * 60 * 1000
    const val SNIPPET = 40

    /** Newest first, ties by message id bytes — the DAO's ORDER BY, so every phone caps the same pins. */
    val ORDER: Comparator<PinEntity> = compareByDescending<PinEntity> { it.pinnedMs }.thenComparator { a, b -> compareBytes(a.messageId, b.messageId) }

    fun accept(stored: PinEntity?, eventMs: Long): Boolean = stored == null || eventMs > stored.updatedMs
    fun clamp(sentMs: Long, now: Long): Long = if (sentMs <= 0) now else minOf(sentMs, now + FUTURE_MS)
    fun overCap(visibleInOrder: List<PinEntity>): List<PinEntity> = visibleInOrder.drop(MAX_VISIBLE)

    private fun compareBytes(a: ByteArray, b: ByteArray): Int {
        for (i in 0 until minOf(a.size, b.size)) { val c = (a[i].toInt() and 0xff) - (b[i].toInt() and 0xff); if (c != 0) return c }
        return a.size - b.size
    }
}
```
  Check that SQLite's BLOB `ORDER BY message_id` is also bytewise (memcmp) — it is; keep both orders equal.
- [ ] **Step 3:** Run → PASS; `oc -m "pins: PinRules (D161)" …` (add files first).

---

### Task 4: PinRepository — send, receive, pending, hostile tests

**Goal:** Pin/unpin locally or for everyone, apply incoming pins with all checks, apply pending pins when the message arrives.

**Files:**
- Create: `otter-android-m15/core/data/src/main/kotlin/app/ottermsg/core/data/pins/PinRepository.kt`
- Modify: `MailboxReceiver.kt` (route `Content.BodyCase.PIN` in the pre-tx `when`; after a DATA insert call `pins.onMessageStored(cid, messageId, senderId)`), `GroupReceiver.kt` (`place`: PIN branch; after a stored group DATA call the same hook), the Hilt module that provides repositories
- Test: `otter-android-m15/core/data/src/test/kotlin/app/ottermsg/core/data/pins/PinRepositoryTest.kt`

**Acceptance Criteria:**
- [ ] `pin(localId, shared)`: local → row `shared = false`, nothing sent; shared → row + `OutboxEntity(urgent = false)` with a `PinMessage` (1:1 to peer; group with `groupId`), plus my own `SYSTEM_PIN` line («Вы закрепили…»). News chat: `shared` forced to false.
- [ ] `unpin(localId, everyone)`: local pin → `active = false`; shared pin + `everyone = false` → `hidden = true`, nothing sent; shared + `everyone = true` → `active = false` + send + line.
- [ ] Incoming (1:1 and group) applies only when all spec checks pass; every reject is a test: non-member group sender; target in another conversation; `author` not me/sender in 1:1; replay of an older pin after a newer unpin; 1:1 from a contact without a conversation (no chat created); group pin while I'm not a member.
- [ ] Accepted incoming shared pin/unpin inserts a `SYSTEM_PIN` line **without** `incrementUnread`, `touch` or alerts.
- [ ] Unknown target → `pending = true` row (≤ 50 per chat; beyond → dropped); `onMessageStored` turns it into a real pin; pending older than 7 days are deleted by `dropOldPending` (called from `MailboxReceiver.handle` start).
- [ ] After every change the 10-cap is applied (`active = false` for `overCap`).

**Verify:** `$G :core:data:testDebugUnitTest --tests '*PinRepositoryTest*' --tests '*PinRulesTest*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Failing tests** (Robolectric, in-memory DB and the fakes used by existing `MailboxReceiver`/`GroupReceiver`
  tests — `grep -rln "class .*MailboxReceiverTest\|GroupReceiverTest" core/data/src/test`). Write one test per
  criterion; for incoming cases build `Content.newBuilder().setPin(PinMessage…).setSentMs(t)` and call
  `pins.onIncoming(senderId, groupId, content.pin, content.sentMs)` directly (the receiver routing is covered by one
  end-to-end test through `MailboxReceiver.handle` with a fake signed envelope, copying the existing receiver test
  helpers).
- [ ] **Step 2: Implementation** (inject `OtterDatabase`, `AccountRepository`/accounts, `Outbox`, clock, sync trigger —
  same as `LocationSender`):

```kotlin
/** D161: pins — local or shared — and incoming PinMessages. */
@Singleton
class PinRepository @Inject constructor(private val db: OtterDatabase, private val accounts: Accounts,
                                        private val outbox: Outbox, private val clock: Clock, private val trigger: SyncTrigger) {
    private val pins get() = db.pinDao()

    fun observe(cid: Long): Flow<List<PinEntity>> = pins.observeVisible(cid)

    /** Pins message [localId]; [shared] = for everyone (ignored in the news chat). */
    suspend fun pin(localId: Long, shared: Boolean) = change(localId, pinned = true, everyone = shared)

    /** Unpins: a shared pin with [everyone] = false is only hidden on this phone. */
    suspend fun unpin(localId: Long, everyone: Boolean) = change(localId, pinned = false, everyone = everyone)

    private suspend fun change(localId: Long, pinned: Boolean, everyone: Boolean) {
        val me = accounts.require().userId
        val sent = db.tx {
            val m = db.messageDao().get(localId) ?: return@tx false
            val conv = db.conversationDao().get(m.conversationId) ?: return@tx false
            val now = clock.now()
            val stored = pins.get(conv.id, m.messageId)
            val canShare = everyone && conv.type != ConversationType.NEWS &&
                (conv.groupId == null || db.groupDao().get(conv.groupId)?.iAmMember == true)
            // unpinning sends only for a pin that is shared; a local pin is never announced
            val share = if (pinned) canShare else canShare && stored?.shared == true
            when {
                pinned -> pins.upsert(PinEntity(conv.id, m.messageId, m.senderId, shared = share || stored?.shared == true && stored.active,
                    hidden = false, active = true, pinnedBy = me, pinnedMs = now, updatedMs = now))
                stored == null -> return@tx false
                stored.shared && !share -> pins.upsert(stored.copy(hidden = true))
                else -> pins.upsert(stored.copy(active = false, updatedMs = now))
            }
            applyCap(conv.id)
            if (!share) return@tx false
            val p = PinMessage.newBuilder().setMessageId(bs(m.messageId)).setAuthor(bs(m.senderId)).setPinned(pinned)
                .apply { conv.groupId?.let { setGroup(GroupContext.newBuilder().setGroupId(bs(it))) } }
            val content = Content.newBuilder().setPin(p).setSentMs(now).build().toByteArray()
            db.outboxDao().insert(OutboxEntity(recipientUserId = if (conv.groupId != null) ByteArray(0) else checkNotNull(conv.peerUserId),
                groupId = conv.groupId, contentBytes = content, messageLocalId = null, urgent = false, createdMs = now))
            insertLine(conv.id, me, p.build(), now, outgoing = true)
            true
        }
        if (sent) { outbox.kick(); trigger.now() }
    }
```
  (Use the real names: the account accessor used by `LocationSender`, `ConversationType.NEWS` or however the news chat
  is detected (`ConversationEntity.type`), `db.messageDao().get(localId)` or its equivalent; adjust, don't invent.)

```kotlin
    /** Incoming shared pin/unpin; [groupId] = the envelope's group (null for 1:1). Silently ignores anything invalid. */
    suspend fun onIncoming(sender: ByteArray, groupId: ByteArray?, p: PinMessage, sentMs: Long) = db.tx {
        val me = accounts.require().userId
        val now = clock.now()
        val at = PinRules.clamp(sentMs, now)
        val gid = if (p.hasGroup()) p.group.groupId.toByteArray() else null
        if (!(gid contentEqualsNullable groupId)) return@tx
        val conv = if (gid != null) {
            val g = db.groupDao().get(gid) ?: return@tx
            if (!g.iAmMember || db.groupDao().isMember(gid, sender) == 0) return@tx
            db.conversationDao().byGroup(gid) ?: return@tx
        } else db.conversationDao().byPeer(sender) ?: return@tx          // never creates a chat
        val mid = p.messageId.toByteArray(); val author = p.author.toByteArray()
        if (mid.size != 16) return@tx
        if (gid == null && !(author.contentEquals(me) || author.contentEquals(sender))) return@tx
        val target = db.messageDao().byMessageId(mid)
        if (target != null && (target.conversationId != conv.id || !target.senderId.contentEquals(author))) return@tx
        val stored = pins.get(conv.id, mid)
        if (!PinRules.accept(stored, at)) return@tx
        if (target == null) {
            if (stored == null && pins.pendingCount(conv.id) >= PinRules.MAX_PENDING) return@tx
            pins.upsert(PinEntity(conv.id, mid, author, shared = true, active = p.pinned, pinnedBy = sender, pinnedMs = at, updatedMs = at, pending = true))
            return@tx
        }
        pins.upsert(PinEntity(conv.id, mid, author, shared = true, hidden = if (p.pinned) false else stored?.hidden ?: false,
            active = p.pinned, pinnedBy = if (p.pinned) sender else stored?.pinnedBy ?: sender,
            pinnedMs = if (p.pinned) at else stored?.pinnedMs ?: at, updatedMs = at))
        applyCap(conv.id)
        insertLine(conv.id, sender, p, at, outgoing = false)
    }

    /** A message was stored: a pending pin for it becomes real (if it belongs to this chat and author). */
    suspend fun onMessageStored(cid: Long, messageId: ByteArray, author: ByteArray) {
        val ps = pins.pendingFor(messageId).filter { it.conversationId == cid && it.author.contentEquals(author) }
        for (p in ps) pins.upsert(p.copy(pending = false))
        if (ps.isNotEmpty()) applyCap(cid)
    }

    suspend fun dropOldPending() { pins.dropOldPending(clock.now() - PinRules.PENDING_TTL_MS) }

    private suspend fun applyCap(cid: Long) {
        PinRules.overCap(pins.visible(cid)).forEach { pins.upsert(it.copy(active = false)) }
    }

    /** The silent line: no unread, no touch, no alert (D161). */
    private suspend fun insertLine(cid: Long, actor: ByteArray, p: PinMessage, at: Long, outgoing: Boolean) {
        db.messageDao().insert(MessageEntity(messageId = ByteArray(16).also(rng::nextBytes), conversationId = cid, senderId = actor,
            outgoing = outgoing, sentMs = at, receivedMs = clock.now(), body = "", status = MessageStatus.DELIVERED,
            kind = MessageKind.SYSTEM_PIN, systemData = p.toByteArray()))
    }
}
```
  (`contentEqualsNullable`: small private helper — both null, or both non-null and equal. Add DAO methods used here
  that don't exist yet, e.g. `ConversationDao.byGroup`, `GroupDao.isMember` already exists per `GroupReceiver`.)
- [ ] **Step 3: Routing.** `MailboxReceiver` pre-tx `when`: 

```kotlin
                // D161: a pin moves only a pin row and adds a silent line; never a chat, a notification or a receipt
                Content.BodyCase.PIN -> {
                    if (!content.pin.hasGroup()) pins.onIncoming(sender.userId, null, content.pin, content.sentMs)
                    markSeen(key); acks += key; continue
                }
```
  `GroupReceiver.place`: before the DATA check,
  `if (content.bodyCase == Content.BodyCase.PIN) { if (content.pin.hasGroup()) pins.onIncoming(sender, content.pin.group.groupId.toByteArray(), content.pin, content.sentMs); return }`.
  After a stored incoming DATA in both receivers: `pins.onMessageStored(cid, d.messageId.toByteArray(), sender)`.
  Call `pins.dropOldPending()` at the start of `MailboxReceiver.handle`.
- [ ] **Step 4:** Run Verify and the whole `:core:data` unit tests → PASS.
- [ ] **Step 5:** `oc -am "pins: repository, incoming checks, pending pins (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 5: Conversation UI — menu, dialogs, strip, system line

**Goal:** People can pin/unpin from the message menu and see the strip and the silent lines.

**Files:**
- Create: `feature/conversation/.../PinStrip.kt`, `feature/conversation/.../PinDialogs.kt`
- Modify: `ConversationViewModel.kt` (pins flow, actions), `ConversationScreen.kt` (menu + TalkBack actions, strip under the top bar, dialogs), `SystemEventChip.kt`/message mapping (SYSTEM_PIN text), strings ru/en
- Test: `feature/conversation/src/test/.../PinUiTest.kt`

**Acceptance Criteria:**
- [ ] Menu shows «Закрепить» for TEXT/PHOTO/FILE/LOCATION (not system/call/undecryptable/news-item-less cases), «Открепить» when visible-pinned.
- [ ] Dialog choices per spec (1:1 with the peer's name, group «У всех», news none); unpin dialog only for shared pins.
- [ ] Strip: label «Закреплённое сообщение» / «Закреплено · N из M», snippet rules, tap → focus message + next older (cycles); list icon → `onOpenPins()`; TalkBack text and custom action.
- [ ] SYSTEM_PIN renders «Анна закрепила «…»» / «Анна открепила «…»» / «Вы закрепили «…»», snippet ≤ 40 chars of the target (or «сообщение» when the target is gone).
- [ ] Roborazzi `m15_strip_1`, `m15_strip_3`, `m15_dialog_1to1`, `m15_dialog_group`, `m15_system_line`.

**Verify:** `$G :feature:conversation:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1: Strings** (ru; en in `values-en`):

```xml
<string name="pin_action">Закрепить</string>
<string name="unpin_action">Открепить</string>
<string name="pin_title">Закрепить сообщение?</string>
<string name="pin_for_both">У меня и у %1$s</string>
<string name="pin_for_all">У всех</string>
<string name="pin_only_me">Только у меня</string>
<string name="unpin_title">Открепить сообщение?</string>
<string name="unpin_for_all">Открепить у всех</string>
<string name="pin_strip_one">Закреплённое сообщение</string>
<string name="pin_strip_n">Закреплено · %1$d из %2$d</string>
<string name="pin_strip_cd">%1$s: %2$s. Нажмите, чтобы перейти</string>
<string name="pin_list_open">Все закреплённые</string>
<string name="pin_line_pinned">%1$s закрепил(а) «%2$s»</string>
<string name="pin_line_unpinned">%1$s открепил(а) «%2$s»</string>
<string name="pin_line_you_pinned">Вы закрепили «%1$s»</string>
<string name="pin_line_you_unpinned">Вы открепили «%1$s»</string>
<string name="pin_snippet_photo">📷 Фото</string>
<string name="pin_snippet_location">📍 Местоположение</string>
<string name="pin_snippet_gone">сообщение</string>
```
- [ ] **Step 2: VM.** `val pins: StateFlow<List<PinUi>>` (`PinUi(localId: Long?, messageId, snippet, senderName, sentMs, shared)` mapped from `PinRepository.observe(conversationId)` joined with messages), `var pinIndex` in `savedState`, `fun pin(localId, shared)`, `fun unpin(localId, everyone)`, `fun nextPin(): Long?` (returns the localId to focus and advances the index modulo size). Inject `PinRepository` through the existing `ConversationStore`-style seam (add default methods to the interface so test fakes keep compiling).
- [ ] **Step 3: Strip composable** (`PinStrip(pins, index, onTap, onOpenList)`): `Surface(tonalElevation = 2.dp)` row 56 dp min: left `Column` of up to 4 bar segments (3 dp wide, teal current / outline others), texts column (`labelMedium` teal + `bodyMedium` 1 line ellipsis), trailing `IconButton(Icons.AutoMirrored.Outlined.List, contentDescription = pin_list_open)`. Placed between the top bar and the message list in `ConversationScreen` (inside the Scaffold content, above the `LazyColumn`), hidden when `pins` is empty.
- [ ] **Step 4: Dialogs** (`PinDialogs.kt`): `PinChoiceDialog(peerName: String?, isGroup: Boolean, onChoice: (shared: Boolean) -> Unit, onDismiss)` and `UnpinChoiceDialog(onChoice: (everyone: Boolean) -> Unit, onDismiss)` as M3 `AlertDialog` with three text buttons stacked vertically (long labels).
- [ ] **Step 5: Menu.** In `AnchoredMenu` actions and in the TalkBack custom actions add «Закрепить»/«Открепить» with the rules; news chat → `vm.pin(id, shared = false)` directly; local-only pin → `vm.unpin(id, everyone = false)` directly.
- [ ] **Step 6: System line.** Map `SYSTEM_PIN` messages to the existing centred system chip with the text above (actor name from contacts; snippet from `messageDao.byMessageId(pin.messageId)`: TEXT → first 40 chars + «…», PHOTO → `pin_snippet_photo` (+ caption), FILE → «📎 name», LOCATION → `pin_snippet_location`, missing → `pin_snippet_gone`).
- [ ] **Step 7: Tests + screenshots**, run Verify → PASS.
- [ ] **Step 8:** `oc -am "pins: menu, dialogs, strip and silent lines in the chat (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` (add new files first).

---

### Task 6: «Закреплённые сообщения» screen

**Goal:** A list of all visible pins with unpin and jump-to-message.

**Files:**
- Create: `feature/conversation/.../PinnedListScreen.kt` (+ `PinnedListViewModel` or reuse the conversation VM via route args)
- Modify: the app nav graph (route `pins/{cid}`; find it with `grep -rn "\"conversation/" app/src/main/java`), `ConversationScreen` (`onOpenPins`)
- Test: `feature/conversation/src/test/.../PinnedListTest.kt`

**Acceptance Criteria:**
- [ ] Newest first; row = sender name, date (`d MMM`), 2-line snippet, trailing «Открепить» icon (`Icons.Outlined.PushPin` crossed: use `Icons.Outlined.LinkOff` if no unpin icon exists — check `material-icons-extended` for `PushPin`).
- [ ] Tap row → `conversation/{cid}?focus=<localId>`; unpin follows the dialog rules; empty state «Нет закреплённых сообщений» (`OtterEmptyState`).
- [ ] Roborazzi `m15_list`, `m15_list_empty`.

**Verify:** `$G :feature:conversation:testDebugUnitTest --tests '*PinnedListTest*'` and `$G :app:testDebugUnitTest` (nav compiles) → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1:** Test for ordering, tap callback with the right localId, unpin dialog for shared pins, empty state.
- [ ] **Step 2:** Implement with `OtterTopBar(title = "Закреплённые", onBack)` + `LazyColumn`; strings `pins_title` «Закреплённые сообщения», `pins_empty` «Нет закреплённых сообщений».
- [ ] **Step 3:** Route + wiring; run Verify → PASS.
- [ ] **Step 4:** `oc -am "pins: list screen (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 7: Backup

**Goal:** Pins survive backup/restore.

**Files:** Modify `core/data/.../backup/SnapshotCodec.kt`; Test: extend the existing `SnapshotCodecTest` (`grep -rln SnapshotCodec core/data/src/test`).

**Acceptance Criteria:**
- [ ] Export writes every non-pending pin as `BackupPin`; import restores them mapped to the restored conversation ids (same mapping the codec uses for messages); pins of the news chat are skipped (it isn't backed up, D67).
- [ ] Round-trip test: 3 pins (local, shared, hidden) come back equal.

**Verify:** `$G :core:data:testDebugUnitTest --tests '*SnapshotCodec*'` → BUILD SUCCESSFUL

**Steps:**
- [ ] **Step 1:** Failing round-trip test. **Step 2:** Implement export/import next to the conversation/message code. **Step 3:** PASS; `oc -am "backup: pins (D161)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 8: Docs, acceptance, release build, handover, merge

**Goal:** Docs record D161, everything green, the signed APK and news handed over without stopping; merge after "merge".

**Files:**
- Modify: `docs-m15/00-decisions.md` (D161), `02-protocol.md` (Content.pin, PinMessage rules), `07-android-architecture.md` (pins), `09-roadmap.md` (M15 row), `10-otter-design-guidelines.md` (strip, dialogs)
- Modify: `otter-android-m15/CHANGELOG.md` (`## 0.18.0 (22) — <date> — M15 pinned messages`)
- Create: `otter-android-m15/docs/m15-manual-test.md`
- Create (main otter-server checkout, never delete anything in dist): `otter-server/dist/otter-app_0.18.0.apk`, `otter-server/dist/news/0.18.0.md`; `~/Documents/otter-private/releases/<date>-0.18.0.md`

**Acceptance Criteria:**
- [ ] Emulators (`m8_api34` + `m8_api30`, dev mesh in a scratch dir — never `otter-server/.dev-mesh`, never the owner's account): A pins a text for both → B sees the strip and the silent line, no notification; B unpins for everyone → A's strip goes; A pins «только у меня» → B sees nothing; group of 3 with a 0.17 app on one member (if feasible) → it shows nothing and nothing breaks; 11 pins → oldest dropped on both.
- [ ] App `$G test lintDebug assembleDebug` → BUILD SUCCESSFUL; server `nice -n 15 go test -p 4 -count=1 ./...` ok; `scripts/secrets-check.sh` ok in all three repos.
- [ ] APK + news + log handed over (Step 4) without asking; owner said "merge" before Step 6.

**Verify:** the commands above.

**Steps:**
- [ ] **Step 1:** Emulator run; record in `docs/m15-manual-test.md` with the owner phone rows (Step 5). No Gradle while emulators run.
- [ ] **Step 2:** Docs edits; commits in docs-m15 and otter-android-m15; mark tasks completed in `docs-m15/superpowers/plans/2026-11-30-m15-pinned-messages.md.tasks.json`.
- [ ] **Step 3:** Checks one after another; push branches for safety (secrets-check first).
- [ ] **Step 4: Build the release — do NOT stop to ask:**

```bash
cd ~/Documents/Projects/OttterMSG/otter-android-m15 && ln -s ../otter-android/release.jks release.jks && \
  JAVA_HOME=~/.gradle/jdks/eclipse_adoptium-21-amd64-linux.2 nice -n 15 ./gradlew --max-workers=4 \
  -PotterKeystore=../otter-android/keystore.properties assembleRelease; rm release.jks
cp app/build/outputs/apk/release/app-release.apk ../otter-server/dist/otter-app_0.18.0.apk
sha256sum ../otter-server/dist/otter-app_0.18.0.apk
apksigner verify --print-certs ../otter-server/dist/otter-app_0.18.0.apk | grep -m1 SHA-256   # must match the release cert (bb8b806c…)
```
  If the keystore asks for a passphrase that is not in `keystore.properties`, stop and give the owner the exact
  command. Server binaries are not rebuilt (proto copy only; nodes stay 0.13.0). News `otter-server/dist/news/0.18.0.md`
  (`## ru` / `## en`): «Сообщения можно закреплять — у себя или у всех в чате: долгое нажатие на сообщение →
  «Закрепить». Закреплённые видны над перепиской.» Release log in `~/Documents/otter-private/releases/`. **Hand
  over**: full paths of the APK and news, sha256, and the Step 5 commands.
- [ ] **Step 5: Owner rollout and phone test** (owner runs; never ssh yourself):

```bash
cd ~/Documents/Projects/OttterMSG/otter-server
deploy/release-apk.sh 0.18.0 dist/otter-app_0.18.0.apk
```
  Phone rows: (1) pin for both in a 1:1 chat; the other phone shows the strip and a grey line, no sound. (2) Pin only for
  me; the other sees nothing. (3) Group: someone else unpins for everyone. (4) Hide a shared pin «только у меня». (5)
  Strip tap cycles and jumps; list screen unpins. (6) Pin in «Новости Выдры». (7) Restore a backup on a spare phone:
  pins are back.
- [ ] **Step 6: Merge only after the owner says "merge":**

```bash
cd ~/Documents/Projects/OttterMSG
for r in otter-server otter-android docs; do
  git -C $r fetch origin && git -C $r worktree add ../$r-merge origin/main --detach
  (cd $r-merge && git merge --no-ff --no-commit m15-pins && oc -m "Merge M15: pinned messages (app 0.18.0)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && scripts/secrets-check.sh && git push origin HEAD:main)
  git -C $r worktree remove ../$r-merge
done
for r in otter-server otter-android docs; do git -C $r worktree remove ../$r-m15 && git -C $r branch -d m15-pins; done
for r in otter-server otter-android docs; do git -C $r pull --ff-only; done
(cd otter-desktop && nice -n 15 ./gradlew --max-workers=4 compileKotlin)   # the desktop engine still builds
# refresh the code-size and development-time stats in OVERVIEW.md (owner 2026-11-30: after every merge)
(cd docs && scripts/overview-stats.py && git add OVERVIEW.md && { git diff --cached --quiet || oc -m "OVERVIEW: stats after the M15 merge" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; } && scripts/secrets-check.sh && git push)
```
