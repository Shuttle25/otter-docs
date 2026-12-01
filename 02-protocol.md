# 02 — Protocol

All wire structures are **Protocol Buffers** (shared `.proto` files in `proto/`, generated
for Go and Kotlin/Java-lite). All signatures are **Ed25519** over the canonical serialized
`body` bytes of a record (signature is *outside* the signed bytes); since M9.3 the signed message is bound to the
network (signature v2, §2 "Signature format").

## 1. Identities

### User
Generated on the phone at registration from a 256-bit **seed** (shown as 24 BIP-39 words):

| Key | Derivation | Purpose |
|-----|------------|---------|
| Account key (Ed25519) | `HKDF(seed, "otter/account/v1")` | Signs all records; verified by nodes and clients |
| Identity key (Curve25519, libsignal) | `HKDF(seed, "otter/identity/v1")` | Signal protocol identity; safety numbers |
| Backup key, auth secret | from **password**, see [04](04-security.md) | Encrypts/authorizes history backup |

* `user_id = SHA-256(account_pub)[0:16]` — displayed as base32 (26 chars).
* The directory entry binds both keys: signed by the account key **and** contains an
  XEdDSA signature by the identity key over the account public key. Clients verify both;
  nodes verify the Ed25519 one.
* `device_id = 1` in V1. Every address is `(user_id, device_id)` from day one so
  multi-device can be added later without protocol changes.

### Node
Each node has an Ed25519 **node key** (`node_id = SHA-256(node_pub)[0:16]`), listed in the
manifest. Used for node↔node authentication and to sign node-originated records
(e.g. "delivered to mailbox" receipts used only for diagnostics).

### Network
One Ed25519 **network admin key**, held offline by `otter-admin`. Signs the manifest,
user revocations, invite rights and re-keys (M9.3, D111). Its public key is the network's root of trust and is embedded in every invite.

## 2. Records

Everything nodes store and replicate is a `Record`:

```proto
message Record {
  bytes  body      = 1;  // serialized RecordBody
  bytes  signature = 2;  // Ed25519 by body.author key, v1 or v2 (M9.3, D109)
}

message RecordBody {
  bytes   id         = 1; // 16 random bytes chosen by author (dedup key)
  uint32  type       = 2; // see table
  bytes   author     = 3; // user_id, node_id or "network"
  int64   created_ms = 4; // author's clock (informational, used for tie-breaks)
  int64   expires_ms = 5; // 0 = no expiry
  bytes   payload    = 6; // type-specific message
}
```

| Type | Author | Payload | Notes |
|------|--------|---------|-------|
| `DIRECTORY_ENTRY` | user | user_id, username, display_name, account_pub, identity_pub, identity_sig, version, can_invite (ignored since M9.2, D101), registered_ms, invite_record (10), invite_proof (11), listed (12, M9.5: «Показывать меня в каталоге сети», signed by the account, default off, D136) | Latest `version` wins; `registered_ms`, `invite_record` and `invite_proof` = first registration, copied into later versions (D40, D100); a new account is admitted only with a valid invite chain or as a founding member, and its username rank is fixed then (D103) |
| `PREKEYS` | user | signed prekey, Kyber last-resort prekey, list of one-time EC + Kyber prekeys **each tagged with an owning node_id**, `installed_ms` (M6, D52; 0 before) | See §5. A newer `installed_ms` raises the device's install on the node like a newer `INSTALL`; 0.9.0+ phones decide "replaced" only from `INSTALL` (D89). ≤ 200 unconsumed one-time keys per (user, device, owner node); superseded records compacted (M9.2, D107). The signed and Kyber prekeys come from the record with the newest `created_ms` (tie: larger record key); an older one only adds its one-time keys (server 0.14.0, D163) |
| `INVITE` | user (or network) | invite_id = SHA-256(secret), expires, `redeem_pub` (M9.2, D100) | Lifetime `created_ms` → `expires_ms` ≤ 30 days; ≤ 50 unexpired per author, ranked by (created_ms, record key) (a local 51st → `QUOTA`); deleted 1 day after expiry (M9.2, D107) |
| `INVITE_USED` | user (new) | invite_id, new user_id | |
| `ENVELOPE` | user | see §3 | Encrypted message |
| `ACK` | user (recipient) | list of envelope ids | Deletes envelopes everywhere |
| `PREKEY_CONSUMED` | node | user_id, key ids | Bookkeeping |
| `PUSH_TOKEN` (type 8) | user | `PushToken{device_id (= 1), kind (FCM = 1), token (1–4096 bytes UTF-8), messages_off (4), withdrawn (5)}`. `messages_off`: notifications off on the phone, wake it for calls only. `withdrawn`: Google wake-ups off, `token` empty and `messages_off` false (server 0.9.0, D94) | Newest `created_ms` per (user, device) wins, ties by record key (M5, D60); only the newest record per author is kept, an older one is deleted on arrival (M9.2, D107). A withdrawn record erases the token but keeps the row (`created_ms`, `record_key`), so an older token record replicated later loses (D94). A 0.8.x node refuses withdrawn records as invalid |
| `BLOB_META` | user | size, chunk_size (262144), chunk_sha256[] (one per chunk), readers[] (1–100 user ids, not the author); body `expires_ms` ≤ created + 31 d | The record key (author‖id) is the blob key (D44); chunks replicate separately |
| `BLOB_FETCHED` | user (reader) | blob_key | After a verified download; all readers → the blob is deleted everywhere (D45) |
| `BACKUP_META` (type 10) | user | `BackupMeta{version, salt (16 B), kdf_m_kib (19456–262144), kdf_t (1–10), kdf_p (1–4), auth_verifier (32 B) = SHA-256(auth_secret), blob_key (32 B, starts with the author id), size}` | Latest `version` wins (D50); accepted only when its blob is a persistent blob of the author already on the node; see [04](04-security.md). **`version 0` = decoy** (C20, D90): `size 0`, `blob_key = author ‖ 16 zero bytes`, no blob, the creating app's profile numbers (P1 before app 0.20.0, P2 from 0.20.0; nodes from 0.14.0 answer every decoy with P2, D168), random salt and verifier; loses to any real version and never replaces one; `backup.fetch` never opens it |
| `INSTALL` (type 17) | user | `Install{registration_id (1–16380), installed_ms (0 … node time + 10 min)}`; no expiry | Newest (installed_ms, registration_id) per user wins, the loser is deleted; a newer one deletes the device's prekeys like a newer `PREKEYS` (D52). Returned in `LoginResponse.install`. The only thing a phone believes about "another phone replaced me" (M9.1, C14, D89) |
| `ANNOUNCEMENT` (type 15) | news key (`ID16(news pub)`) | `Announcement{text_ru, text_en, update?: AppUpdate{version_name, version_code, sha256, size}}`; texts ≤ 4000 runes, one non-blank | Valid only while the key is in the current manifest's `news_keys`; kept forever; not E2E encrypted (M6.5, D64–D66) |
| `ANNOUNCEMENT_DELETED` (type 16) | news key | `AnnouncementDeleted{target}` (record key of the announcement) | Kept forever; wins over an announcement that arrives later (D66) |
| `MANIFEST` | network | see [05](05-transport.md) | Highest version wins |
| `REVOCATION` | network | user_id, reason | Applied on accept and replication: no login/submit/invite/blob/TURN, sessions closed, mailbox/prekeys/push dropped; permanent, earliest `created_ms` kept (D99). Reason `rekey` = step 1 of a lost-phone re-key: phones keep the member in groups (keys rotated) up to 14 days waiting for the `REKEY` (D112) |
| `REKEY` (type 18, M9.3) | network | `Rekey{old_user_id, new_user_id}` (16 bytes each, distinct); no expiry | Revokes `old` like a `REVOCATION` (reason `rekey`); of several REKEYs of one `old` the later `created_ms` wins, ties → lower record key; the winner's `new` is admitted without an invite chain, never disabled as a duplicate, inherits `min(own, old's)` clash rank and takes over the username; returned by `directory.sync` / `directory.list`; phones move the direct chat to `new` (D111, D112) |
| `INVITE_RIGHTS` | network | user_id, can_invite, version | Highest version wins, ties → false; overrides the default rights (every non-revoked member may invite, D101) |

**Record key** (dedup/storage key everywhere, incl. "record_id" in [03](03-mesh-replication.md)
and [06](06-node-architecture.md)) = `author (16 bytes) || id (16 bytes)`. Scoping ids by author
prevents another user from pre-empting someone else's record by publishing a record with the
same id first.

Nodes reject any record whose signature or author binding doesn't verify, whose
`author` is revoked, or which violates quotas.

### Signature format (M9.3, D109, D110)

* **v1** (until the cut-over): Ed25519 over the `body` bytes.
* **v2**: Ed25519 over `"otter-v2\x00" ‖ network_id(16) ‖ body`, `network_id = ID16(network_pub)` (first 16 bytes of
  SHA-256; Go `records.MessageV2`, Kotlin `RecordCodec` with `SigContext`). The NUL keeps the prefix from being the
  start of a valid protobuf body. `Record` has no version field.
* **Verification** (nodes, phones from 0.10.0, `otter-admin`): try v2; else accept v1 only if
  `Manifest.sig_v1_until_ms == 0` or the record's signed `created_ms < sig_v1_until_ms` (the current manifest's value).
* **Signing**: v1 while the newest manifest has `sig_v1_until_ms == 0`; v2 once it is set. The admin sets it once with
  `otter-admin manifest sign --sig-v1-until <RFC 3339>` (publish time + 48 h) after every node and phone runs 0.10.0;
  from then on the admin signs manifests, network records, bootstrap invites and announcements v2.
* Shared vectors: `manifest_v2_record_hex`, `directory_entry_v2_record_hex` (`testdata/vectors/v1.json`).

### Wire details fixed in M1 (source of truth: `otter-server/proto/otter/v1/*.proto`)

* `ACK.envelope_ids` are **record keys** (`author‖id`, 32 bytes) of ENVELOPE records; `ACK.device_id`
  names the acknowledging device. An ACK only removes the author's own mailbox entries.
* `INVITE` may be authored by the **network key** (bootstrap invite for the first member) or by a
  member with invite rights (every member by default, D101).
* Endpoint kind `WS_PLAIN` = unencrypted WebSocket for local development only; release builds refuse it.
* Login signature: Ed25519(account key, `"otter-auth-v1" ‖ node_id(16) ‖ nonce(32) ‖ ts_ms(8, big-endian)`),
  `|now − ts| ≤ 5 min`.
* Invite link: `otter://join/` + base64url(no padding) of `InviteBundle{network_pub, manifest record,
  secret, inviter user_id / account_pub / identity_pub / name}` (inviter fields empty for bootstrap).
* libsignal identity key: private = `HKDF-SHA256(seed, salt=∅, info="otter/identity/v1", 32)`;
  public = `0x05 ‖ X25519(private, basepoint)`. Signal address = (hex(user_id), device_id).
* `PREKEYS` replaces the signed and Kyber last-resort prekeys when present and **adds** one-time EC
  prekeys (each with `owner_node`). One-time Kyber prekeys are not used in V1.

## 3. Envelopes (messages)

```proto
message Envelope {
  enum Kind { KIND_UNSPECIFIED = 0; SIGNAL = 1; PREKEY_SIGNAL = 2; SENDER_KEY = 3; }
  bytes  sender_user    = 1;
  uint32 sender_device  = 2;
  repeated Recipient recipients = 3; // 1 for direct, N for group fan-out (max 100)
  Kind   kind           = 4;
  bool   urgent         = 5; // drives push (false for receipts)
  bytes  shared_content = 6; // SENDER_KEY only: one ciphertext for all recipients
}
message Recipient { bytes user = 1; uint32 device = 2; bytes content = 3; /* 1:1 ciphertext */ }
```

* **1:1** (`SIGNAL`/`PREKEY_SIGNAL`): `shared_content` empty, every recipient has `content` (Double Ratchet).
* **Group** (`SENDER_KEY`): `shared_content` = the Sender-Key ciphertext, once; every recipient's `content` is empty.
  Nodes enforce both shapes (`ErrBadPayload` otherwise), fan the record out into each recipient's mailbox and delete it
  after the last recipient's ACK. Sender-key distribution messages travel as normal 1:1 envelopes.
* Envelope id (in `RecordBody.id`) is the **dedup key on clients too**: a client keeps
  seen ids for 30 days because it may receive the same envelope from two nodes during
  a fail-over.
* Nodes see sender, recipients, size, time. Content (incl. message type: text, image,
  receipt, group change) is hidden inside the ciphertext.

### Decrypted content (client-only)

```proto
message Content {
  oneof body {
    DataMessage           data         = 1; // text (+ group context) + attachments (one photo in V1); quotes later
    ReceiptMessage        receipt      = 2; // DELIVERED | READ, list of message ids
    GroupUpdate           group_update = 3; // signed group state (M3)
    SenderKeyDistribution sender_key   = 4; // a member's sender key for one group (M3)
    SessionReset          session_reset = 5; // M6, D53: "I was restored, start a new session" (empty)
    CallMessage           call         = 6; // M8, D78: 1:1 call signaling
    LocationUpdate        location_update = 7; // M11, D140: a position of a live share (never shown as a message)
    PinMessage            pin          = 8; // M15, D161: pin/unpin a message for everyone in the chat
    ProfileUpdate         profile      = 9; // M16, D162: the sender's profile photo
    // Profiles travel in the directory, not in E2E content (D14/D39).
  }
  int64 sent_ms = 10;
}
message DataMessage { bytes message_id = 1; string text = 2; GroupContext group = 3;
                      repeated Attachment attachments = 4; Location location = 5; /* M11 */
                      FileShare file = 6; /* M13 */ }
message GroupContext { bytes group_id = 1; }
```

**Location (M11, D140; app 0.13.0).** Degrees × 1e7:

```proto
message Location {             // in DataMessage.location: a pin or the start of a live share
  sint32 lat_e7 = 1; sint32 lon_e7 = 2; uint32 accuracy_m = 3;
  uint32 live_period_s = 4;    // 0 = pin; 900, 1800, 3600, 28800; 4294967295 = until stopped
}
message LocationUpdate {       // Content.location_update
  bytes message_id = 1;        // the DataMessage that started the share
  GroupContext group = 2;      // set in groups (SENDER_KEY envelope)
  sint32 lat_e7 = 3; sint32 lon_e7 = 4; uint32 accuracy_m = 5;
  uint32 heading_deg = 6; uint32 speed_cms = 7;
  int64 fix_ms = 8;            // time of the fix, sender clock
  bool stopped = 9;
}
```

* A **pin or live start** is an ordinary `DataMessage` (1:1, or `SENDER_KEY` in groups): urgent, with receipts. Its
  `text` is a fallback for apps before 0.13.0: `📍 Местоположение: 55.75580, 37.61730` and a second line
  `geo:55.75580,37.61730` (5 decimals). 0.13 apps never show it. A start with any other period is shown as a pin;
  coordinates out of range (|lat| > 90°, |lon| > 180°) make it plain text.
* **Updates** (`stopped = false`) are 1:1 or `SENDER_KEY` envelopes, **never urgent**, no receipts, never a message row,
  record `expires_ms = created + 300 000`. Cadence: moved ≥ 30 m and ≥ 30 s since the last send, or every 5 min.
* The **stop** (`stopped = true`, last position) expires at the live end, or `now + 7 days` for an open-ended share, so
  offline members still learn it. After reboot or process death the sender's app sends it on its next start.
* **Receiver**: the share is live until `min(sent_ms, received_ms) + live_period_s` by the receiver's clock (open-ended:
  until the stop). An update moves it only if its verified sender authored the start, through the same chat or group
  (in groups a current member; a stop counts also from a former member), the share is live and not stopped, and
  `fix_ms` is newer than the stored fix. Anything else, including an update for an unknown share, is acked and dropped.

**File (M13, D147; app 0.15.0).** One file per message, in 1–11 blob parts:

```proto
message FileShare {            // in DataMessage.file
  string name = 1;             // display name; the receiver sanitizes it
  string mime = 2;             // a hint only; the receiver rewrites it from the sanitized name
  uint64 size = 3;             // plaintext bytes, 1 .. 1073741824
  repeated Attachment parts = 4;  // in order; part i holds plaintext [i × 99 MiB, min(size, (i+1) × 99 MiB))
  bytes thumbnail = 5;         // images only: JPEG, long edge 64 px, ≤ 4 KiB
  uint32 width = 6; uint32 height = 7;
  string caption = 8;
  bool original_photo = 9;     // sent with «Без сжатия»
}
```

* **Parts rule**: `parts == ceil(size / 99 MiB)` (1–11), each part is an `Attachment{blob_key, key, digest, size}`
  like a photo (own random 32-byte key, Tink AES-256-GCM-HKDF streaming with 1 MiB segments, aad = blob key) and its
  `size` must equal the **exact** ciphertext size of its plaintext slice (≤ 100 MiB). The 99 MiB slice and the Tink
  parameters are protocol constants: changing either breaks older receivers.
* **Fallback text**: `text` = «📎 Файл: {name} ({size}) — обновите Otter, чтобы открыть», the caption on the next
  line. Apps before 0.15.0 ignore `file` and show only this text; 0.15+ hides `text` when `file` is set and shows
  `FileShare.caption`.
* **Receiver**: a share that breaks the size, part count, part size or 32-byte key/digest rules shows «Не удалось
  прочитать файл» and nothing is downloaded. Otherwise the name is sanitized (separators, control, bidi, zero-width
  and format characters, leading/trailing dots removed; 120 characters keeping the extension; empty → «файл»),
  `mime` is replaced by the type of the sanitized extension, width/height above 20 000 become 0, a thumbnail is kept
  only if it is a JPEG ≤ 4 KiB, ≤ 256 px a side, that decodes; fields the app does not know are not stored. Icons,
  «Открыть в…» and the risky-file warning come from the sanitized extension, never from `mime`.

**Call signaling (M8, D78).** `CallMessage{call_id (16 random bytes, chosen by the caller), oneof kind {offer
CallOffer{sdp, restart, video = 3 (M10), add_video = 4 (M10)}, answer CallAnswer{sdp, video = 2 (M10)}, candidates IceCandidates{repeated IceCandidate{sdp_mid,
sdp_mline_index, candidate}}, hangup CallHangup{reason NORMAL|BUSY|DECLINED|TIMEOUT|FAILED},
media CallMedia{camera_on, paused} = 6 (M10)}}`. Sent 1:1 as an
ordinary Signal-encrypted envelope, **urgent** for offers only (since 0.9.1, D108; add-video offers are not, M10), record `expires_ms = created + 120 000` (nodes stop delivering and
purge it after that). Only the first offer gets a receipt: DELIVERED with message id = `call_id` (the caller shows
«Звонит…»). The SDP carries the DTLS fingerprints, so nodes and TURN relays cannot intercept the media. Apps
before 0.8.0 ignore the `call` case (they ack it, show nothing, but may create an empty direct chat).

**Camera state (M10, D125).** `CallMessage.media = 6` → `CallMedia{camera_on, paused}`, sent by each phone whenever its
camera state changes: tap on/off, the weak-link pause (`paused = true`) and its end, the call screen hidden
(`camera_on = false`) and shown again. Same Signal-encrypted 1:1 envelope and 2-minute record expiry as the other call
messages but **not urgent** (it must not use the per-sender call-wake budget, M9 Task 46; the peer is connected
because of the call). Apps before 0.12.0 ignore `media` (unknown oneof case).

**Adding video (M10, D125, amendment A).** A 0.11 app crashes natively on an offer that contains a video section, so
the **first offer is always audio-only**. Every offer and answer from 0.12+ sets `video = true` ("my app can do
video"); old apps leave it false and ignore it. Only the caller adds video: after the first answer, if
`answer.video`, it adds a track-less `sendrecv` video transceiver and sends one re-offer `CallOffer{add_video = true,
video = true}` (same `call_id`); the callee answers it with `CallAnswer{video = true}`. The peer can do video when the
negotiated video section is `sendrecv`. An answer or first offer with `video = false`, or no answer to the add-video
offer within 10 s on the caller (no add-video offer within 20 s on the callee), means "the peer cannot do video" for
this call. One negotiation at a time: an ICE restart waits for a pending add-video exchange and vice versa. Offers
stay urgent (first and ICE-restart offers), but add-video offers, answers and `CallMedia` are not; only the first
offer gets the DELIVERED receipt. After that, video starts and stops without a new offer (`setTrack`).

### Groups (M3)

Groups are **client-side state**; nodes only fan out envelopes and never see names or membership.

```proto
message GroupState {
  bytes group_id = 1;          // 16 random bytes
  string name = 2;             // 1–64 chars, trimmed
  repeated bytes members = 3;  // user ids, unique, ≤ 100
  repeated bytes admins = 4;   // ⊆ members, non-empty while members is non-empty
  uint64 version = 5;          // 1 at creation, +1 per change
  bool family = 6;             // D34, immutable
  bytes created_by = 7;        // immutable
  int64 created_ms = 8;        // immutable
}
message SignedGroupState { bytes state = 1; bytes signer = 2; bytes signature = 3; }
message GroupUpdate { SignedGroupState state = 1; }
message SenderKeyDistribution { bytes group_id = 1; bytes distribution_id = 2; bytes message = 3; }
```

* **Signing:** `signature = Ed25519(signer's account key, "otter-group-v1" ‖ state)`; `signer` must equal
  `id16(account key)`. An unknown signer is fetched once with `directory.get` (M9.5; before: one directory sync); still unknown → the update is parked.
* **Distribution:** every change is sent 1:1 (`GroupUpdate`, urgent) to every member of the new state **and** every
  member the change removed. The author applies it locally first through the same rules (works offline).
* **Acceptance rules** (`GroupRules`, pure; D33, D36, D37), after structural checks (sizes, uniqueness, admins ⊆ members,
  immutable fields unchanged):
  * no local state: version 1 is accepted only if signed by `created_by`, who is an admin; a later version is accepted
    if signed by an admin **of that state** (trust on first use: members added later never see version 1); otherwise parked.
  * `version = current + 1`: accepted if the signer is a current admin, or if it is a **self-leave** (only the signer
    removed from members and admins, name unchanged); parked if the signer is not a current member; else rejected.
  * `version > current + 1`: accepted if signed by a current admin, else parked.
  * same version, different bytes: both must be valid successors of the previous state; the lower signer `user_id`
    wins, then the lower SHA-256 of the state bytes; the loser is rejected (all clients converge).
  * lower version: rejected.
  * Parked updates are retried after every accepted update of that group; they expire after 30 days.
* **System events** (created, added, removed, left, renamed, admin granted/revoked, you were removed, undecryptable) are
  stored per accepted change as local messages with an encoded `GroupEvent` and rendered by the UI.
* **Sender keys:** each member has one sender key per group and `distribution_id` (UUID). Before its first group message
  (and whenever a member lacks it) the sender sends its `SenderKeyDistribution` 1:1 to every current member without it,
  right ahead of the message. **Rotation:** an accepted state that removes anyone (removed or left) makes every member
  drop its distribution id; its next message uses a fresh one shared only with the remaining members, so removed
  members cannot read later messages. New members get the key at its current position (D35: no history).
* **Group message:** `Content{data{message_id, text, group{group_id}}}` encrypted once → one `SENDER_KEY` envelope to the
  recipient set frozen at send time minus anyone no longer a member. Accepted by a receiver only if the sender and the
  receiver are members in the receiver's state.
* **Pending group messages:** a message that cannot be decrypted yet (sender key missing) or not placed yet (group unknown,
  sender not yet a member in our state) is kept locally — the node copy is acked — and retried after a sender-key
  distribution or an accepted state; after 7 days it becomes an "undecryptable" system event. Placed messages are
  stored decrypted-pending, because a sender key decrypts each message only once.
* Limit: 100 members.
* **Receipts in groups** (D23): receipts stay 1:1 to the sender. The recipient set is frozen when the message is sent (all
  members except the sender); a receipt counts only if its author is in that set. Aggregate status = DELIVERED when
  every recipient delivered, READ when every recipient read; per-recipient detail in "Сведения о сообщении". READ
  receipts are sent per author (one receipt message per sender).

### Invite rights (D19, revised by D101 in M9.2)
`DIRECTORY_ENTRY.can_invite` is ignored from M9.2 on (it is self-signed). By default every non-revoked member may
invite. A network-signed `INVITE_RIGHTS{user_id, can_invite, version}` record withdraws or restores one member's right
(highest version wins, equal versions → "no"); nodes reject `INVITE` records from users without the right.
Rights and revocation are judged as of the invite's signed `created_ms` (backdating by an inviter is bounded by the
30-day invite lifetime; the admin revokes such accounts by hand). Group admin roles have no effect on network invites.

## 4. Client ↔ node API

Transport: one WebSocket per connection (over WSS or tunnelled via REALITY, see [05](05-transport.md)),
binary frames:

```proto
message Frame {
  oneof kind { Request req = 1; Response resp = 2; Event event = 3; }
}
message Request  { uint64 id = 1; string method = 2; bytes body = 3; }
message Response { uint64 id = 1; uint32 status = 2; bytes body = 3; }
message Event    { string type = 1; bytes body = 2; } // server → client push on the socket
```

### Authentication
1. On connect node sends `Event{hello}`: node_id, nonce, manifest version.
2. Client: `auth.login{user_id, device_id, ts, sig(account_key, "otter-auth|"+node_id+nonce+ts)}`.
   `LoginRequest` also carries `app_version` (5, the app's versionCode) and `client` (6, `ClientKind`: `PHONE = 1`,
   `DESKTOP = 2`) from app 0.20.0 (M17, D165). They are unsigned and information only: the node keeps the last pair
   per account and reports only counts (`apps=` in `status --line`). An older app sends neither (version `?`,
   client = phone); an older node ignores them.
3. Unauthenticated methods allowed: `register`, `manifest.get`, `backup.auth`, `backup.fetch` (and the admin's
   `manifest.publish`, `news.publish`, `network.publish`, `admin.users`, `admin.first_seen`, each checked by its own
   signature).
   `auth.login` answers `LoginResponse{registration_id, installed_ms, install}` (M6, D52; an older node sends an empty
   body = zeros). `install` (field 3, server 0.9.0+) is the newest account-signed `INSTALL` record the node holds for the
   account. 0.9.0+ phones use only the signed `install` (checked with their own account key); the unsigned
   `registration_id`/`installed_ms` are kept for 0.8.x phones and ignored (logged) by 0.9.0 (D89).
   `server_version` (field 4, server 0.11.0, D139) is the node's release, e.g. `0.11.0`; only a logged-in member sees
   it (`hello` carries no version), and it is information only (a node can lie). Empty from an older node.

### Methods

| Method | Purpose |
|--------|---------|
| `register` | DIRECTORY_ENTRY (with `invite_record` + `invite_proof`, M9.2; `invite_secret`, field 1, stays empty: the secret never leaves the phone) + INVITE_USED + PREKEYS → creates account; broken chain → `INVALID`, invite already redeemed here or expired → `CONFLICT`, inviter not replicated here yet → `RETRY_LATER` (D100, D102); a `PREKEYS` dated more than 5 min ahead of the node → `INVALID` (server 0.14.0, D163) |
| `auth.login` | see above |
| `manifest.get` | latest signed manifest |
| `directory.sync` | logged in. The caller's **visible set** (M9.5, D135; before 0.11.0 every entry): own entry, entries with signed `listed`, the direct inviter(s) and invitees (across re-keys), the invite ancestry, rival redemptions and older accounts of all of these; then every `REVOCATION` and `INVITE_RIGHTS` (M9.2, D99) and the winning `REKEY` of every replaced account (M9.3, D111), so phones verify them with the network key. Kept for apps up to 0.10.1 |
| `directory.list` → `RecordBatch` | logged in (M9.5, D135): the same set as `directory.sync`; used by app 0.11.0+. A node before 0.11.0 answers INVALID "unknown method" and the app falls back to `directory.sync` |
| `directory.get{user_ids}` → `RecordBatch` | logged in (M9.5, D137): the current entries of at most 256 known ids plus their ancestry; unknown ids are skipped; more than 256 → `INVALID`. Used for chat and group partners, unknown senders, group signers and members |
| `directory.lookup{username}` → `RecordBatch` | logged in (M9.5, D137): one exact username (`name` or `name#<8 hex>`, any case, optional `@`) → that entry plus its ancestry; no such account, a revoked one or a malformed name → `NOT_FOUND`; a plain name in a clash finds the winner only (D40, D103). 30 per account per hour and 200 per day, failed lookups included → `QUOTA`. The phone checks that the answer holds a signed entry with that username |
| `directory.update{record}` | newer version of the caller's own DIRECTORY_ENTRY (profile edit, D39): OK; UNAUTHORIZED (someone else's entry); INVALID (changed username, not a directory entry); CONFLICT (version not newer); RETRY_LATER (user not replicated here yet). Every session gets a `directory` event |
| `prekeys.upload` / `prekeys.fetch{user,device}` | Signal prekey bundles (`prekeys.upload` ≤ 20 per author per hour → `QUOTA`, M9.2 D107) |
| `msg.send{Record}` | submit ENVELOPE; response = stored (✓ "sent") |
| `msg.ack{ids}` | submit ACK record; refused (`UNAUTHORIZED`) from a replaced install (D56) |
| `invite.create{Record}` | publish INVITE; needs a 32-byte `redeem_pub` (`INVALID` otherwise), invite rights (`UNAUTHORIZED` when the admin withdrew them, D101), lifetime ≤ 30 days and ≤ 50 unexpired invites (`QUOTA`, D107) |
| `blob.create{record}` | author's signed `BLOB_META` (`persistent` = backup blob: no readers, `expires_ms` 0, at most 3 live per user, D50) → `BlobStatus{chunks, missing[]}`; idempotent; `QUOTA` over `max_blob`/`user_quota`; `NOT_FOUND` if it was deleted already |
| `blob.put{blob_key, index, data}` | author only; each chunk verified against its hash (`INVALID` otherwise); re-put is OK |
| `blob.get{blob_key, index}` → `BlobChunk{data}` | author or reader (`UNAUTHORIZED`); not yet replicated → `RETRY_LATER`; deleted → `NOT_FOUND`; a chunk missing here is fetched from a peer at once |
| `blob.ack{record}` | reader's `BLOB_FETCHED` |
| `backup.auth{username}` | **public.** On a node marked `no_backups` → `UNAVAILABLE` "restore through another node" (M9.3, D113). → `BackupAuthResponse{salt, kdf_m_kib, kdf_t, kdf_p}`. Members without a backup have a decoy `BACKUP_META` (C20, D90), answered like a backup. Unknown usernames get the node-local fake salt `HMAC-SHA256(SHA-256("otter/fake-salt/v1" ‖ node private key), username)[:16]` (D51; differs per node: reveals only non-membership) with the profile-2 numbers 131072/4/1 (server 0.14.0, D168; 65536/3/1 before); a decoy is answered with its stored salt and the same P2 numbers, whatever numbers it was published with. A real backup answers its own numbers. The phone treats the KDF numbers as a profile ID only (D86) |
| `backup.fetch{username, auth_secret}` | **public.** On a `no_backups` node → `UNAVAILABLE` before any attempt is counted (D113). → `BackupFetchResponse{backup_meta, blob_meta}` and a grant on this connection to `blob.get` that one blob (as its owner). Wrong secret, no backup or a decoy → `UNAUTHORIZED` (a decoy counts as a failure). Limits per node (M9.2, D105): 5 failures per (username, source) per hour; per username 10 and per source 30 failures per 24 h free, then a wait of 30 s doubling to 15 min after the last failure → `RETRY_LATER` "too many attempts, retry in Ns". Through a restore tunnel the source is per phone, under a 4× cap per relay (server 0.14.0, D166; below). A plain name shared after a clash → `CONFLICT` (use `name#tag`, D103) |
| `backup.publish{Record BACKUP_META}` | logged in; `INVALID` unless the blob is a persistent blob of the author already on this node (a decoy, `version 0`, has no blob, D90; a pre-0.9.0 node answers `INVALID` and the phone retries next session) |
| `install.publish{Record INSTALL}` | logged in (server 0.9.0, D89): the caller's account-signed `INSTALL` → `Empty`; the session that publishes a newer install is that install (D56). A pre-0.9.0 node answers INVALID "unknown method"; the phone retries after the next login |
| `push.register{Record PUSH_TOKEN}` | `RecordRequest` with the signed `PUSH_TOKEN` (M5, D60; ≤ 30 per author per hour → `QUOTA`, D107); the app sends it after login only when its push state changed (token, `messages_off`, `withdrawn`), and at once when a switch in «Уведомления» changes while online (D94). A pre-M5 node answers INVALID "unknown method" (harmless) |
| `news.publish{Record}` | **public**, like `manifest.publish`: an ANNOUNCEMENT or ANNOUNCEMENT_DELETED signed by a current news key; idempotent; `otter-admin announce` sends it to every node (D67) |
| `news.list` → `RecordBatch` | logged in: every stored ANNOUNCEMENT and ANNOUNCEMENT_DELETED, oldest first (D67) |
| `turn.credentials{}` → `TurnCredentials` | logged in (M8, D77): TURN-REST username/password for **this** node's relay, `ttl_s` 43200, `urls` (`turn:IP:3478?transport=udp`, `…?transport=tcp`, `turns:IP:5349?transport=tcp` only when the node's WSS has TLS); asked on every call (D79); TURN off → UNAVAILABLE (9); pre-M8 nodes → INVALID; a revoked account gets none, and TURN refuses its earlier credentials (M9.2, D108) |
| `push.status{user_id}` → `PushStatus{has_push}` | logged in (M8): true if this node holds a non-empty push token for (user, device 1); false for a withdrawn device (D94; `messages_off` still counts as push: calls ring); the caller warns that a phone without push may not ring |
| `apk.get{sha256, index}` → `ApkChunk{data, total_size}` | logged in: 1 MiB chunk of an APK imported with `otter-node apk import`; unknown hash / index past the end → NOT_FOUND (D68) |
| `tiles.get{z, x, y}` → `TileResponse{data}` | logged in (M11, D141; server 0.13.0): one vector map piece (Mapbox Vector Tile as the upstream served it, usually gzip, ≤ 1 MiB). `z ≤ 14` and `x, y < 2^z`, else `INVALID`; 600 per account per minute → `QUOTA`; not in the cache and not available from the node's upstream or its peers → `NOT_FOUND`; node without a tiles cache → `UNAVAILABLE`; the upstream busy, or the session's **4 tile slots** all taken (they run off the read loop, separately from `blob.get`) → `RETRY_LATER`. Error texts never contain the coordinates. A node before 0.13.0 → INVALID "unknown method" (the app shows the coordinates card) |
| `ping` | keep-alive / RTT measurement |

Events: `hello`, `envelopes` (mailbox delivery, a `RecordBatch` of at most 100 records and, from server 0.9.0, at most
768 KiB of records, always at least one; D93), `manifest` (newer version available),
`directory` (changes; `Empty`, sent to every logged-in session, D138: the phone re-reads its visible set and its partners by id), `prekeys_low`, `news` (`Empty`: an announcement was accepted or dropped → re-fetch `news.list`, D67).

Status codes (`enum Status` in `api.proto`): 0 OK, 1 RETRY_LATER, 2 UNAUTHORIZED, 3 INVALID (bad request, signature
or record), 4 NOT_FOUND, 5 CONFLICT (e.g. username taken), 6 REVOKED, 7 QUOTA, 8 INTERNAL, 9 UNAVAILABLE (feature
off on this node, e.g. TURN; M8).

Client receive limits (app 0.9.0, C17, D93): a frame ≤ 4 MiB; events received but not yet handled ≤ 16 MiB;
`blob.get` data exactly `min(256 KiB, size − offset)`; `apk.get` data exactly `min(1 MiB, size − offset)`, the APK
1 byte to 100 MiB as signed in `AppUpdate.size`. Over a maximum the phone drops the connection and tries another node.
The phone never negotiates WebSocket compression (`permessage-deflate`); nodes never offer it.
From app 0.20.0 (M17, D164) the frame limit is enforced **before** OkHttp reads a frame: a guard on every node
connection's decrypted input reads each frame header as it arrives and fails the connection (`limit: frame`) as soon
as a header, or a continuation of a fragmented message, goes over 4 MiB. After a final answer other than `101` it
passes at most 64 KiB more (`limit: http`). Node clients never reuse a connection.

## 5. Prekeys across nodes

libsignal sessions start with PQXDH using a prekey bundle (signed EC prekey, Kyber prekey,
optional one-time EC prekey). One-time keys must not be handed out twice.

* The client uploads one-time prekeys **partitioned by node**: each key carries an
  `owner_node`. A node hands out **only its own** keys and emits `PREKEY_CONSUMED`.
* When a node runs out of its own keys it hands out the bundle without a one-time EC key
  and with the **last-resort Kyber key** (allowed by libsignal; slightly weaker forward
  secrecy for that first message only) and raises `prekeys_low` to the client.
* Client keeps ~50 one-time keys per node; refills on `prekeys_low` or every login.
* **Signed prekey rotation (app 0.20.0, server 0.14.0, D163).** Before 0.20.0 the phone had one signed EC prekey and
  one Kyber last-resort prekey (id 1, made at registration or restore) and never rotated them. Now, at a sync more
  than 7 days after the last rotation, the phone makes a new EC signed prekey and a new Kyber prekey under one new
  id and publishes a `PREKEYS` record carrying only those two. It is written as done only after the node accepted
  it; a failed upload sends the same keys again next sync. Ids wrap from 0xFFFFFF to 2 (id 1 is never reused).
  Replaced keys stay on the phone 30 days, for messages already encrypted to them, then are deleted. Registration,
  restore and «Этот телефон снова главный» start again at id 1 and count 7 days from then.
* Node rule: the signed and Kyber prekeys of (user, device) come from the `PREKEYS` record with the newest
  `created_ms` (tie: the larger record key), not from the record that arrived last; an older record (a lagging peer)
  still adds its one-time keys. A replicated record dated more than 24 h ahead of the node's clock is kept and adds
  its one-time keys but never replaces the signed/Kyber prekeys.

## 6. Flows

### Join (invite)
```
Inviter app                          Any node                     New user app
  create secret s
  INVITE{id=H(s)} ─────────────────► store+replicate
  show QR: {manifest, s, inviter user_id, account_pub, identity_pub}
                                                         ◄─────── scan QR
                                                                 choose username, display name
                                                                 generate seed → 24 words (shown, confirmed)
                                                                 choose backup password
                                     ◄──── register{DIRECTORY_ENTRY + invite_record + invite_proof,
                                                    INVITE_USED, PREKEYS} (race nodes from manifest; s stays on the phone)
                                     check invite chain (M9.2), invite unused & unexpired, username free
                                     store, INVITE_USED, replicate ────►
                                     OK ─────────────────────────────►
                                                                 inviter marked "verified" (keys came via QR)
  sees new member, verified ◄──── (E2E hello message from new user)
```
* Invite expiry: 7 days, single use.
* Username collision across a partition (two nodes accept the same name concurrently):
  deterministic resolution — the lower rank (the invite's signed `created_ms`, D103), then lowest user_id keeps it; the
  other becomes `name#<8 hex>` on every node ([03](03-mesh-replication.md) "Merge rules").
* First user of a network: `otter-admin bootstrap-invite` creates an invite signed by the
  network key.

#### Invite chain (M9.2, D100–D103)
* **Redeem key.** From the link secret `s` (32 bytes) both sides derive a one-time Ed25519 key:
  seed = `HKDF-SHA256(s, salt=∅, info="otter/invite-redeem/v1", 32)` (Go `keys.InviteRedeemKey`, Kotlin
  `InviteKeys.redeemKey`; pinned by `invite_redeem_pub_hex` / `invite_proof_hex` in the shared vectors).
* **`Invite.redeem_pub`** (field 3) is that key's public half; `invite_id` stays `SHA-256(s)`.
* **`InviteBundle.invite`** (field 8): the link carries the inviter's full signed `INVITE` record. Links without it
  (made before M9.2) no longer work.
* **`DirectoryEntry.invite_record`** (field 10): that `INVITE` record (serialized), and
  **`DirectoryEntry.invite_proof`** (field 11): Ed25519 by the redeem key over
  `"otter-invite-redeem-v1" ‖ invite_id(32) ‖ user_id(16) ‖ account_pub(32)`. Both are copied into later versions of
  the entry (like `registered_ms`). The raw secret never leaves the inviter's and the invitee's phones.
* Every node and phone checks the chain of every account it does not know yet (registration and replication): the
  `INVITE` is signed by the network key or by a known member, the proof verifies with `redeem_pub`,
  `invite.created_ms ≤ registered_ms ≤ invite.expires_ms`, and the inviter was not revoked and had the right as of the
  invite's `created_ms`. No chain → `INVALID`; inviter not known yet → `RETRY_LATER`.
* **`Manifest.founding_members`** (field 8): user_ids admitted by the admin without an invite chain (the accounts that
  existed before M9.2). They need no `invite_record`.
* One `invite_id` redeemed by several accounts: the lowest `SHA-256(invite_proof)` (then `user_id`) stays, the others
  are disabled everywhere like a revoked account (reason `duplicate invite`, D102).
* Username clash rank = the `INVITE` record's `created_ms` (founding members: `registered_ms`), fixed at admission
  (D103). **`BackupAuthResponse.candidates`** (field 10): for a username that ever clashed, `backup.auth` answers the
  `name#<8 hex>` forms of every account sharing it and no salt; the phone retries with each.
* **`network.publish{Record}`** (`RecordRequest` → `Empty`, public): accepts network-signed `REVOCATION` and
  `INVITE_RIGHTS` (used by `otter-admin user revoke / invite-rights`), and since server 0.10.0 `REKEY` and an
  `INVITE` authored by the network key (`otter-admin user rekey`, D111). Idempotent.
* **`admin.users{AdminRequest}`** (→ `RecordBatch`, public): `AdminRequest{ts_ms, signature}`, Ed25519 by the network
  key over the admin auth message (node_id, hello nonce, ts_ms); answers the node's verified member list
  (`otter-admin user list`). It is not filtered by M9.5.
* **`admin.first_seen{AdminRequest}`** (→ `FirstSeenList{entries: FirstSeen{user_id, first_seen_ms}}`, public,
  server 0.14.0, D169): the same admin signature as `admin.users`; for every account, when this node first accepted
  its directory entry (the node's own clock; none for accounts from before 0.14.0). `otter-admin user list` asks
  every node and uses the earliest value for the backdated-invite flags.

#### Member privacy and network code (M9.5, D135–D139; server and app 0.11.0)
* **Who gets which entries:** `directory.sync` / `directory.list` return the caller's visible set, `directory.get`
  entries by id, `directory.lookup` one exact username (methods table above). Every answer also carries the invite
  ancestry the phone needs to verify the chains (D104). Replication between nodes is unchanged.
* **`DirectoryEntry.listed`** (field 12) is signed by the account, so a node cannot list a member who did not choose
  it; the phone shows only signed `listed`, related, chat and group contacts (D136).
* **Network code:** the first 8 bytes of `SHA-256("otter-network-code" ‖ network_pub)` as a big-endian integer,
  mod 10^15, zero-padded, grouped `ddddd ddddd ddddd` (Go `netcode.Code`, Kotlin `NetworkCode.of`; shared vector
  `testdata/vectors/network_code.json`).
* **Compatibility:** apps up to 0.10.1 get the filtered set from `directory.sync` (no transition period) and skip
  field 12 as an unknown field (the signature covers the body bytes). App 0.11.0 on a node before 0.11.0 falls back to
  `directory.sync` (it then gets every entry and still shows only its catalog); `directory.lookup` there →
  «Сервер устарел, попробуйте позже».

### Backup and restore (M6; D50–D56)
1. Backup: the phone gzips a `BackupSnapshot` (client-only, `backup.proto`), encrypts it with Tink streaming AEAD
   (aad = blob key), uploads it as a persistent blob (`blob.create` + `blob.put`), then publishes the signed
   `BACKUP_META` with `backup.publish`. Meta and blob replicate to every node; the previous version is deleted.
2. Restore: link of the network (manifest only) → `backup.auth{username}` → salt and KDF numbers, which must equal a
   client profile (16-byte salt; profile 1 = 65536 KiB / 3 / 1, profile 2 = 131072 KiB / 4 / 1 from app 0.20.0,
   D168), else stop with «Копия повреждена» before the
   password is used (D86) → Argon2id → `backup.fetch{username, auth_secret}` → meta and blob meta → `blob.get` on the
   granted connection → decrypt → verify `BACKUP_META`/`BLOB_META` signatures, blob key, salt and profile against the
   decrypted seed's account key; any failure → «Копия повреждена», nothing written (D87). Later backups continue at
   version `max(restored version, now ms)`. Words-only restore takes only a directory entry that passes the sync
   verification for the derived account key, highest `version` (D88). Password restore and «Добавить историю» talk
   only to nodes without `no_backups`: directly, or through a `no_backups` node's restore tunnel (below, D114).
3. After login the phone publishes its signed `INSTALL` (`install.publish`, D89), uploads fresh `PREKEYS` with the new
   `installed_ms` (D52), pulls the directory and sends `SessionReset` to every contact (D53). The old install is cut off
   (D56) and sees the newer `INSTALL` on its next login.

### Nodes without backups and the restore tunnel (M9.3, D113, D114)
* **`NodeInfo.no_backups`** (manifest field 7; `otter-admin node set-no-backups --label L [--off]`): the node keeps no
  backups at rest. It answers `backup.auth` / `backup.fetch` with `UNAVAILABLE`, receives no `BACKUP_META` or persistent
  `BLOB_META` from peers, and hands what phones upload to it to the other nodes (peer frames `PeerHoldsQuery` /
  `PeerHolds`, [03](03-mesh-replication.md) "Backup handoff"). From server 0.14.0 (M17, D167) it deletes a backup
  blob only after each required peer **proves** it can read it: peer frames 18/19
  `PeerProveQuery{req, record_key, nonce (32 bytes)}` → `PeerProve{req, digest | superseded_by}`, where
  `digest = SHA-256(nonce ‖ prover node id (16 bytes) ‖ blob ciphertext)` or `superseded_by` is the author's newer
  signed `BACKUP_META`; both empty = not held.
* **Restore tunnel**: a `no_backups` node serves `<wss path>/tunnel?to=<hex node id>` on its own WSS endpoint. The
  phone opens a WebSocket there (pinned to the relay as usual) and sends the bytes of a **second TLS connection to the
  target node** as binary messages (≤ 32 KiB each; the app sends 16 KiB); the target's TLS server terminates it with
  its normal WSS certificate, which the phone pins, and the usual client protocol runs inside. Answers: `404` unless
  the relay is `no_backups` and the target is another known manifest node without `no_backups`; `503` when the relay
  has no live peer session with the target; `429` past 4 tunnels per source (IPv4 address, IPv6 /64) or 32 per node. From server 0.14.0 (D166) the relay sends
  the phone's source in `PeerTunnelOpen.source` (2), and the target applies its per-source limits to
  `tunnel:<relay id>/<source>`, with `tunnel:<relay id>` as a 4× overall cap; without a valid source (older relay)
  it uses `tunnel:<relay id>` alone, as before.
  The node-to-node half is in [03](03-mesh-replication.md) "Restore tunnel".
* Candidates (`Endpoints.restoreCandidates`): the nodes without `no_backups` directly, then each of their pinned,
  non-CDN WSS endpoints through each `no_backups` node. A direct attempt that fails with a network error (e.g. a
  frozen link from inside Russia, D132) or `UNAVAILABLE` is retried once over the tunnels only.

### Send 1:1
1. If no session: `prekeys.fetch` → libsignal builds session (PQXDH).
2. Encrypt `Content` → ENVELOPE record (urgent=true) → `msg.send` to current node.
3. Node validates, stores in recipient mailbox, appends to oplog, responds OK → UI ✓.
4. Replicates to peers ([03](03-mesh-replication.md)); if the recipient has no session on it, the responsible
   push-capable node sends a constant FCM wake-up (D58, [06](06-node-architecture.md) "Push").
5. Recipient's node pushes `Event{envelopes}`; recipient decrypts, stores, sends `msg.ack`
   and an encrypted `DELIVERED` receipt (urgent=false) → sender UI ✓✓; on view → `READ`.
6. ACK replicates; all nodes delete the envelope.

### Send to group
Same, with Sender Key: if member lacks my current sender key → send `SenderKeyDist` 1:1
first; then one ENVELOPE with N recipients.

### Photo (M4; D44–D48)
1. The client re-encodes the photo (JPEG ≤ 2560 px, no metadata), encrypts it with a fresh 32-byte key
   (Tink AES-256-GCM-HKDF streaming, 1 MiB segments, aad = blob key) and signs a `BLOB_META` (readers = the peer,
   or the group's frozen recipients; expires in 30 days).
2. The message, its attachment and a **held** outbox row are stored together; `blob.create` returns the missing
   chunks, `blob.put` uploads them (4 in flight), then the envelope is released.
3. The message's `DataMessage` carries
   `Attachment{blob_key, key, digest (SHA-256 of the ciphertext), size, mime, width, height, thumbnail (≤ 4 KiB)}`;
   its text is the caption.
4. The receiver shows the thumbnail at once and downloads by policy (Wi-Fi / any / manual) with `blob.get` from its
   current node (which proxies from a peer if needed), checks size and digest, then sends `blob.ack` (`BLOB_FETCHED`).
5. Nodes delete the blob once every reader acked, or at expiry, and keep a tombstone (D45).

### Location and map pieces (M11; D140–D144; server and app 0.13.0)
1. Pin: 📎 → «Местоположение» → the phone sends a `DataMessage` with `location` (period 0) like a text (above).
2. Live share: the start is the same message with a period; `LiveLocationService` then queues `LocationUpdate`s in the
   outbox and wakes the send path for each one (no connection stays open, D142). A `stopped` update goes out on
   «Остановить», on the next app start after a reboot, and when the sharer leaves the group (queued and encrypted
   before the leave, so it still reaches the others). A timed share sends **no** stop at its end: every receiver ends
   it by its own clock (D140). A member removed from a group (or whose account was revoked or re-keyed) cannot send a
   stop: each phone ends that member's shares itself when it applies the removal or the revocation.
3. Map: the app's map asks `tiles.get` on its current node for each piece it draws. The node answers from its disk
   cache; on a miss a node with `[tiles] upstream` fetches the piece over HTTPS, a node without one asks its peers with
   `PeerTileGet` / `PeerTile` ([03](03-mesh-replication.md) "Map pieces"), and caches the answer. A peer never asks
   further peers. Nothing found → `NOT_FOUND`; the app then shows the coordinates card.
4. Compatibility: apps before 0.13.0 show the fallback text with the `geo:` line and ignore `location_update`
   (unknown oneof case, acked); a 0.13 app on a node before 0.13.0 gets no map pieces and shows coordinates cards.

### Profile photos (M16; D162; app 0.19.0, nodes unchanged)

```proto
message ProfileUpdate {     // Content.profile: not urgent, no receipts, never shown as a message, never creates a chat
  uint64 version = 1;       // sender's change time in ms; receivers keep only a larger version
  bytes avatar_jpeg = 2;    // JPEG, 64..640 px each side, <= 96 KiB; empty with removed = true
  bool removed = 3;         // photo deleted
  GroupContext group = 4;   // set when sent to a group (SENDER_KEY envelope)
}
```
1. Sent on change to every 1:1 peer that already has the chat with us and to every group I'm in (record expiry 30 days),
   and before my next `DataMessage` to any target that has an older version (`avatar_sent`; a group's entry resets
   when it gains a member, so new members get the photo with my next group message).
2. Receiver checks: the sender is a verified, non-revoked contact; 1:1 — we have a chat or share a group where both are
   members; group — I and the sender are current members. `version` > stored and ≤ now + 1 day; the JPEG header
   (SOF0/1/2) says 64..640 × 64..640 and the payload is ≤ 96 KiB; anything else is dropped. `removed` stores a
   tombstone. A revoked account's photo is deleted.
3. Compatibility: apps before 0.19.0 ignore `profile` (unknown oneof case, acked); nodes see an ordinary envelope
   (a 96 KiB photo fits `MaxEnvelopeContent`).

### Pinned messages (M15; D161; app 0.18.0, nodes unchanged)

```proto
message PinMessage {       // Content.pin: not urgent, no receipts, never shown as a message, never creates a chat
  bytes message_id = 1;    // the pinned message's DataMessage.message_id
  bytes author = 2;        // that message's sender user id
  bool pinned = 3;         // true = pin, false = unpin
  GroupContext group = 4;  // set in groups (SENDER_KEY envelope)
}
```
1. Sent like `LocationUpdate`: 1:1 as a Signal envelope to the peer, in a group through the group outbox (sender key).
2. Receiver checks: 1:1 — the chat with the sender exists, the target is in that chat, `author` is me or the sender;
   group — I and the sender are current members, the target is a message of that group's chat. A target not yet
   received becomes a pending pin (≤ 50 per chat, 7 days) applied when the message arrives. `sent_ms` is clamped to
   now + 5 min; an event not newer than the stored one for that message is ignored (an old pin can't undo a newer unpin).
3. At most 10 visible pins per chat; the order (`pinned_ms` desc, then message id) is the same on every phone, so all
   drop the same oldest pin without extra messages.
4. Compatibility: apps before 0.18.0 ignore `pin` (unknown oneof case, acked); nodes see an ordinary envelope.

### File (M13; D147–D148; app 0.15.0, nodes unchanged)
1. The sender cuts the file into 99 MiB slices and seals each into its own blob (key, digest, exact ciphertext size);
   each part gets a `BLOB_META` like a photo but with `expires_ms = created + 7 days`, readers = the peer or the group's
   frozen recipients. Before sending or sealing the phone needs size + 50 MB free (original photos 2× or 3× while
   being cleaned).
2. Message, parts and a **held** outbox row are stored together; parts upload as photos (`blob.create`, `blob.put`,
   resumable by 256 KiB chunk); the envelope is released only after **every** part is on the node (D48). `QUOTA` on
   any part → message FAILED, «Повторить» re-uploads with the same record ids.
3. The receiver stores the checked share (kind `FILE`) with one REMOTE attachment row per part and never downloads
   automatically. On «Скачать» it fetches every part with `blob.get`, checks size and digest per part and acks each
   with `blob.ack` (`BLOB_FETCHED`). Nodes delete a part when every reader acked it or after 7 days (D45).
4. Compatibility: apps before 0.15.0 show the fallback text and never fetch the parts (those expire after 7 days).
   Nodes see ordinary blobs and envelopes; the 100 MiB per-blob limit and the 2 GiB per-sender quota apply per part.
