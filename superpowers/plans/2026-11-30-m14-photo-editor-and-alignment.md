# M14 Photo editor and alignment pass — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers-extended-cc:subagent-driven-development (recommended) or superpowers-extended-cc:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Photos can be cropped, rotated and mirrored before sending, and the 25 alignment problems found by the
2026-11-30 audit are fixed and locked by tests.

**Architecture:** App-only. A pure `PhotoEdit` value plus `CropGeometry` (shared `core/data/src/main`, also compiled
for the desktop) describe the edit; the editor UI only changes that value; `AndroidPhotoPrep` applies it once to the
full-resolution file at send time (`BitmapRegionDecoder` → `Matrix` → JPEG). The alignment pass changes Compose layouts
only, each fix guarded by a bounds test and a Roborazzi screenshot.

**Tech Stack:** Kotlin, Jetpack Compose (Material 3), Hilt, Robolectric + Roborazzi, AndroidX ExifInterface.

**Spec:** `docs/superpowers/specs/2026-11-30-m14-photo-editor-and-alignment-design.md` (approved 2026-11-30).
**Mocks:** https://claude.ai/artifact/X7der39qRMQJPAgHSH5BPJ
**Versions:** app **0.17.0** (versionCode **21**; 0.16.0 (20) is the DSK1 engine split); server unchanged (0.13.0).
**Decisions:** **D159** (photo editor), **D160** (alignment rules). Last used: D158.
**Audit evidence:** before-screenshots in the scratchpad `align-audit/` folder of the planning session and the full set
in the throwaway worktree `otter-android-audit` (branch `align-audit`, never merged; delete it at the end, Task 10).

---

## Facts from the code (main 2026-11-30: android b2e8d78, docs dceeb22)

| Question | Answer | Source |
|---|---|---|
| Shared vs Android code in core:data | `src/main/kotlin` is shared with the desktop (`core:data-jvm`); Android-only code in `src/android/kotlin` | `core/data/build.gradle.kts:13-14` |
| Photo policy | `interface PhotoPrep { prepare(source, maxEdge = MAX_EDGE): Prepared; thumb(source) }`, `MAX_EDGE = 2560`, `QUALITY = 85`; phone impl `AndroidPhotoPrep` (EXIF rotation only, `Bitmap.compress`, no metadata). Desktop impl `otter-desktop/.../DesktopPhotoPrep.kt` must keep compiling → new method gets a default body | `core/data/src/main/.../media/PhotoPrep.kt`, `src/android/.../AndroidPhotoPrep.kt` |
| Compressed send | `ConversationStore.sendPhoto(conversationId, source, caption): Long?` (default null) → `MessageRepository.sendPhoto` calls `prep.prepare(source)` | `core/data/.../messaging/MessageRepository.kt:71,194-215` |
| Original send | `FileTypes.sendOriginalPhoto(conversationId, file, caption, asIs = false): Pair<SendFileResult, Long?>`; `asIs` skips `ExifStripper` and the copy | `core/data/.../media/FileTypes.kt:22`, `MessageRepository.kt:268-300` |
| VM | `pendingPhoto` (SavedStateHandle `KEY_PENDING`), `photoOriginal` (`KEY_ORIGINAL`), `sendPhoto(caption, original, asIs)`, `photoSent(id)`, `cancelPhoto()`, `stripChoice` | `feature/conversation/.../ConversationViewModel.kt:233-372,533` |
| Preview | `PhotoPreview(path, draft, sending, onCancel, onSend, original, onOriginal)` full-screen `Dialog`, decodes ≤ 2048 px and applies EXIF rotation | `feature/conversation/.../PhotoPreview.kt` |
| Composer | `Row(verticalAlignment = Alignment.Bottom)`: 📎 `IconButton(size(Dimens.minTouch))`, `TextField(minLines 1, maxLines 5, trailingIcon = camera)`, `FilledIconButton` send 48 dp | `MessageComposer.kt:44-95` |
| Avatar | `OtterAvatar(name, seed, size, family, …)`; initials `fontSize = (size.value * 0.38f).sp` | `core/ui/.../components/OtterAvatar.kt:52-58` |
| Group header | name + admin `IconButton` in one centred `Row` | `feature/groups/.../GroupInfoScreen.kt:97-106` |
| Call buttons | `VideoButtons` row and the main row both `SpaceEvenly`, different counts | `feature/calls/.../CallScreen.kt:150-185` |
| Test patterns | Robolectric `@GraphicsMode(NATIVE)`, `@Config(qualifiers = "ru-w360dp-h780dp-xxhdpi")`, `createComposeRule()`, `compose.onRoot().captureRoboImage("build/outputs/roborazzi/<name>.png")` | `feature/conversation/src/test/.../MuteButtonTest.kt`, `core/data/src/test/.../PhotoHelpersTest.kt` |
| Strings | `values/strings.xml` (ru) + `values-en/strings.xml` per module | — |

## Branches, worktrees, commits

```bash
cd ~/Documents/Projects/OttterMSG
for r in otter-android docs; do
  git -C $r fetch origin && git -C $r worktree add ../$r-m14 -b m14-edit origin/main
done
cp otter-android/local.properties otter-android-m14/local.properties
source ~/Documents/otter-private/tools/oc.sh     # defines oc, JAVA_HOME, PATH and $G
```
Work only in `otter-android-m14` and `docs-m14` (otter-server is untouched). Commit with `oc` (UTC 12:00:SS dates,
D57). Every message ends with `-m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`; never a
`Claude-Session:` line; no hooks. **Laptop limits:** `$G` = `nice -n 15 ionice -c3 ./gradlew --max-workers=4`; one
heavy job at a time; run single modules / `--tests` filters while iterating; never Gradle and an emulator together.
Never create, print or commit `google-services.json`, `fcm*.json`, `release.jks`, `keystore.properties`. Never connect
to the owner's servers.

Screenshot helper used by every UI test below (`captureRoboImage` path convention):
`compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_<name>.png")`. Bounds helper (put it once in each
test file that needs it):

```kotlin
private fun ComposeContentTestRule.bounds(tag: String) = onNodeWithTag(tag, useUnmergedTree = true).getBoundsInRoot()
private fun DpRect.cy() = (top + bottom) / 2
private fun DpRect.cx() = (left + right) / 2
private fun near(a: Dp, b: Dp, tol: Dp = 1.dp) = assertTrue("$a vs $b", (a - b).value.absoluteValue <= tol.value)
```
(imports: `androidx.compose.ui.test.junit4.ComposeContentTestRule`, `androidx.compose.ui.test.getBoundsInRoot`,
`androidx.compose.ui.unit.{Dp, DpRect, dp}`, `kotlin.math.absoluteValue`, `org.junit.Assert.assertTrue`).

## File map

| File | Responsibility |
|---|---|
| `core/data/src/main/.../media/PhotoEdit.kt` (new) | `NRect`, `PhotoEdit` value + `encode/decode` |
| `core/data/src/main/.../media/CropGeometry.kt` (new) | pure crop maths: ratios, handle drags, rotate, flip, map back to the file |
| `core/data/src/main/.../media/PhotoPrep.kt` | new `prepare(source, maxEdge, edit, quality)` with a default body |
| `core/data/src/android/.../media/AndroidPhotoPrep.kt` | edited render with `BitmapRegionDecoder` |
| `core/data/.../messaging/MessageRepository.kt`, `media/FileTypes.kt` | `edit` parameters on the two send paths |
| `feature/conversation/.../PhotoEditorScreen.kt` (new) | the editor UI |
| `feature/conversation/.../EditedBitmap.kt` (new) | apply a `PhotoEdit` to the preview bitmap |
| `feature/conversation/.../PhotoPreview.kt`, `ConversationViewModel.kt`, `ConversationScreen.kt` | «Изменить», edit state, wiring |
| alignment files | as listed per task (Tasks 5–8) |

---

### Task 0: Branch, worktrees, version

**Goal:** Worktrees exist and the app says 0.17.0 (21).

**Files:**
- Modify: `otter-android-m14/app/build.gradle.kts:37`

**Acceptance Criteria:**
- [ ] `otter-android-m14` and `docs-m14` on branch `m14-edit` from `origin/main`.
- [ ] `versionCode = 21; versionName = "0.17.0"`.

**Verify:** `grep -n versionCode otter-android-m14/app/build.gradle.kts` → `versionCode = 21; versionName = "0.17.0"`

**Steps:**

- [ ] **Step 1:** Run the worktree commands above.
- [ ] **Step 2:** In `app/build.gradle.kts` replace `versionCode = 20; versionName = "0.16.0"` with
  `versionCode = 21; versionName = "0.17.0"`.
- [ ] **Step 3:** `cd otter-android-m14 && oc -am "app 0.17.0 (versionCode 21)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`

---

### Task 1: PhotoEdit and CropGeometry (pure)

**Goal:** A tested, platform-free model of the edit and all crop maths.

**Files:**
- Create: `otter-android-m14/core/data/src/main/kotlin/app/ottermsg/core/data/media/PhotoEdit.kt`
- Create: `otter-android-m14/core/data/src/main/kotlin/app/ottermsg/core/data/media/CropGeometry.kt`
- Test: `otter-android-m14/core/data/src/test/kotlin/app/ottermsg/core/data/media/CropGeometryTest.kt`

**Acceptance Criteria:**
- [ ] Ratio-locked drags keep the ratio within 0.5 px and stay inside the photo; free drags respect the minimum size.
- [ ] Rotating 4 times and flipping twice returns the original edit.
- [ ] `toSource` maps a display crop back to the raw file for every rotation/flip combination (checked by corners).
- [ ] `encode`/`decode` round-trip; garbage decodes to null.

**Verify:** `cd otter-android-m14 && $G :core:data:testDebugUnitTest --tests '*CropGeometryTest*'` → BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: Write the failing test** `CropGeometryTest.kt`:

```kotlin
package app.ottermsg.core.data.media

import app.ottermsg.core.data.media.CropGeometry.Handle
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

class CropGeometryTest {
    private fun eq(a: NRect, b: NRect, tol: Float = 1e-4f) =
        assertTrue("$a != $b", abs(a.left - b.left) < tol && abs(a.top - b.top) < tol && abs(a.right - b.right) < tol && abs(a.bottom - b.bottom) < tol)

    @Test fun forRatio_isLargestCentred() {
        eq(CropGeometry.forRatio(1f, 400, 200), NRect(0.25f, 0f, 0.75f, 1f))
        eq(CropGeometry.forRatio(16f / 9f, 1000, 1000), NRect(0f, 0.21875f, 1f, 0.78125f))
        eq(CropGeometry.forRatio(null, 10, 10), NRect.FULL)
    }

    @Test fun freeDrag_clampsToPhotoAndMinimum() {
        val c = CropGeometry.drag(NRect.FULL, Handle.LEFT, -50f, 0f, null, 1000, 800)
        eq(c, NRect.FULL)                                     // can't leave the photo
        val m = CropGeometry.drag(NRect.FULL, Handle.RIGHT, -5000f, 0f, null, 1000, 800)
        assertEquals(0.064f, m.width, 1e-4f)                  // min = max(5 % of 1000, 64 px) = 64 px
        val mv = CropGeometry.drag(NRect(0.1f, 0.1f, 0.5f, 0.5f), Handle.MOVE, 10_000f, -10_000f, null, 1000, 800)
        eq(mv, NRect(0.6f, 0f, 1f, 0.4f))                      // moved as far as possible, size kept
    }

    @Test fun ratioDrag_keepsRatioFromEveryHandle() {
        val w = 1200; val h = 900; val ratio = 4f / 3f
        val start = CropGeometry.forRatio(ratio, w, h)
        for (hd in Handle.values().filter { it != Handle.MOVE }) for ((dx, dy) in listOf(-300f to -40f, 200f to 500f, -10f to 10f)) {
            val c = CropGeometry.drag(start, hd, dx, dy, ratio, w, h)
            assertEquals("$hd $dx $dy", ratio, c.width * w / (c.height * h), 0.01f)
            assertTrue("$hd inside", c.left >= -1e-4f && c.top >= -1e-4f && c.right <= 1.0001f && c.bottom <= 1.0001f)
        }
    }

    @Test fun rotateFourTimesAndFlipTwice_isIdentity() {
        val e = PhotoEdit(crop = NRect(0.1f, 0.2f, 0.6f, 0.9f))
        var r = e
        repeat(4) { r = CropGeometry.rotateCcw(r) }
        assertEquals(e, r.copy(crop = r.crop.rounded()))
        eq(CropGeometry.flip(CropGeometry.flip(e)).crop, e.crop)
        var f = CropGeometry.flip(e); repeat(4) { f = CropGeometry.rotateCcw(f) }
        assertEquals(0, f.rotation); assertTrue(f.flipH)
    }

    @Test fun rotateCcw_movesCropWithPicture() {
        // a crop in the top-right corner ends in the top-left after one counter-clockwise turn
        val r = CropGeometry.rotateCcw(PhotoEdit(crop = NRect(0.5f, 0f, 1f, 0.5f)))
        assertEquals(1, r.rotation); eq(r.crop, NRect(0f, 0f, 0.5f, 0.5f))
    }

    @Test fun toSource_inversesEveryCombination() {
        // forward map of a display point for k CCW turns then mirror, and its inverse through toSource
        fun fwd(x: Float, y: Float, k: Int, flip: Boolean): Pair<Float, Float> {
            var p = x to y
            repeat(k) { p = p.second to 1f - p.first }
            return if (flip) 1f - p.first to p.second else p
        }
        val src = NRect(0.1f, 0.2f, 0.4f, 0.7f)
        for (k in 0..3) for (flip in listOf(false, true)) {
            val a = fwd(src.left, src.top, k, flip); val b = fwd(src.right, src.bottom, k, flip)
            val display = NRect(minOf(a.first, b.first), minOf(a.second, b.second), maxOf(a.first, b.first), maxOf(a.second, b.second))
            eq(CropGeometry.toSource(display, k, flip), src)
        }
    }

    @Test fun encodeDecode() {
        val e = PhotoEdit(3, true, NRect(0.125f, 0.25f, 0.5f, 1f))
        assertEquals(e, PhotoEdit.decode(e.encode()))
        assertNull(PhotoEdit.decode("x"))
        assertNull(PhotoEdit.decode("1,1,0.9,0,0.1,1"))      // left > right
        assertTrue(PhotoEdit().isIdentity)
    }

    private fun NRect.rounded() = NRect(left.r(), top.r(), right.r(), bottom.r())
    private fun Float.r() = Math.round(this * 1e4f) / 1e4f
}
```

- [ ] **Step 2: Run** `$G :core:data:testDebugUnitTest --tests '*CropGeometryTest*'` → FAIL (unresolved `NRect`).

- [ ] **Step 3: Implement** `PhotoEdit.kt`:

```kotlin
package app.ottermsg.core.data.media

/** D159: a rectangle in 0..1 coordinates of the photo as the editor shows it (after orientation, turns and mirror). */
data class NRect(val left: Float, val top: Float, val right: Float, val bottom: Float) {
    val width: Float get() = right - left
    val height: Float get() = bottom - top
    companion object { val FULL = NRect(0f, 0f, 1f, 1f) }
}

/**
 * D159: what the photo editor changed. [rotation] = counter-clockwise quarter turns (0..3) of the oriented photo,
 * then [flipH] mirrors it left↔right, then [crop] (in the coordinates of that result) cuts it.
 */
data class PhotoEdit(val rotation: Int = 0, val flipH: Boolean = false, val crop: NRect = NRect.FULL) {
    val isIdentity: Boolean get() = rotation % 4 == 0 && !flipH && crop == NRect.FULL

    /** For SavedStateHandle / rememberSaveable (no Parcelable in the shared module). */
    fun encode(): String = "$rotation,${if (flipH) 1 else 0},${crop.left},${crop.top},${crop.right},${crop.bottom}"

    companion object {
        fun decode(s: String?): PhotoEdit? = runCatching {
            val p = s!!.split(',')
            require(p.size == 6)
            val r = p[0].toInt(); require(r in 0..3)
            val c = NRect(p[2].toFloat(), p[3].toFloat(), p[4].toFloat(), p[5].toFloat())
            require(c.left >= 0f && c.top >= 0f && c.right <= 1f && c.bottom <= 1f && c.left < c.right && c.top < c.bottom)
            PhotoEdit(r, p[1] == "1", c)
        }.getOrNull()
    }
}
```

  `CropGeometry.kt`:

```kotlin
package app.ottermsg.core.data.media

/** D159: pure crop maths for the photo editor; sizes are the FULL-resolution photo as shown (after turns). */
object CropGeometry {
    enum class Handle(val l: Boolean = false, val t: Boolean = false, val r: Boolean = false, val b: Boolean = false) {
        MOVE, LEFT(l = true), TOP(t = true), RIGHT(r = true), BOTTOM(b = true),
        TOP_LEFT(l = true, t = true), TOP_RIGHT(r = true, t = true), BOTTOM_LEFT(l = true, b = true), BOTTOM_RIGHT(r = true, b = true);
        val corner: Boolean get() = (l || r) && (t || b)
    }

    const val MIN_FRACTION = 0.05f
    const val MIN_PX = 64f

    /** Size of an oriented w×h photo after [rotation] counter-clockwise quarter turns. */
    fun displaySize(w: Int, h: Int, rotation: Int): Pair<Int, Int> = if (rotation % 2 == 0) w to h else h to w

    /** The largest centred rectangle with width/height = [ratio] (in pixels) inside a w×h photo; null = whole photo. */
    fun forRatio(ratio: Float?, w: Int, h: Int): NRect {
        if (ratio == null) return NRect.FULL
        var cw = w.toFloat(); var ch = cw / ratio
        if (ch > h) { ch = h.toFloat(); cw = ch * ratio }
        val l = (w - cw) / 2f / w; val t = (h - ch) / 2f / h
        return NRect(l, t, l + cw / w, t + ch / h)
    }

    /** Moves [handle] by dx, dy pixels of the w×h photo; keeps [ratio] (width/height in pixels) when not null. */
    fun drag(c: NRect, handle: Handle, dx: Float, dy: Float, ratio: Float?, w: Int, h: Int): NRect {
        val W = w.toFloat(); val H = h.toFloat()
        val minW = maxOf(MIN_FRACTION * W, MIN_PX).coerceAtMost(W)
        val minH = maxOf(MIN_FRACTION * H, MIN_PX).coerceAtMost(H)
        var l = c.left * W; var t = c.top * H; var r = c.right * W; var b = c.bottom * H
        if (handle == Handle.MOVE) {
            val ox = dx.coerceIn(-l, W - r); val oy = dy.coerceIn(-t, H - b)
            l += ox; r += ox; t += oy; b += oy
        } else if (ratio == null) {
            if (handle.l) l = (l + dx).coerceIn(0f, r - minW)
            if (handle.r) r = (r + dx).coerceIn(l + minW, W)
            if (handle.t) t = (t + dy).coerceIn(0f, b - minH)
            if (handle.b) b = (b + dy).coerceIn(t + minH, H)
        } else {
            val loW = maxOf(minW, minH * ratio)
            when {
                handle.corner -> {
                    val ax = if (handle.l) r else l; val ay = if (handle.t) b else t
                    val byX = (r - l) + if (handle.l) -dx else dx
                    val byY = ((b - t) + if (handle.t) -dy else dy) * ratio
                    val maxW = minOf(if (handle.l) ax else W - ax, (if (handle.t) ay else H - ay) * ratio)
                    val nw = clamp(if (kotlin.math.abs(dx) >= kotlin.math.abs(dy * ratio)) byX else byY, loW, maxW)
                    val nh = nw / ratio
                    if (handle.l) { l = ax - nw; r = ax } else { l = ax; r = ax + nw }
                    if (handle.t) { t = ay - nh; b = ay } else { t = ay; b = ay + nh }
                }
                handle.l || handle.r -> {
                    val cy = (t + b) / 2f
                    val maxW = minOf(if (handle.l) r else W - l, 2f * minOf(cy, H - cy) * ratio)
                    val nw = clamp((r - l) + if (handle.l) -dx else dx, loW, maxW)
                    if (handle.l) l = r - nw else r = l + nw
                    t = cy - nw / ratio / 2f; b = cy + nw / ratio / 2f
                }
                else -> {
                    val cx = (l + r) / 2f
                    val loH = loW / ratio
                    val maxH = minOf(if (handle.t) b else H - t, 2f * minOf(cx, W - cx) / ratio)
                    val nh = clamp((b - t) + if (handle.t) -dy else dy, loH, maxH)
                    if (handle.t) t = b - nh else b = t + nh
                    l = cx - nh * ratio / 2f; r = cx + nh * ratio / 2f
                }
            }
        }
        return NRect(l / W, t / H, r / W, b / H)
    }

    /** One counter-clockwise quarter turn of what the user sees; the crop turns with the picture. */
    fun rotateCcw(e: PhotoEdit): PhotoEdit {
        val c = e.crop
        // rotating the shown picture CCW = one more CCW turn before the mirror, or one fewer after it
        val rot = if (e.flipH) (e.rotation + 3) % 4 else (e.rotation + 1) % 4
        return e.copy(rotation = rot, crop = NRect(c.top, 1f - c.right, c.bottom, 1f - c.left))
    }

    /** Mirror left↔right of what the user sees; the crop mirrors with it. */
    fun flip(e: PhotoEdit): PhotoEdit =
        e.copy(flipH = !e.flipH, crop = NRect(1f - e.crop.right, e.crop.top, 1f - e.crop.left, e.crop.bottom))

    /** The crop in 0..1 coordinates of the un-turned file, for [quarterTurns] CCW turns followed by [flipH]. */
    fun toSource(crop: NRect, quarterTurns: Int, flipH: Boolean): NRect {
        var r = if (flipH) NRect(1f - crop.right, crop.top, 1f - crop.left, crop.bottom) else crop
        repeat(((quarterTurns % 4) + 4) % 4) { r = NRect(1f - r.bottom, r.left, 1f - r.top, r.right) }
        return r
    }

    /** CCW quarter turns that ExifInterface.rotationDegrees (clockwise) means. */
    fun exifTurns(rotationDegrees: Int): Int = ((360 - rotationDegrees) / 90) % 4

    private fun clamp(v: Float, lo: Float, hi: Float): Float = if (lo > hi) hi else v.coerceIn(lo, hi)
}
```

- [ ] **Step 4: Run** the Verify command → PASS. If `ratioDrag_keepsRatioFromEveryHandle` fails for a corner whose
  anchor leaves less room than the minimum, `clamp` returns `hi` (the photo edge wins over the minimum) — keep that.
- [ ] **Step 5: Commit** `oc -m "photo edit: PhotoEdit and CropGeometry (D159)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` (after `git add` of the three files).

---

### Task 2: Render an edit at full resolution

**Goal:** `PhotoPrep.prepare(source, maxEdge, edit, quality)` produces the cropped/turned/mirrored JPEG without metadata.

**Files:**
- Modify: `otter-android-m14/core/data/src/main/kotlin/app/ottermsg/core/data/media/PhotoPrep.kt`
- Modify: `otter-android-m14/core/data/src/android/kotlin/app/ottermsg/core/data/media/AndroidPhotoPrep.kt`
- Test: `otter-android-m14/core/data/src/test/kotlin/app/ottermsg/core/data/media/PhotoPrepEditTest.kt`

**Acceptance Criteria:**
- [ ] A 400×300 test JPEG with four coloured quadrants (TL red, TR green, BL blue, BR yellow): crop right half →
  200×300, corners G G Y Y; one CCW turn → 300×400, corners G Y R B; mirror → G R Y B; turn + mirror + top-left
  quarter → all Y; an EXIF `ROTATE_90` source cropped to its shown left half → 150×400, corners B B Y Y.
- [ ] Output has no EXIF (`ExifInterface` of the result has no `TAG_MAKE`, `TAG_GPS_LATITUDE`).
- [ ] `maxEdge` caps the long edge; `quality` is passed to `compress`.
- [ ] `PhotoPrep` default body keeps `DesktopPhotoPrep` compiling (no change in otter-desktop).

**Verify:** `$G :core:data:testDebugUnitTest --tests '*PhotoPrepEditTest*' --tests '*PhotoHelpersTest*'` → BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: Failing test** `PhotoPrepEditTest.kt`:

```kotlin
package app.ottermsg.core.data.media

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import androidx.exifinterface.media.ExifInterface
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import java.io.File

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PhotoPrepEditTest {
    @get:Rule val tmp = TemporaryFolder()
    private val prep = AndroidPhotoPrep()

    /** 400×300: TL red, TR green, BL blue, BR yellow; optional EXIF orientation and a GPS tag. */
    private fun quadrants(orientation: Int = ExifInterface.ORIENTATION_NORMAL): File {
        val b = Bitmap.createBitmap(400, 300, Bitmap.Config.ARGB_8888)
        val c = Canvas(b); val p = Paint()
        fun fill(l: Int, t: Int, col: Int) { p.color = col; c.drawRect(l.toFloat(), t.toFloat(), l + 200f, t + 150f, p) }
        fill(0, 0, Color.RED); fill(200, 0, Color.GREEN); fill(0, 150, Color.BLUE); fill(200, 150, Color.YELLOW)
        val f = tmp.newFile("q${System.nanoTime()}.jpg")
        f.outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 100, it) }
        ExifInterface(f).apply {
            setAttribute(ExifInterface.TAG_ORIENTATION, orientation.toString())
            setAttribute(ExifInterface.TAG_GPS_LATITUDE, "55/1,45/1,0/1"); setAttribute(ExifInterface.TAG_MAKE, "TestCam")
            saveAttributes()
        }
        return f
    }

    private fun decode(p: PhotoPrep.Prepared): Bitmap = BitmapFactory.decodeByteArray(p.jpeg, 0, p.jpeg.size)
    /** Dominant colour name at a fractional position (JPEG is lossy: compare channels coarsely). */
    private fun at(b: Bitmap, fx: Float, fy: Float): String {
        val c = b.getPixel((fx * (b.width - 1)).toInt(), (fy * (b.height - 1)).toInt())
        val r = Color.red(c) > 128; val g = Color.green(c) > 128; val bl = Color.blue(c) > 128
        return when { r && g -> "Y"; r -> "R"; g -> "G"; bl -> "B"; else -> "?" }
    }
    private fun corners(b: Bitmap) = listOf(at(b, .1f, .1f), at(b, .9f, .1f), at(b, .1f, .9f), at(b, .9f, .9f)).joinToString("")

    @Test fun cropRightHalf() {
        val out = prep.prepare(quadrants(), 2560, PhotoEdit(crop = NRect(0.5f, 0f, 1f, 1f)), 90)
        assertEquals(200, out.width); assertEquals(300, out.height)
        assertEquals("GGYY", corners(decode(out)))
    }

    @Test fun oneCcwTurn() {
        val out = prep.prepare(quadrants(), 2560, PhotoEdit(rotation = 1), 90)
        assertEquals(300, out.width); assertEquals(400, out.height)
        assertEquals("GYRB", corners(decode(out)))           // TR→TL, BR→TR, TL→BL, BL→BR
    }

    @Test fun mirror() {
        assertEquals("GRYB", corners(decode(prep.prepare(quadrants(), 2560, PhotoEdit(flipH = true), 90))))
    }

    @Test fun turnMirrorAndCrop_topLeftQuarterOfResult() {
        // after one CCW turn + mirror the picture is (TL..BR) Y G B R; its top-left quarter is all yellow
        val out = prep.prepare(quadrants(), 2560, PhotoEdit(1, true, NRect(0f, 0f, 0.5f, 0.5f)), 90)
        assertEquals("YYYY", corners(decode(out)))
    }

    @Test fun exifRotatedSource() {
        // ROTATE_90 (clockwise) shows the file turned: TL=B, TR=R, BL=Y, BR=G; crop the shown left half
        val out = prep.prepare(quadrants(ExifInterface.ORIENTATION_ROTATE_90), 2560, PhotoEdit(crop = NRect(0f, 0f, 0.5f, 1f)), 90)
        assertEquals(150, out.width); assertEquals(400, out.height)
        assertEquals("BBYY", corners(decode(out)))
    }

    @Test fun noMetadataAndMaxEdge() {
        val out = prep.prepare(quadrants(), 100, PhotoEdit(rotation = 2), 90)
        assertEquals(100, maxOf(out.width, out.height))
        val f = tmp.newFile("out.jpg").apply { writeBytes(out.jpeg) }
        val exif = ExifInterface(f)
        assertNull(exif.getAttribute(ExifInterface.TAG_GPS_LATITUDE)); assertNull(exif.getAttribute(ExifInterface.TAG_MAKE))
    }

    @Test fun identityEdit_isTheUsualPrepare() {
        val f = quadrants()
        assertEquals(prep.prepare(f).width, prep.prepare(f, PhotoPrep.MAX_EDGE, PhotoEdit(), PhotoPrep.QUALITY).width)
    }
}
```

- [ ] **Step 2: Run** → FAIL (no 4-argument `prepare`).
- [ ] **Step 3: Interface** — add to `PhotoPrep` (after `prepare`), and constants to its companion:

```kotlin
    /**
     * D159: [edit] (crop, quarter turns, mirror) applied to the full-resolution file, then the long edge capped at
     * [maxEdge] and JPEG [quality]; no metadata. Platforms without the editor (desktop) keep this default.
     */
    fun prepare(source: File, maxEdge: Int, edit: PhotoEdit?, quality: Int): Prepared =
        if (edit == null || edit.isIdentity) prepare(source, maxEdge) else throw Unreadable()
```
```kotlin
        /** D159: an edited «Без сжатия» photo: long edge ≤ 4096 px, JPEG quality 95. */
        const val ORIGINAL_EDIT_EDGE = 4096
        const val ORIGINAL_EDIT_QUALITY = 95
```

- [ ] **Step 4: Android implementation** — in `AndroidPhotoPrep` add (imports `android.graphics.BitmapRegionDecoder`,
  `android.graphics.Rect`, `android.os.Build`):

```kotlin
    override fun prepare(source: File, maxEdge: Int, edit: PhotoEdit?, quality: Int): Prepared {
        if (edit == null || edit.isIdentity) return prepareQuality(source, maxEdge, quality)
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(source.path, bounds)
        val w = bounds.outWidth; val h = bounds.outHeight
        if (w <= 0 || h <= 0) throw Unreadable()
        val degrees = runCatching { ExifInterface(source).rotationDegrees }.getOrDefault(0)
        val turns = (CropGeometry.exifTurns(degrees) + edit.rotation) % 4
        val s = CropGeometry.toSource(edit.crop, turns, edit.flipH)
        val rect = Rect((s.left * w).roundToInt().coerceIn(0, w - 1), (s.top * h).roundToInt().coerceIn(0, h - 1),
            (s.right * w).roundToInt().coerceIn(1, w), (s.bottom * h).roundToInt().coerceIn(1, h))
        if (rect.width() <= 0 || rect.height() <= 0) throw Unreadable()
        var sample = 1
        while (max(rect.width(), rect.height()) / (sample * 2) >= maxEdge) sample *= 2
        val region = decodeRegion(source, rect, sample) ?: decodeByCut(source, rect, sample) ?: throw Unreadable()
        val m = Matrix().apply { postRotate(-90f * turns); if (edit.flipH) postScale(-1f, 1f) }
        val turned = Bitmap.createBitmap(region, 0, 0, region.width, region.height, m, true)
        if (turned !== region) region.recycle()
        val scaled = scaleDown(turned, maxEdge)
        return Prepared(compress(scaled, quality), scaled.width, scaled.height, thumbnail(scaled))
    }

    private fun decodeRegion(source: File, rect: Rect, sample: Int): Bitmap? = runCatching {
        @Suppress("DEPRECATION")
        val d = if (Build.VERSION.SDK_INT >= 31) BitmapRegionDecoder.newInstance(source.path)
                else BitmapRegionDecoder.newInstance(source.path, false)
        try { d?.decodeRegion(rect, BitmapFactory.Options().apply { inSampleSize = sample }) } finally { d?.recycle() }
    }.getOrNull()

    /** Formats the region decoder can't read (some HEIF): decode the whole file sampled, then cut. */
    private fun decodeByCut(source: File, rect: Rect, sample: Int): Bitmap? = runCatching {
        val full = BitmapFactory.decodeFile(source.path, BitmapFactory.Options().apply { inSampleSize = sample }) ?: return null
        val l = rect.left / sample; val t = rect.top / sample
        val cw = (rect.width() / sample).coerceIn(1, full.width - l); val ch = (rect.height() / sample).coerceIn(1, full.height - t)
        Bitmap.createBitmap(full, l, t, cw, ch).also { if (it !== full) full.recycle() }
    }.getOrNull()
```
  Rename the body of the existing `prepare(source, maxEdge)` into `private fun prepareQuality(source: File, maxEdge: Int, quality: Int): Prepared`
  (same code, `compress(scaled, quality)`), and make `override fun prepare(source: File, maxEdge: Int) = prepareQuality(source, maxEdge, QUALITY)`.
- [ ] **Step 5: Run** the Verify command → PASS. If the region decoder is unavailable under Robolectric, the
  `decodeByCut` fallback must still make every assertion pass (that is the point of the fallback).
- [ ] **Step 6: Commit** `oc -am "photo edit: render crop/turn/mirror at full resolution (D159)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` (add the new test file first).

---

### Task 3: Edit on both send paths + view-model state

**Goal:** The VM keeps the edit (survives rotation/process death) and passes it to the compressed and the «Без сжатия» send.

**Files:**
- Modify: `otter-android-m14/core/data/src/main/kotlin/app/ottermsg/core/data/messaging/MessageRepository.kt:71,194-215,268-300`
- Modify: `otter-android-m14/core/data/src/main/kotlin/app/ottermsg/core/data/media/FileTypes.kt:22`
- Modify: `otter-android-m14/feature/conversation/src/main/kotlin/app/ottermsg/feature/conversation/ConversationViewModel.kt:233-372,533`
- Modify: every `ConversationStore` / `FileTypes` fake in tests that overrides the changed signatures (`grep -rln "override suspend fun sendPhoto\|override suspend fun sendOriginalPhoto" --include=*.kt .`)
- Test: `otter-android-m14/feature/conversation/src/test/kotlin/app/ottermsg/feature/conversation/PhotoEditVmTest.kt`
- Test: `otter-android-m14/core/data/src/test/kotlin/app/ottermsg/core/data/media/OriginalEditSendTest.kt`

**Acceptance Criteria:**
- [ ] `setPhotoEdit(e)` stores `e.encode()` under `KEY_EDIT` (identity → null); `photoSent` and `cancelPhoto` clear it.
- [ ] Compressed send calls `store.sendPhoto(conv, file, caption, edit)`.
- [ ] «Без сжатия» + edit calls `files.sendOriginalPhoto(conv, file, caption, asIs = false, edit = edit)`; the
  repository renders a 4096 px / q95 JPEG into a temp file and sends it as an original photo with `asIs = true`, so
  `NeedsChoice` never comes back and the strip dialog never shows; the temp file is deleted afterwards.
- [ ] Without an edit, everything behaves exactly as before (existing tests unchanged and green).

**Verify:** `$G :feature:conversation:testDebugUnitTest :core:data:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: Failing VM test** `PhotoEditVmTest.kt` — copy the fake-store scaffolding from `MuteButtonTest`
  (same `Store` shape, `PhotoStore` fake, `SavedStateHandle`), recording calls:

```kotlin
    private class EditStore(conv: ConversationEntity) : ConversationStore {
        val conv = MutableStateFlow<ConversationEntity?>(conv)
        val sent = mutableListOf<PhotoEdit?>()
        override fun observeMessages(conversationId: Long) = MutableStateFlow<List<MessageEntity>>(emptyList())
        override fun observeConversation(conversationId: Long) = conv
        override suspend fun sendText(conversationId: Long, text: String): Long? = null
        override suspend fun sendPhoto(conversationId: Long, source: File, caption: String, edit: PhotoEdit?): Long? { sent += edit; return 7L }
        override suspend fun retry(localId: Long) = true
        override suspend fun deleteLocal(localId: Long) {}
        override suspend fun setDraft(conversationId: Long, draft: String) {}
    }

    @Test fun editIsKeptAndSentThenCleared() = runTest {
        val saved = SavedStateHandle(mapOf(ConversationViewModel.KEY_PENDING to tmpPhoto.path))
        val vm = newVm(store, saved)                                   // same factory as MuteButtonTest
        val e = PhotoEdit(1, false, NRect(0f, 0f, 0.5f, 0.5f))
        vm.setPhotoEdit(e)
        assertEquals(e.encode(), saved.get<String>(ConversationViewModel.KEY_EDIT))
        vm.sendPhoto("hi"); runCurrent()
        assertEquals(listOf<PhotoEdit?>(e), store.sent)
        assertNull(saved.get<String>(ConversationViewModel.KEY_EDIT))
    }

    @Test fun identityEditStoresNothing() {
        val saved = SavedStateHandle(mapOf(ConversationViewModel.KEY_PENDING to tmpPhoto.path))
        val vm = newVm(store, saved)
        vm.setPhotoEdit(PhotoEdit()); assertNull(saved.get<String>(ConversationViewModel.KEY_EDIT))
    }

    @Test fun originalWithEdit_neverAsksTheStripQuestion() = runTest {
        // FileTypes fake returns NeedsChoice unless edit != null; with an edit the VM must report success
        vm.setPhotoOriginal(true); vm.setPhotoEdit(PhotoEdit(rotation = 1)); vm.sendPhoto("x"); runCurrent()
        assertNull(vm.stripChoice.value); assertEquals(PhotoEdit(rotation = 1), files.lastEdit)
    }
```
  (Make `KEY_PENDING`, `KEY_ORIGINAL`, `KEY_EDIT` `internal const val` in the companion if they are private.)
- [ ] **Step 2: Run** → FAIL (no `edit` parameter / `setPhotoEdit`).
- [ ] **Step 3: Signatures.** `ConversationStore`:
  `suspend fun sendPhoto(conversationId: Long, source: java.io.File, caption: String, edit: PhotoEdit? = null): Long? = null`.
  `FileTypes`: `suspend fun sendOriginalPhoto(conversationId: Long, file: java.io.File, caption: String, asIs: Boolean = false, edit: PhotoEdit? = null): Pair<SendFileResult, Long?>`.
  Update every override (repository + test fakes) to the new parameter lists.
- [ ] **Step 4: Repository.** In `MessageRepository.sendPhoto` replace `prep.prepare(source)` with
  `prep.prepare(source, PhotoPrep.MAX_EDGE, edit, PhotoPrep.QUALITY)`. At the top of `sendOriginalPhoto` add:

```kotlin
        if (edit != null && !edit.isIdentity) {
            val rendered = File(files.tempDir("edit"), files.newName())
            try {
                val p = withContext(Dispatchers.IO) {
                    try { prep.prepare(file, PhotoPrep.ORIGINAL_EDIT_EDGE, edit, PhotoPrep.ORIGINAL_EDIT_QUALITY) }
                    catch (e: PhotoPrep.Unreadable) { null }
                } ?: return SendFileResult.Unreadable to null
                withContext(Dispatchers.IO) { rendered.writeBytes(p.jpeg) }
                // already re-encoded without metadata (D159): no stripping, no «Сжать / как есть» question
                return sendOriginalPhoto(conversationId, rendered, caption, asIs = true, edit = null)
            } finally { withContext(Dispatchers.IO) { rendered.delete() } }
        }
```
  Test `OriginalEditSendTest` (Robolectric, reuse the database/files setup of `PhotoHelpersTest`): an edited
  original of a quadrants JPEG returns a message id, the queued FILE attachment's thumb decodes, and
  `files.tempDir("edit")` is empty afterwards. If building a full `MessageRepository` in a test is heavier than the
  existing tests do, test the branch through the same harness the M13 `sendOriginalPhoto` tests use
  (`grep -rln "sendOriginalPhoto" core/data/src/test`).
- [ ] **Step 5: VM.** Add next to `photoOriginal`:

```kotlin
    /** D159: the editor's crop/turn/mirror for the pending photo; kept in the saved state like the photo itself. */
    val photoEdit: StateFlow<PhotoEdit?> = savedState.getStateFlow<String?>(KEY_EDIT, null)
        .map { PhotoEdit.decode(it) }.stateIn(viewModelScope, SharingStarted.Eagerly, null)
    fun setPhotoEdit(e: PhotoEdit?) { savedState[KEY_EDIT] = e?.takeUnless { it.isIdentity }?.encode() }
```
  In `sendPhoto(caption, original, asIs)`: read `val edit = PhotoEdit.decode(savedState.get<String>(KEY_EDIT))`
  (synchronous, not the flow); original → `files.sendOriginalPhoto(conversationId, File(path), caption, asIs, edit)`;
  compressed → `store.sendPhoto(conversationId, File(path), caption, edit)`. In `photoSent` and `cancelPhoto` add
  `savedState[KEY_EDIT] = null`. Companion: `internal const val KEY_EDIT = "photo_edit"`.
- [ ] **Step 6: Run** the Verify command → PASS (all old conversation tests too).
- [ ] **Step 7: Commit** `oc -am "photo edit: pass the edit to both send paths, keep it in the view model (D159)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` (add new test files first).

---

### Task 4: Editor screen and «Изменить» in the preview

**Goal:** The user can open the editor from the preview, crop/turn/mirror, and see the result before sending.

**Files:**
- Create: `otter-android-m14/feature/conversation/src/main/kotlin/app/ottermsg/feature/conversation/PhotoEditorScreen.kt`
- Create: `otter-android-m14/feature/conversation/src/main/kotlin/app/ottermsg/feature/conversation/EditedBitmap.kt`
- Modify: `PhotoPreview.kt` (new params `edit: PhotoEdit?`, `onEdit: (PhotoEdit?) -> Unit`), `ConversationScreen.kt` (pass `vm.photoEdit` / `vm::setPhotoEdit`)
- Modify: `feature/conversation/src/main/res/values/strings.xml`, `values-en/strings.xml`
- Test: `otter-android-m14/feature/conversation/src/test/kotlin/app/ottermsg/feature/conversation/PhotoEditorTest.kt`

**Acceptance Criteria:**
- [ ] Preview shows a pill «Изменить» (crop icon, content description «Изменить фото») top-right; after an edit the
  preview shows the edited picture and «Изменено» bottom-left.
- [ ] Editor: «Отмена» / «Сбросить» (disabled when identity) / «Готово»; frame with corner+edge handles (48 dp touch);
  dim outside 55 %; thirds grid only while dragging; chips Свободно · Исходный · 1:1 · 4:3 · 3:4 · 16:9 (radio
  semantics); «Повернуть» and «Отразить» with labels; system Back = «Отмена».
- [ ] Drag inside the frame moves the frame; a handle resizes it; two-finger pinch zooms the view 1×…4× (and pans
  while zoomed) to make fine crops; nothing can move the frame outside the photo.
- [ ] Rotate: 4:3↔3:4 swap, 1:1 and Исходный stay, 16:9 becomes Свободно.
- [ ] Editor state survives a configuration change (`rememberSaveable` with `PhotoEdit.encode/decode`).
- [ ] Roborazzi: `m14_editor_default`, `m14_editor_square`, `m14_editor_rotated`, `m14_preview_edited` (360 dp).

**Verify:** `$G :feature:conversation:testDebugUnitTest --tests '*PhotoEditorTest*'` → BUILD SUCCESSFUL; open the four PNGs under `feature/conversation/build/outputs/roborazzi/` and compare with mock artboards 1–2.

**Steps:**

- [ ] **Step 1: Strings** (ru / en):

```xml
<string name="photo_edit">Изменить</string>            <!-- Edit -->
<string name="photo_edit_cd">Изменить фото</string>     <!-- Edit photo -->
<string name="photo_edited">Изменено</string>          <!-- Edited -->
<string name="photo_edit_cancel">Отмена</string>        <!-- Cancel -->
<string name="photo_edit_reset">Сбросить</string>       <!-- Reset -->
<string name="photo_edit_done">Готово</string>          <!-- Done -->
<string name="photo_edit_rotate">Повернуть</string>     <!-- Rotate -->
<string name="photo_edit_flip">Отразить</string>        <!-- Mirror -->
<string name="photo_edit_ratio">Пропорции</string>      <!-- Aspect ratio -->
<string name="photo_ratio_free">Свободно</string>       <!-- Free -->
<string name="photo_ratio_original">Исходный</string>   <!-- Original -->
<string name="photo_edit_failed">Не удалось изменить фото</string>  <!-- Couldn't edit the photo -->
```

- [ ] **Step 2: `EditedBitmap.kt`:**

```kotlin
package app.ottermsg.feature.conversation

import android.graphics.Bitmap
import android.graphics.Matrix
import app.ottermsg.core.data.media.PhotoEdit
import kotlin.math.roundToInt

/** The oriented preview bitmap turned and mirrored as the edit says (D159); the crop is applied by [cropped]. */
fun Bitmap.turned(edit: PhotoEdit): Bitmap {
    if (edit.rotation % 4 == 0 && !edit.flipH) return this
    val m = Matrix().apply { postRotate(-90f * edit.rotation); if (edit.flipH) postScale(-1f, 1f) }
    return Bitmap.createBitmap(this, 0, 0, width, height, m, true)
}

/** The whole edit applied to a preview bitmap, for the preview screen. */
fun Bitmap.edited(edit: PhotoEdit): Bitmap {
    val t = turned(edit)
    val c = edit.crop
    val l = (c.left * t.width).roundToInt().coerceIn(0, t.width - 1); val tp = (c.top * t.height).roundToInt().coerceIn(0, t.height - 1)
    val w = (c.width * t.width).roundToInt().coerceIn(1, t.width - l); val h = (c.height * t.height).roundToInt().coerceIn(1, t.height - tp)
    return Bitmap.createBitmap(t, l, tp, w, h)
}
```

- [ ] **Step 3: Failing test** `PhotoEditorTest.kt` (Robolectric NATIVE, `@Config(qualifiers = "ru-w360dp-h780dp-xxhdpi")`):

```kotlin
    private fun quadrantBitmap() = Bitmap.createBitmap(400, 300, Bitmap.Config.ARGB_8888).apply {
        val c = android.graphics.Canvas(this); val p = android.graphics.Paint()
        p.color = android.graphics.Color.RED; c.drawRect(0f, 0f, 200f, 150f, p)
        p.color = android.graphics.Color.GREEN; c.drawRect(200f, 0f, 400f, 150f, p)
        p.color = android.graphics.Color.BLUE; c.drawRect(0f, 150f, 200f, 300f, p)
        p.color = android.graphics.Color.YELLOW; c.drawRect(200f, 150f, 400f, 300f, p)
    }

    @Test fun chips_rotate_flip_done() {
        var done: PhotoEdit? = null
        compose.setContent { OtterTheme(ThemeMode.LIGHT) {
            PhotoEditorScreen(quadrantBitmap(), fullWidth = 4000, fullHeight = 3000, initial = PhotoEdit(),
                onCancel = {}, onDone = { done = it })
        } }
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_editor_default.png")
        compose.onNodeWithText("Сбросить").assertIsNotEnabled()
        compose.onNodeWithText("1:1").performClick()
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_editor_square.png")
        compose.onNodeWithText("Повернуть").performClick()
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_editor_rotated.png")
        compose.onNodeWithText("Отразить").performClick()
        compose.onNodeWithText("Сбросить").assertIsEnabled()
        compose.onNodeWithText("Готово").performClick()
        val e = done!!
        assertEquals(1, e.rotation); assertTrue(e.flipH)
        assertEquals(1f, e.crop.width * 3000 / (e.crop.height * 4000), 0.01f)     // square in pixels after the turn
    }

    @Test fun rotate_swaps43_and_drops169() {
        var done: PhotoEdit? = null
        compose.setContent { OtterTheme(ThemeMode.LIGHT) {
            PhotoEditorScreen(quadrantBitmap(), 4000, 3000, PhotoEdit(), onCancel = {}, onDone = { done = it })
        } }
        compose.onNodeWithText("4:3").performClick(); compose.onNodeWithText("Повернуть").performClick()
        compose.onNodeWithText("3:4").assertIsSelected()
        compose.onNodeWithText("16:9").performClick(); compose.onNodeWithText("Повернуть").performClick()
        compose.onNodeWithText("Свободно").assertIsSelected()
    }

    @Test fun dragHandle_cropsFromTheCorner() {
        var done: PhotoEdit? = null
        compose.setContent { OtterTheme(ThemeMode.LIGHT) {
            PhotoEditorScreen(quadrantBitmap(), 4000, 3000, PhotoEdit(), onCancel = {}, onDone = { done = it })
        } }
        val frame = compose.onNodeWithTag(PHOTO_EDITOR_FRAME_TAG).getBoundsInRoot()
        compose.onNodeWithTag(PHOTO_EDITOR_CANVAS_TAG).performTouchInput {
            val start = Offset((frame.left + 2.dp).toPx(), (frame.top + 2.dp).toPx())   // inside the top-left handle zone
            down(start); moveTo(start + Offset(100f, 100f)); up()
        }
        compose.onNodeWithText("Готово").performClick()
        assertTrue(done!!.crop.left > 0.01f && done!!.crop.top > 0.01f && done!!.crop.right == 1f)
    }

    @Test fun previewShowsEditedPicture() {
        // PhotoPreview with a real temp JPEG path and edit = right half → «Изменено» visible
        compose.setContent { OtterTheme(ThemeMode.LIGHT) {
            PhotoPreview(path = jpegPath, draft = "", sending = false, onCancel = {}, onSend = {},
                edit = PhotoEdit(crop = NRect(0.5f, 0f, 1f, 1f)), onEdit = {})
        } }
        compose.waitUntil(3000) { compose.onAllNodesWithText("Изменено").fetchSemanticsNodes().isNotEmpty() }
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_preview_edited.png")
    }
```
  (`jpegPath` = a temp file written from `quadrantBitmap()` in `@Before`.)
- [ ] **Step 4: Run** → FAIL (no `PhotoEditorScreen`).
- [ ] **Step 5: Implement `PhotoEditorScreen.kt`.** Signature and structure (complete the drawing with the values given):

```kotlin
const val PHOTO_EDITOR_TAG = "photo_editor"
const val PHOTO_EDITOR_CANVAS_TAG = "photo_editor_canvas"
const val PHOTO_EDITOR_FRAME_TAG = "photo_editor_frame"

private enum class Ratio(val label: Int?, val text: String?, val value: (w: Int, h: Int) -> Float?) {
    FREE(R.string.photo_ratio_free, null, { _, _ -> null }),
    ORIGINAL(R.string.photo_ratio_original, null, { w, h -> w.toFloat() / h }),
    SQUARE(null, "1:1", { _, _ -> 1f }), R4_3(null, "4:3", { _, _ -> 4f / 3f }),
    R3_4(null, "3:4", { _, _ -> 3f / 4f }), R16_9(null, "16:9", { _, _ -> 16f / 9f });
    fun afterTurn(): Ratio = when (this) { R4_3 -> R3_4; R3_4 -> R4_3; R16_9 -> FREE; else -> this }
}

/**
 * D159 editor. [preview] = the oriented preview bitmap (≤ 2048 px); [fullWidth]×[fullHeight] = the oriented full-size
 * photo (limits and ratios are computed in its pixels). The result is only a [PhotoEdit]; nothing is re-encoded here.
 */
@Composable
fun PhotoEditorScreen(preview: Bitmap, fullWidth: Int, fullHeight: Int, initial: PhotoEdit,
                      onCancel: () -> Unit, onDone: (PhotoEdit) -> Unit) {
    var editCode by rememberSaveable { mutableStateOf(initial.encode()) }
    val edit = PhotoEdit.decode(editCode) ?: PhotoEdit()
    var ratio by rememberSaveable { mutableStateOf(Ratio.FREE) }
    var dragging by remember { mutableStateOf(false) }
    var zoom by remember { mutableFloatStateOf(1f) }
    var pan by remember { mutableStateOf(Offset.Zero) }
    val (dw, dh) = CropGeometry.displaySize(fullWidth, fullHeight, edit.rotation)
    val shown = remember(preview, edit.rotation, edit.flipH) { preview.turned(edit).asImageBitmap() }
    fun set(e: PhotoEdit) { editCode = e.encode() }

    BackHandler(onBack = onCancel)
    Column(Modifier.fillMaxSize().background(Color.Black).statusBarsPadding().navigationBarsPadding().testTag(PHOTO_EDITOR_TAG)) {
        // top row: Отмена · Сбросить · Готово (white text buttons, Готово = filled teal Button, 40 dp high)
        // canvas area (weight 1f): see below
        // ratio chips: LazyRow of FilterChip(selected = ratio == r, modifier = Modifier.semantics { role = Role.RadioButton }),
        //   onClick: ratio = r; set(edit.copy(crop = CropGeometry.forRatio(r.value(dw, dh), dw, dh)))
        // bottom: two TextButtons with icon over label: Повернуть (Icons.AutoMirrored.Outlined.RotateLeft) →
        //   set(CropGeometry.rotateCcw(edit)); ratio = ratio.afterTurn()
        //   Отразить (Icons.Outlined.Flip) → set(CropGeometry.flip(edit))
        // Сбросить → set(PhotoEdit()); ratio = Ratio.FREE; zoom = 1f; pan = Offset.Zero (enabled = !edit.isIdentity)
        // Готово → onDone(edit)
    }
}
```
  Canvas area (`BoxWithConstraints(Modifier.weight(1f).fillMaxWidth().padding(24.dp))`):
  - fit scale `fit = min(maxW / shown.width, maxH / shown.height)`; image rect on screen
    `img = Rect(center - size*fit*zoom/2 + pan, size*fit*zoom)`;
  - frame on screen: `Rect(img.left + crop.left*img.width, img.top + crop.top*img.height, …)`; put an invisible
    `Box(Modifier.offset/size = frame).testTag(PHOTO_EDITOR_FRAME_TAG)` over it for tests;
  - draw (one `Canvas(Modifier.fillMaxSize().testTag(PHOTO_EDITOR_CANVAS_TAG).pointerInput(...))`):
    `drawImage(shown, dstOffset/dstSize = img)`; dim = four `drawRect(Color.Black.copy(alpha = 0.55f))` around the
    frame; frame border `drawRect(Color.White, style = Stroke(2.dp.toPx()))`; L-corners 22 dp long, 4 dp thick;
    if `dragging`, two vertical and two horizontal lines at thirds `Color.White.copy(alpha = 0.5f)`, 1 dp.
  - gestures, one `pointerInput(dw, dh, ratio, zoom, pan)` with `awaitEachGesture`:

```kotlin
            awaitEachGesture {
                val down = awaitFirstDown(requireUnconsumed = false)
                val touch = 24.dp.toPx()
                val handle = hitHandle(down.position, frameOnScreen, touch)    // corners first, then edges, then MOVE inside, else null
                var last = down.position
                dragging = handle != null
                do {
                    val ev = awaitPointerEvent()
                    if (ev.changes.size >= 2) {                                  // pinch: zoom + pan the view
                        val z = ev.calculateZoom(); val p = ev.calculatePan()
                        zoom = (zoom * z).coerceIn(1f, 4f); pan = if (zoom == 1f) Offset.Zero else pan + p
                        ev.changes.forEach { it.consume() }
                    } else if (handle != null) {
                        val ch = ev.changes.first(); val d = ch.position - last; last = ch.position
                        val toPx = dw / img.width                               // screen px → full-photo px
                        set(edit.copy(crop = CropGeometry.drag(edit.crop, handle, d.x * toPx, d.y * dh / img.height,
                            ratio.value(dw, dh), dw, dh)))
                        ch.consume()
                    }
                } while (ev.changes.any { it.pressed })
                dragging = false
            }
```
  `hitHandle`: corners when within `touch` of both edges of that corner; edges when within `touch` of the edge and
  inside the other axis; `MOVE` when inside the frame; else null. Read `edit` through `rememberUpdatedState` inside
  the gesture so drags compose on the latest value.
  - TalkBack: the canvas gets `Modifier.semantics { contentDescription = "Фото"; customActions = listOf(rotate, flip, reset) }`.
- [ ] **Step 6: Preview wiring.** `PhotoPreview(…, edit: PhotoEdit? = null, onEdit: ((PhotoEdit?) -> Unit)? = null)`:
  keep the decoded oriented bitmap (`Bitmap`, not only `ImageBitmap`) and the full oriented size (from the bounds
  decode + EXIF degrees); show `bitmap.edited(edit)` when `edit != null`; when `onEdit != null` show the «Изменить»
  pill (`Surface(shape = CircleShape, color = Color.White.copy(alpha = 0.16f))`, `Icons.Outlined.Crop` + text,
  aligned `TopEnd` with 16 dp padding, `contentDescription` «Изменить фото»); when `edit != null` show «Изменено»
  (`bodySmall`, `Color(0xFFB8C5BD)`) aligned `BottomStart`. `var editing by rememberSaveable { mutableStateOf(false) }`;
  when true, render `PhotoEditorScreen(bitmap, fullW, fullH, edit ?: PhotoEdit(), onCancel = { editing = false },
  onDone = { onEdit(it); editing = false })` inside the same Dialog instead of the preview column.
  `ConversationScreen`: pass `edit = vm.photoEdit.collectAsState().value, onEdit = vm::setPhotoEdit`.
- [ ] **Step 7: Run** the Verify command → PASS; look at the four PNGs.
- [ ] **Step 8: Commit** `oc -am "photo edit: editor screen and «Изменить» in the preview (D159)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"` (add new files first).

---

### Task 5: Alignment — conversation screen (audit items 1–7)

**Goal:** Composer, notice, file bubble, undecryptable message and message info are aligned.

**Files:**
- Modify: `feature/conversation/.../MessageComposer.kt`, `ConversationScreen.kt:573-576` (`ComposerNotice`), `FileBubble.kt:150-225`, `MessageBubble.kt:~113` (undecryptable branch), `MessageInfoScreen.kt:~60-70`
- Test: `feature/conversation/src/test/kotlin/app/ottermsg/feature/conversation/AlignmentConversationTest.kt`

**Acceptance Criteria:**
- [ ] Composer single line: centres of 📎, field, camera, Send within 1 dp (font 1.0 and 1.3). Long draft (4 lines):
  📎, camera and Send bottoms equal within 1 dp and ≤ 4 dp above the field bottom.
- [ ] `ComposerNotice` wrapped text is centred (`TextAlign.Center`).
- [ ] File bubble: name column left edge identical (±0.5 dp) across states READY / DOWNLOADING / DONE / FAILED; in
  FAILED the tile top = name top ± 2 dp.
- [ ] Undecryptable message renders as a centred chip (same composable/look as `SystemEventChip`), centre x = screen centre ± 1 dp.
- [ ] Message info at 360 dp, font 1.3: a long name is not broken mid-word (2 lines max, ellipsis) and the state text keeps its width.
- [ ] Roborazzi: `m14_composer_1line`, `m14_composer_4lines`, `m14_composer_fs13`, `m14_notice_2lines`, `m14_file_states`, `m14_undecryptable`, `m14_msginfo_fs13`.

**Verify:** `$G :feature:conversation:testDebugUnitTest --tests '*AlignmentConversationTest*'` → BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: Failing test** (tags added in Step 3: `composer_attach`, `composer_field`, `composer_camera`, `composer_send`, `file_tile`, `file_name`, `undecryptable_chip`):

```kotlin
    @Test fun composer_oneAxis() {
        compose.setContent { OtterTheme(ThemeMode.LIGHT) { MessageComposer("", false, {}, {}) } }
        val f = compose.bounds("composer_field").cy()
        listOf("composer_attach", "composer_camera", "composer_send").forEach { near(compose.bounds(it).cy(), f) }
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_composer_1line.png")
    }

    @Config(qualifiers = "ru-w360dp-h780dp-xxhdpi", fontScale = 1.3f)
    @Test fun composer_oneAxis_largeFont() { /* same body, image m14_composer_fs13 */ }

    @Test fun composer_longDraft_buttonsAtBottom() {
        val long = "Мама, мы выезжаем в субботу утром, будем к обеду. Купить что-нибудь по дороге? Хлеб, молоко, яблоки."
        compose.setContent { OtterTheme(ThemeMode.LIGHT) { MessageComposer(long, false, {}, {}) } }
        val fieldBottom = compose.bounds("composer_field").bottom
        val bottoms = listOf("composer_attach", "composer_camera", "composer_send").map { compose.bounds(it).bottom }
        bottoms.forEach { near(it, bottoms[0]); assertTrue(fieldBottom - it <= 4.dp && it <= fieldBottom + 0.5.dp) }
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/m14_composer_4lines.png")
    }
```
  plus tests for the notice (`TextAlign` checked by screenshot + `assert(hasText(...))`), file states (render
  `FileBubble` in each state with the same name; compare `bounds("file_name").left`), undecryptable chip centre,
  message info at font 1.3 (`onNodeWithText(longName).fetchSemanticsNode().layoutInfo` – assert `maxLines` via the
  screenshot and that the name node's width ≥ 120 dp).
- [ ] **Step 2: Run** → FAIL (tags missing / camera inside the field).
- [ ] **Step 3: Composer.** Replace the `TextField`'s `trailingIcon` with a sibling camera button; make the field 48 dp minimum:

```kotlin
        TextField(
            value = text, onValueChange = onText,
            placeholder = { Text(stringResource(R.string.conv_message_hint)) },
            minLines = 1, maxLines = 5,
            shape = RoundedCornerShape(Dimens.inputRadius),
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
            colors = /* unchanged */,
            modifier = Modifier.weight(1f).heightIn(min = Dimens.minTouch).testTag("composer_field"),
        )
        IconButton(onClick = onTakePhoto, modifier = Modifier.size(Dimens.minTouch).testTag("composer_camera")) {
            Icon(Icons.Outlined.PhotoCamera, contentDescription = stringResource(R.string.conv_take_photo),
                tint = MaterialTheme.colorScheme.onSurfaceVariant)
        }
```
  Tag the 📎 `IconButton` `composer_attach` and the send button `composer_send`. M3 `TextField` has a 56 dp internal
  minimum: if the bounds test still shows a 56 dp field, use `BasicTextField` with
  `TextFieldDefaults.DecorationBox(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 13.dp), …)` (keep the
  placeholder, colours and shape) so the one-line field is exactly 48 dp; update the KDoc (camera no longer a trailing icon).
- [ ] **Step 4: Notice.** In `ComposerNotice` add `textAlign = TextAlign.Center` to its `Text`.
- [ ] **Step 5: File bubble.** Put the leading visual in one fixed slot for every state:
  `Box(Modifier.size(48.dp).testTag("file_tile"), contentAlignment = Alignment.Center) { /* round button OR 44 dp type tile */ }`
  and drop `minimumInteractiveComponentSize()` from the round button (the 48 dp slot is the touch target). The row
  holding tile + texts uses `verticalAlignment = Alignment.Top`; the tile gets `Modifier.padding(top = 2.dp)` so its
  centre meets the first line in the single-line case; tag the name `file_name`.
- [ ] **Step 6: Undecryptable.** In `MessageBubble`, render the undecryptable/system branch with the same chip as
  `SystemEventChip` (centred in the list row, `fillMaxWidth()` + `wrapContentWidth(Alignment.CenterHorizontally)`,
  no time column), tag `undecryptable_chip`. Keep its existing text and TalkBack label.
- [ ] **Step 7: Message info.** Row: name `Text(name, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))`,
  spacer 12 dp, state `Text(state, modifier = Modifier.widthIn(max = 160.dp), textAlign = TextAlign.End)`.
- [ ] **Step 8: Run** the Verify command and the whole module `$G :feature:conversation:testDebugUnitTest` → PASS. Look at the PNGs.
- [ ] **Step 9: Commit** `oc -am "align: composer axis, notice, file bubble slot, undecryptable chip, message info (D160)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`

---

### Task 6: Alignment — group info, new chat, call screen (items 8–10, 13–15)

**Goal:** Centred group name, one text line in group/new-chat lists, call buttons on one grid.

**Files:**
- Modify: `feature/groups/.../GroupInfoScreen.kt:97-150` (+ `MemberRow`), `feature/chats/.../NewChatScreen.kt:75-120`, `feature/calls/.../CallScreen.kt:150-185`
- Test: `feature/groups/src/test/.../AlignmentGroupTest.kt`, `feature/chats/src/test/.../AlignmentNewChatTest.kt`, `feature/calls/src/test/.../AlignmentCallTest.kt`

**Acceptance Criteria:**
- [ ] Group name centre x = avatar centre x ± 1 dp with the pencil shown (admin).
- [ ] Group info: «Добавить участников», member names and «Покинуть группу» text start x equal ± 0.5 dp (68 dp).
- [ ] New chat: «Новая группа», «Пригласить в семью» and contact names start at the same x (76 dp); empty catalog uses `OtterEmptyState` (centred); search label one line with ellipsis at font 1.3 / 360 dp.
- [ ] Call (in call, audio, camera available, no switch): camera centre x = mute centre x, saver centre x = speaker centre x (± 1 dp); with switch: switch centre = hang-up centre.
- [ ] Roborazzi images `m14_group_admin`, `m14_newchat`, `m14_newchat_empty`, `m14_newchat_fs13`, `m14_call_audio`, `m14_call_video_switch`.

**Verify:** `$G :feature:groups:testDebugUnitTest --tests '*AlignmentGroupTest*'`, then `:feature:chats:… --tests '*AlignmentNewChatTest*'`, then `:feature:calls:… --tests '*AlignmentCallTest*'` (one after another) → all BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: Failing tests** using the data-only composables of each screen (if a screen builds its view model
  inside, first split it into `XxxRoute` (VM) + `XxxScreen(state, callbacks)` without changing behaviour — same
  pattern as `ConversationScreen`/`ConversationRoute`). Tags: `group_avatar`, `group_name`, `row_text` (every row's
  first text), `call_cell_0..5`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Group header** — centre the name alone and hang the pencil to its right without moving it:

```kotlin
                    Box(contentAlignment = Alignment.Center) {
                        // equal 48 dp padding on both sides keeps the name centred; the pencil sits in the right one
                        Text(ui.name, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center,
                            modifier = Modifier.padding(horizontal = Dimens.minTouch).semantics { heading() }.testTag("group_name"))
                        if (ui.iAmAdmin) IconButton(onClick = { renaming = true }, modifier = Modifier.align(Alignment.CenterEnd)) {
                            Icon(Icons.Outlined.Edit, contentDescription = stringResource(R.string.group_rename))
                        }
                    }
```
- [ ] **Step 4: List rows with one text line** — add to `core/ui/.../components/` a shared slot and use it:

```kotlin
/** D160: a leading icon in a slot as wide as the list's avatars, so icon rows and avatar rows start text on one line. */
@Composable
fun LeadingSlot(size: Dp, tint: Color? = null, content: @Composable () -> Unit) {
    Box(Modifier.size(size).then(if (tint != null) Modifier.background(tint, CircleShape) else Modifier),
        contentAlignment = Alignment.Center) { content() }
}
```
  Group info: «Добавить участников» and «Покинуть группу» → `Row { LeadingSlot(40.dp) { Icon(...) }; Spacer(12.dp); Text(...) }`
  (padding 16 dp, min height `Dimens.settingsRowMin`), member rows already 40 dp avatar + 12 dp. New chat: the two
  action rows → `LeadingSlot(48.dp, tint = MaterialTheme.colorScheme.primaryContainer) { Icon(tint = onPrimaryContainer) }`
  + 12 dp gap, same height as contact rows. Empty catalog → `OtterEmptyState(stringResource(...))`. Search field
  label → `Text(label, maxLines = 1, overflow = TextOverflow.Ellipsis)`.
- [ ] **Step 5: Call grid** — replace both `SpaceEvenly` rows with one 3-column grid when in a call:

```kotlin
@Composable
private fun ButtonGrid(top: List<(@Composable () -> Unit)?>, bottom: List<@Composable () -> Unit>) {
    Column(Modifier.fillMaxWidth().padding(bottom = Dimens.s32), verticalArrangement = Arrangement.spacedBy(Dimens.s24)) {
        if (top.any { it != null }) Row(Modifier.fillMaxWidth()) {
            top.forEachIndexed { i, c -> Box(Modifier.weight(1f).testTag("call_cell_$i"), contentAlignment = Alignment.Center) { c?.invoke() } }
        }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            bottom.forEachIndexed { i, c -> Box(Modifier.weight(1f).testTag("call_cell_${i + 3}"), contentAlignment = Alignment.Center) { c() } }
        }
    }
}
```
  In-call: `top = listOf(camera, switch-or-null, saver)` (only when `v.cameraButton != HIDDEN`), `bottom = listOf(mute, hangUp, speaker)`.
  Incoming keeps its two-button `SpaceEvenly` row (decline / accept) — not part of the grid.
- [ ] **Step 6: Run** the three Verify commands → PASS; look at the PNGs.
- [ ] **Step 7: Commit** `oc -am "align: group header and rows, new chat rows, call button grid (D160)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`

---

### Task 7: Alignment — shared components and settings (items 11, 12, 16–20)

**Goal:** Initials and status icons scale correctly; settings screens use one text line and one trailing gutter.

**Files:**
- Modify: `core/ui/.../components/OtterAvatar.kt:57`, `feature/chats/.../ChatListScreen.kt:~143`, `core/ui/.../components/DeliveryStatusIcon.kt:~66`, `core/ui/.../components/OtterSettingsRow.kt:~41`
- Modify: `feature/settings/.../SettingsScreen.kt:185-191`, `NotificationsScreen.kt:100-125`, `PhotoStorageScreen.kt:130-160`, `NetworkStatusScreen.kt:~232`, `AppLockScreen.kt:~302` (`SwitchRow` moves to `core/ui` if Notifications needs it)
- Test: `core/ui/src/test/.../AvatarScaleTest.kt`, `feature/settings/src/test/.../AlignmentSettingsTest.kt`

**Acceptance Criteria:**
- [ ] `OtterAvatar` initials text height identical (± 0.5 dp) at font scale 1.0 and 1.3 for sizes 32, 40, 48, 96 dp.
- [ ] Chat-list bell/tick/clock icons are `16.sp` converted to dp (grow with the font setting).
- [ ] Settings main: profile name x = 76 dp (48 avatar + 16 gutter + 12 gap); every other row's title x equal among themselves.
- [ ] Chevron glyph right edge and switch right edge within 1 dp of each other (16 dp gutter) on Settings and App lock.
- [ ] Notifications: all rows' text start x equal (icons added to the two switches: `Icons.Outlined.Notifications`, `Icons.Outlined.CloudSync`).
- [ ] Photo storage: radio rows and other rows' text start x equal. Network status: node cards' text start = icon-row text start.
- [ ] Roborazzi: `m14_avatars_fs10`, `m14_avatars_fs13`, `m14_settings`, `m14_notifications`, `m14_photostorage`, `m14_network`.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*AvatarScaleTest*'`, then `$G :feature:settings:testDebugUnitTest --tests '*AlignmentSettingsTest*'` → BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: Failing tests** (font-scale variant with `@Config(fontScale = 1.3f)`; tags `avatar_initials`, `row_text`, `row_trailing`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Avatar initials independent of the font setting:**

```kotlin
        Text(initials(name), color = Color(c.text), style = MaterialTheme.typography.labelLarge,
            fontSize = with(LocalDensity.current) { (size * 0.38f).toSp() },
            modifier = Modifier.testTag("avatar_initials"))
```
  (`Density.toSp(Dp)` divides by `fontScale`, and the text renderer multiplies by it again, so the initials are
  exactly `size * 0.38` dp at every font setting.)
- [ ] **Step 4: Status icons:** `val iconSize = with(LocalDensity.current) { 16.sp.toDp() }` and use it for the bell in
  `ChatListScreen` and the tick/clock in `DeliveryStatusIcon` (keep their vertical centring).
- [ ] **Step 5: Settings rows:** profile row spacer 16 → 12 dp. `OtterSettingsRow`: trailing chevron in a
  `Box(Modifier.size(24.dp).offset(x = 6.dp), contentAlignment = Alignment.CenterEnd)` so the glyph (inset ~6 dp in the
  Material icon) ends on the gutter; tag `row_trailing`; same tag on the `Switch` in `SwitchRow`. Move `SwitchRow(icon, …)`
  from `AppLockScreen` to `core/ui/.../components/SwitchRow.kt` (public) and use it in `NotificationsScreen` with the two
  icons above. Photo storage: give the non-radio rows the same start padding as the radio label column
  (`Modifier.padding(start = 56.dp)`), or put a 24 dp empty `LeadingSlot` + 16 dp gap. Network status `NodeCard`: a
  leading `Icons.Outlined.Dns` in a 24 dp slot + 16 dp gap.
- [ ] **Step 6: Run** both Verify commands, then `$G :feature:chats:testDebugUnitTest` (chat rows use the avatar) → PASS.
- [ ] **Step 7: Commit** `oc -am "align: initials and icons vs font size, settings text and trailing columns (D160)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`

---

### Task 8: Alignment — onboarding, phrase, restore, buttons, live map (items 21–25)

**Goal:** Number columns, centred button labels and centred progress/welcome blocks.

**Files:**
- Modify: `feature/settings/.../RecoveryPhraseScreen.kt:~131`, `feature/onboarding/.../PhraseScreen.kt:~32`, `RestoreScreens.kt` (word fields, progress), `RegisteringScreen.kt:37-40`, `WelcomeScreen.kt:26-29`, `OnboardingScaffold.kt:58-66`, `feature/location/.../LiveMapScreen.kt:~93`, location picker send button, `core/ui/.../components/PersonCard.kt`, backup buttons (`grep -rn "fillMaxWidth()" --include=*.kt feature core/ui | grep -n "Button("`)
- Create: `core/ui/src/main/kotlin/app/ottermsg/core/ui/components/PhraseGrid.kt`
- Test: `feature/onboarding/src/test/.../AlignmentOnboardingTest.kt` (add Roborazzi test dependency to `feature/onboarding/build.gradle.kts` like `feature/chats`), `core/ui/src/test/.../PhraseGridTest.kt`

**Acceptance Criteria:**
- [ ] `PhraseGrid(words)`: 2 columns, column-major (1–12 left, 13–24 right), number column 28 dp right-aligned tabular digits; word x equal for rows 9 and 10 (± 0.5 dp). Used by Settings phrase and onboarding phrase.
- [ ] Every full-width primary/secondary button label is `TextAlign.Center` (wrapped label centre x = button centre x ± 1 dp at font 1.3 / 360 dp).
- [ ] Welcome: title and body centred under the picture. Registering / restoring: progress block centred vertically and horizontally.
- [ ] Restore words: the number shows as a `prefix` inside every field (filled or empty).
- [ ] Live map: «Открыть в картах» label x = name x ± 1 dp.
- [ ] Roborazzi: `m14_phrase`, `m14_onb_phrase`, `m14_welcome_fs13`, `m14_registering`, `m14_restore_words`, `m14_livemap_card`.

**Verify:** `$G :core:ui:testDebugUnitTest --tests '*PhraseGridTest*'`, then `$G :feature:onboarding:testDebugUnitTest`, then `$G :feature:location:testDebugUnitTest` → BUILD SUCCESSFUL

**Steps:**

- [ ] **Step 1: `PhraseGrid.kt`:**

```kotlin
package app.ottermsg.core.ui.components

/** D160: recovery words in two columns, 1–12 left and 13–24 right; numbers right-aligned in a fixed column. */
@Composable
fun PhraseGrid(words: List<String>, modifier: Modifier = Modifier) {
    val half = (words.size + 1) / 2
    Row(modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Dimens.s16)) {
        for (col in 0..1) Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Dimens.s8)) {
            for (i in col * half until minOf(words.size, (col + 1) * half)) Row(verticalAlignment = Alignment.CenterVertically) {
                Text("${i + 1}.", modifier = Modifier.width(28.dp), textAlign = TextAlign.End,
                    style = MaterialTheme.typography.bodyLarge.copy(fontFeatureSettings = "tnum"),
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.width(Dimens.s8))
                Text(words[i], style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("phrase_word_$i"))
            }
        }
    }
}
```
  Test: render 24 words, assert `bounds("phrase_word_8").left == bounds("phrase_word_9").left` (± 0.5 dp) and that
  word 13 is in the right column (`left` > screen centre). Replace the two existing grids with `PhraseGrid`; keep any
  existing TalkBack reading (one node per word or the whole phrase as the screen had it).
- [ ] **Step 2: Buttons:** in `OnboardingScaffold.PrimaryButton/SecondaryButton` use `Text(text, textAlign = TextAlign.Center)`;
  apply the same to every other full-width `Button { Text(...) }` found by the grep in Files.
- [ ] **Step 3: Welcome / progress:** Welcome `Text`s get `textAlign = TextAlign.Center` and `Modifier.fillMaxWidth()`;
  the block uses `verticalArrangement = Arrangement.Center` inside the area above the buttons. Registering / restore
  progress: `Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally)`.
- [ ] **Step 4: Restore words:** `OutlinedTextField(..., prefix = { Text("${i + 1}.", color = onSurfaceVariant) }, label = null)`.
- [ ] **Step 5: Live map:** `TextButton(contentPadding = PaddingValues(horizontal = 0.dp, vertical = 8.dp))` for «Открыть в картах».
- [ ] **Step 6: Run** the Verify commands → PASS; look at the PNGs.
- [ ] **Step 7: Commit** `oc -am "align: phrase grid, centred button labels, welcome/progress, restore numbers, map link (D160)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`

---

### Task 9: Docs, news draft, manual test doc

**Goal:** D159/D160 recorded, guidelines carry the rules, roadmap/changelog updated, news and phone rows written.

**Files:**
- Modify: `docs-m14/00-decisions.md` (D159, D160 rows), `docs-m14/09-roadmap.md` (M14 row; M15 pins and M16 avatars rows "planned" with the owner choices from the spec), `docs-m14/10-otter-design-guidelines.md` (new section «Выравнивание (D160)» with the 7 rules; photo editor under the photo preview section)
- Modify: `otter-android-m14/CHANGELOG.md` (`## 0.17.0 (21) — <date> — M14 photo editor and alignment`)
- Create: `otter-android-m14/docs/m14-manual-test.md`

**Acceptance Criteria:**
- [ ] D159 row: «Photo editor (M14): crop (free, original, 1:1, 4:3, 3:4, 16:9), rotate 90° CCW, mirror; the editor stores only `PhotoEdit`; applied once to the full-resolution file at send time; edited photos carry no metadata; «Без сжатия» + edit = JPEG q95, long edge ≤ 4096, sent as an original photo without the strip question».
- [ ] D160 row: the 7 rules (spec Part B).
- [ ] Manual test doc lists the owner phone rows of Task 10 Step 6 with empty result columns.

**Verify:** `grep -n "D159\|D160" docs-m14/00-decisions.md` → two rows

**Steps:**

- [ ] **Step 1:** Write the doc edits (Russian UI names exactly as in the app).
- [ ] **Step 2:** `cd docs-m14 && oc -am "docs: M14 photo editor and alignment rules (D159, D160), app 0.17.0" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`;
  `cd ../otter-android-m14 && oc -am "docs: M14 changelog and manual test rows" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`.

---

### Task 10: Acceptance, checks, release build, handover, merge

**Goal:** Everything green, the signed 0.17.0 APK and news built and handed over without stopping; merge after the owner says "merge".

**Files:**
- Create: `otter-server/dist/otter-app_0.17.0.apk`, `otter-server/dist/news/0.17.0.md` (main checkout of otter-server; never delete anything in `dist/`)
- Create: `~/Documents/otter-private/releases/<date>-0.17.0.md`
- Modify: `docs-m14/superpowers/plans/2026-11-30-m14-photo-editor-and-alignment.md.tasks.json` (statuses)

**Acceptance Criteria:**
- [ ] Emulator (`m8_api34`, dev mesh in a scratch dir — never `otter-server/.dev-mesh`, never the owner's account): pick a photo → «Изменить» → 1:1, rotate, mirror → «Готово» → send; the receiver (`m8_api30`) shows the square, turned, mirrored photo; «Без сжатия» + edit sends without the strip dialog and the pulled file has no EXIF (`exiftool`); rotate the emulator inside the editor — the edit survives.
- [ ] `$G test lintDebug assembleDebug` → BUILD SUCCESSFUL (run alone); `scripts/secrets-check.sh` ok in otter-android and docs.
- [ ] After the merge (Step 7) the desktop app still compiles against the merged engine (`PhotoPrep` got a default method, nothing else shared changed): `cd otter-desktop && nice -n 15 ./gradlew --max-workers=4 compileKotlin` → BUILD SUCCESSFUL.
- [ ] Release APK + news + log handed over (Step 5) without asking.
- [ ] The owner tested on phones and said "merge".

**Verify:** the commands above.

**Steps:**

- [ ] **Step 1:** Emulator run as in the criteria; record commands and results in `otter-android-m14/docs/m14-manual-test.md`. No Gradle while emulators run.
- [ ] **Step 2:** Full checks one after another (`$G test lintDebug assembleDebug`, then secrets-check in both repos). Mark Tasks 0–10 completed in the `.tasks.json`; commit in docs-m14.
- [ ] **Step 3:** Remove the throwaway audit worktree (its PNGs are no longer needed; it was never committed):
  `git -C otter-android worktree remove --force ../otter-android-audit && git -C otter-android branch -D align-audit`.
- [ ] **Step 4:** Push the branches for safety: `git -C otter-android-m14 push -u origin m14-edit`, `git -C docs-m14 push -u origin m14-edit` (secrets-check first).
- [ ] **Step 5: Build the release — do NOT stop to ask** (owner 2026-11-28: finish all builds and hand over links):

```bash
cd ~/Documents/Projects/OttterMSG/otter-android-m14 && ln -s ../otter-android/release.jks release.jks && \
  JAVA_HOME=~/.gradle/jdks/eclipse_adoptium-21-amd64-linux.2 nice -n 15 ./gradlew --max-workers=4 \
  -PotterKeystore=../otter-android/keystore.properties assembleRelease; rm release.jks
cp app/build/outputs/apk/release/app-release.apk ../otter-server/dist/otter-app_0.17.0.apk
sha256sum ../otter-server/dist/otter-app_0.17.0.apk
apksigner verify --print-certs ../otter-server/dist/otter-app_0.17.0.apk | grep -m1 SHA-256   # must match the 0.15.0 release cert (bb8b806c…)
```
  If the keystore asks for a passphrase that is not in `keystore.properties`, stop and give the owner the exact
  command (passphrases are typed only in the owner's terminal). Server binaries are **not** rebuilt (no server change;
  nodes stay on 0.13.0). Write the news `otter-server/dist/news/0.17.0.md` (`## ru` / `## en`): «Фото перед отправкой
  можно обрезать, повернуть и отразить — кнопка «Изменить» в просмотре. Выровняли кнопки и тексты на многих экранах:
  поле ввода, звонок, информация о группе, настройки.» Save the release log in
  `~/Documents/otter-private/releases/<date>-0.17.0.md` (sha256, cert, commits, test results). **Hand over** to the
  owner, without waiting: full paths of the APK and the news file, the sha256, and the commands of Step 6.
- [ ] **Step 6: Owner rollout and phone test** (owner runs; never ssh yourself):

```bash
cd ~/Documents/Projects/OttterMSG/otter-server
deploy/release-apk.sh 0.17.0 dist/otter-app_0.17.0.apk
```
  Phone rows: (1) crop a gallery photo to 1:1, send — the other phone sees a square. (2) Rotate + mirror a camera shot,
  send. (3) «Без сжатия» + crop: no «Сжать / как есть» question; the receiver's saved photo has no location. (4)
  Reopen «Изменить» before sending — the previous edit is there; «Сбросить» brings back the whole photo. (5) Composer:
  📎, field, camera and send on one line; a long draft keeps the buttons at the bottom. (6) Group info: name centred
  under the picture. (7) A call: the camera/saver buttons stand over mute/speaker. (8) Settings and «Новая переписка»:
  texts start on one line. (9) Large font (Settings → Display → Font size max): initials stay inside the circles,
  buttons with two-line labels are centred.
- [ ] **Step 7: Merge only after the owner says "merge"** (standing rule; temporary worktrees):

```bash
cd ~/Documents/Projects/OttterMSG
for r in otter-android docs; do
  git -C $r fetch origin && git -C $r worktree add ../$r-merge origin/main --detach
  (cd $r-merge && git merge --no-ff --no-commit m14-edit && oc -m "Merge M14: photo editor and alignment pass (app 0.17.0)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && scripts/secrets-check.sh && git push origin HEAD:main)
  git -C $r worktree remove ../$r-merge
done
for r in otter-android docs; do git -C $r worktree remove ../$r-m14 && git -C $r branch -d m14-edit; done
for r in otter-android docs; do git -C $r pull --ff-only; done
(cd otter-desktop && nice -n 15 ./gradlew --max-workers=4 compileKotlin)   # desktop still builds against the merged engine
```
