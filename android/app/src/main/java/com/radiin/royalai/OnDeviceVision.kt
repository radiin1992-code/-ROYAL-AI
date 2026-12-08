package com.radiin.royalai

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import org.json.JSONArray
import org.json.JSONObject
import org.tensorflow.lite.DataType
import org.tensorflow.lite.Interpreter
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel
import java.security.MessageDigest
import java.util.concurrent.TimeUnit
import kotlin.math.max
import kotlin.math.min

/**
 * Local-only TFLite perception pipeline.
 *
 * Expected detector: Ultralytics YOLO detection export, float32 input [1,3,H,W]
 * or [1,H,W,3], output [1,4+C,N] / [1,N,4+C] (YOLOv8/11) or
 * [1,N,5+C] (YOLOv5-style objectness).
 * Expected hand model: float32 YOLO detector over the four-card hand crop.
 *
 * Missing, quantized, malformed, or low-confidence models fail closed.
 */
class OnDeviceVision(private val context: Context) {
    companion object {
        private const val DETECTOR = "royal_ai_detector.tflite"
        private const val HAND = "royal_ai_hand_detector.tflite"
        private const val TOWER = "royal_ai_tower_detector.tflite"
        private const val DETECTOR_CLASSES = "royal_ai_detector_classes.json"
        private const val HAND_CLASSES = "royal_ai_hand_classes.json"
        private const val TOWER_CLASSES = "royal_ai_tower_classes.json"
        private const val MODEL_MANIFEST = "royal_ai_model_manifest.json"
        private const val MODEL_SOURCE_REVISION = "a01f654b915db65015ab9000b324a22bb93a3b99"
        private const val DETECTOR_CONFIDENCE = 0.28f
        private const val HAND_CONFIDENCE = 0.30f
        private const val TOWER_CONFIDENCE = 0.30f
        private const val MAX_NMS_CANDIDATES = 400
        private const val NMS_IOU = 0.48f
        @Volatile private var assetCheckCache: Boolean? = null
        @Volatile var lastError: String = "Models have not been checked"
            private set

        @Synchronized
        fun hasRequiredAssets(context: Context): Boolean {
            assetCheckCache?.let { return it }
            val valid = try {
                val manifest = JSONObject(context.assets.open(MODEL_MANIFEST).bufferedReader().use { it.readText() })
                require(manifest.optInt("schema_version", -1) == 1) { "Unsupported model manifest schema" }
                require(manifest.optString("upstream_revision") == MODEL_SOURCE_REVISION) { "Model source revision does not match the reviewed pin" }
                val licenseFile = manifest.getString("license_file")
                require(sha256Asset(context, licenseFile) == manifest.getString("license_sha256")) { "Third-party license checksum mismatch" }
                val detectorNames = JSONArray(context.assets.open(DETECTOR_CLASSES).bufferedReader().use { it.readText() })
                val handNames = JSONArray(context.assets.open(HAND_CLASSES).bufferedReader().use { it.readText() })
                val towerNames = JSONArray(context.assets.open(TOWER_CLASSES).bufferedReader().use { it.readText() })
                require(detectorNames.length() >= 50) { "Troop detector manifest has " + detectorNames.length() + " classes; at least 50 are required" }
                require(handNames.length() >= 100) { "Hand manifest has " + handNames.length() + " canonical cards; at least 100 are required" }
                require(towerNames.length() >= 1) { "Tower detector manifest is empty" }
                validateUniqueNames(detectorNames, "Troop detector")
                validateUniqueNames(handNames, "Hand classifier")
                validateUniqueNames(towerNames, "Tower detector")
                validateManifestEntry(context, manifest, "troops", DETECTOR, DETECTOR_CLASSES, detectorNames, 50)
                validateManifestEntry(context, manifest, "cards", HAND, HAND_CLASSES, handNames, 100)
                validateManifestEntry(context, manifest, "towers", TOWER, TOWER_CLASSES, towerNames, 1)
                // Validate one interpreter at a time. Loading all three large
                // TFLite models together creates a high peak native-memory demand
                // and can crash low-memory phones while Accessibility is starting.
                fun validateOne(modelFile: String, labels: JSONArray) {
                    val interpreter = Interpreter(
                        mapAsset(context, modelFile),
                        Interpreter.Options().setNumThreads(1)
                    )
                    try {
                        require(interpreter.getInputTensor(0).dataType() == DataType.FLOAT32)
                        require(interpreter.getOutputTensor(0).dataType() == DataType.FLOAT32)
                        requireInputShape(interpreter)
                        require(interpreter.getOutputTensor(0).shape().size == 3)
                        requireYoloOutput(interpreter, labels.length())
                    } finally {
                        interpreter.close()
                    }
                }
                validateOne(DETECTOR, detectorNames)
                validateOne(HAND, handNames)
                validateOne(TOWER, towerNames)
                true
            } catch (error: Exception) {
                lastError = "Model validation failed: " + error.javaClass.simpleName + ": " + (error.message ?: "no details")
                false
            }
            assetCheckCache = valid
            if (valid) lastError = "Three TFLite models, manifests, hashes and tensor shapes passed; live recognition accuracy is not established by compatibility checks"
            return valid
        }

        private fun validateUniqueNames(names: JSONArray, description: String) {
            val values = (0 until names.length()).map { names.getString(it).trim().lowercase() }
            require(values.none { it.isBlank() }) { "$description contains an empty label" }
            require(values.toSet().size == values.size) { "$description contains duplicate labels" }
        }

        private fun validateManifestEntry(
            context: Context, manifest: JSONObject, key: String, modelFile: String,
            labelsFile: String, labels: JSONArray, minimumClasses: Int
        ) {
            val entry = manifest.getJSONObject("models").getJSONObject(key)
            require(entry.getString("source_revision") == MODEL_SOURCE_REVISION) { "$key checkpoint revision mismatch" }
            require(entry.getString("source_license") == "MIT") { "$key source license is not the reviewed MIT license" }
            require(entry.getString("model_file") == modelFile) { "$key model filename mismatch" }
            require(entry.getString("labels_file") == labelsFile) { "$key label filename mismatch" }
            require(entry.getInt("runtime_class_count") == labels.length()) { "$key class count does not match its label file" }
            require(labels.length() >= minimumClasses) { "$key has too few runtime labels" }
            require(entry.getString("model_sha256") == sha256Asset(context, modelFile)) { "$key model checksum mismatch" }
            require(entry.getString("labels_sha256") == sha256Asset(context, labelsFile)) { "$key label checksum mismatch" }
            require(entry.getString("smoke_inference") == "passed") { "$key TFLite smoke inference was not recorded as passed" }
        }

        private fun sha256Asset(context: Context, assetName: String): String {
            val digest = MessageDigest.getInstance("SHA-256")
            context.assets.open(assetName).use { input ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    digest.update(buffer, 0, count)
                }
            }
            return digest.digest().joinToString("") { (it.toInt() and 0xff).toString(16).padStart(2, '0') }
        }

        private fun requireInputShape(model: Interpreter) {
            val shape = model.getInputTensor(0).shape()
            require(shape.size == 4 && shape[0] == 1) { "Input must have batch-one rank-4 shape: ${shape.contentToString()}" }
            val channelsFirst = shape[1] == 3 && shape[2] > 0 && shape[3] > 0
            val channelsLast = shape[3] == 3 && shape[1] > 0 && shape[2] > 0
            require(channelsFirst || channelsLast) { "Input must be NCHW or NHWC RGB: ${shape.contentToString()}" }
        }

        private fun requireYoloOutput(model: Interpreter, classCount: Int) {
            val shape = model.getOutputTensor(0).shape()
            require(shape.size == 3 && shape[0] == 1)
            val a = shape[1]
            val b = shape[2]
            require(a == 4 + classCount || a == 5 + classCount ||
                    b == 4 + classCount || b == 5 + classCount)
        }

        private fun mapAsset(context: Context, name: String): MappedByteBuffer {
            val afd = context.assets.openFd(name)
            FileInputStream(afd.fileDescriptor).use { stream ->
                return stream.channel.map(FileChannel.MapMode.READ_ONLY, afd.startOffset, afd.declaredLength)
            }
        }
    }

    private data class Detection(
        val name: String, val confidence: Float,
        val left: Float, val top: Float, val right: Float, val bottom: Float
    ) {
        val cx get() = (left + right) / 2f
        val cy get() = (top + bottom) / 2f
    }

    private data class Letterbox(val bitmap: Bitmap, val scale: Float, val padX: Float, val padY: Float)
    private data class Geometry(val scale: Float, val padX: Float, val padY: Float)
    private var detector: Interpreter? = null
    private var handDetector: Interpreter? = null
    private var towerDetector: Interpreter? = null
    private var detectorNames: List<String> = emptyList()
    private var handNames: List<String> = emptyList()
    private var towerNames: List<String> = emptyList()
    private val textRecognizer by lazy { TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS) }

    @Synchronized
    fun close() {
        detector?.close()
        handDetector?.close()
        towerDetector?.close()
        detector = null
        handDetector = null
        towerDetector = null
    }

    @Synchronized
    fun analyze(frame: Bitmap): JSONObject? {
        if (!ScreenGeometry.isValidFrame(frame.width, frame.height)) {
            lastError = "Unsupported match screenshot dimensions; received ${frame.width}x${frame.height}"
            return null
        }

        // Each perception subsystem is isolated. A missed hand must not prevent
        // arena, tower, or HUD diagnostics from being returned for this frame.
        val errors = JSONArray()
        val sectionStatus = JSONObject()

        val handRecognition = runCatching {
            ensureHandModel()
            classifyHand(frame, handDetector ?: error("Hand model unavailable"))
        }.onFailure {
            errors.put("hand: ${it.javaClass.simpleName}: ${it.message ?: "unavailable"}")
        }.getOrNull()
        val recognizedHandCount = handRecognition?.count { it.card != null } ?: 0
        sectionStatus.put("hand", if (recognizedHandCount == 4) "ok" else "unavailable")
        if (handRecognition != null && recognizedHandCount < 4) {
            errors.put("hand: recognized $recognizedHandCount of 4 card slots; unknown slots are not guessed")
        }
        val handSlots = JSONArray()
        val handConfidences = JSONArray()
        for (index in 0 until 4) {
            val item = handRecognition?.getOrNull(index)
            handSlots.put(item?.card ?: JSONObject.NULL)
            handConfidences.put(item?.confidence?.toDouble() ?: 0.0)
        }

        val troopResult = runCatching {
            ensureDetectorModel()
            detectArena(frame, detector ?: error("Troop model unavailable"))
        }
        troopResult.exceptionOrNull()?.let {
            errors.put("troops: ${it.javaClass.simpleName}: ${it.message ?: "unavailable"}")
        }
        val detections = troopResult.getOrDefault(emptyList())
        sectionStatus.put("troops", if (troopResult.isSuccess) "ok" else "error")

        val towerResult = runCatching {
            ensureTowerModel()
            detectObjects(frame, towerDetector ?: error("Tower model unavailable"), towerNames, TOWER_CONFIDENCE)
        }
        towerResult.exceptionOrNull()?.let {
            errors.put("towers: ${it.javaClass.simpleName}: ${it.message ?: "unavailable"}")
        }
        val towerDetections = towerResult.getOrDefault(emptyList())
        sectionStatus.put("towers", if (towerResult.isSuccess) "ok" else "error")

        val units = JSONArray()
        for (d in detections) {
            val y = d.cy
            if (y < 0.08f || y > 0.82f) continue
            val rawName = canonicalKey(d.name)
            val side = when {
                rawName.startsWith("ally_") -> "blue"
                rawName.startsWith("enemy_") -> "red"
                else -> inferSideFromHealthBar(frame, d) ?: continue
            }
            units.put(JSONObject().apply {
                put("name", normalizeUnitName(rawName))
                put("side", side)
                put("lane", if (d.cx < 0.5f) "left" else "right")
                put("progress", if (side == "blue") 1f - y else y)
                put("screen_x", d.cx.toDouble())
                put("screen_y", d.cy.toDouble())
                put("confidence", d.confidence.toDouble())
            })
        }

        val visibleTowers = JSONArray()
        for (d in towerDetections) {
            if (d.cy < 0.08f || d.cy > 0.92f) continue
            val rawName = canonicalKey(d.name)
            val side = when {
                rawName.startsWith("ally_") || rawName.startsWith("blue_") -> "blue"
                rawName.startsWith("enemy_") || rawName.startsWith("red_") -> "red"
                else -> null
            }
            val type = when {
                rawName.contains("king") -> "king"
                rawName.contains("princess") -> "princess"
                else -> "unknown"
            }
            visibleTowers.put(JSONObject().apply {
                put("name", rawName)
                put("type", type)
                put("side", side ?: JSONObject.NULL)
                put("screen_x", d.cx.toDouble())
                put("screen_y", d.cy.toDouble())
                put("confidence", d.confidence.toDouble())
                put("hp", JSONObject.NULL)
            })
        }

        val hud = runCatching { readHud(frame) }.onFailure {
            errors.put("hud: ${it.javaClass.simpleName}: ${it.message ?: "unavailable"}")
        }.getOrNull()
        if (hud?.second == null) errors.put("timer: unreadable")
        if (hud?.first == null) errors.put("elixir: unreadable")
        sectionStatus.put("hud", if (hud != null) "partial_or_ok" else "error")
        sectionStatus.put("timer", if (hud?.second != null) "ok" else "unavailable")
        sectionStatus.put("elixir", if (hud?.first != null) "estimated" else "unavailable")

        val timer = hud?.second
        val confidence = (detections + towerDetections).maxOfOrNull { it.confidence } ?: 0f
        val result = JSONObject().apply {
            put("schema_version", 1)
            put("observed_at_ms", System.currentTimeMillis())
            put("screen_width", frame.width)
            put("screen_height", frame.height)
            put("orientation", "landscape")
            put("match_phase", when {
                timer == null -> "unknown"
                timer > 120 -> "opening"
                timer > 60 -> "normal"
                timer > 0 -> "double_elixir"
                else -> "overtime_or_finished"
            })
            put("hand_slots", handSlots)
            put("hand_slot_confidences", handConfidences)
            put("available_cards", JSONArray((0 until handSlots.length()).mapNotNull {
                val value = handSlots.optString(it, "")
                value.takeIf { card -> card.isNotBlank() && card != "null" }
            }))
            put("units", units)
            put("towers", visibleTowers)
            put("player_side", "blue")
            put("elixir", hud?.first ?: JSONObject.NULL)
            put("timer_seconds", timer ?: JSONObject.NULL)
            put("vision_confidence", confidence.toDouble())
            put("section_status", sectionStatus)
            put("analysis_errors", errors)
            put("recommendation_ready", recognizedHandCount == 4 &&
                hud?.first != null && timer != null)
        }
        lastError = if (errors.length() == 0) {
            "Frame analyzed; model confidence still requires real-match validation"
        } else {
            (0 until errors.length()).joinToString(" | ") { errors.optString(it) }
        }
        return result
    }

    private fun ensureDetectorModel() {
        if (detector != null) return
        detectorNames = readNames(DETECTOR_CLASSES)
        require(detectorNames.isNotEmpty()) { "Troop label manifest is empty" }
        detector = createValidatedModel(DETECTOR, detectorNames)
    }

    private fun ensureHandModel() {
        if (handDetector != null) return
        handNames = readNames(HAND_CLASSES)
        require(handNames.isNotEmpty()) { "Hand label manifest is empty" }
        handDetector = createValidatedModel(HAND, handNames)
    }

    private fun ensureTowerModel() {
        if (towerDetector != null) return
        towerNames = readNames(TOWER_CLASSES)
        require(towerNames.isNotEmpty()) { "Tower label manifest is empty" }
        towerDetector = createValidatedModel(TOWER, towerNames)
    }

    private fun createValidatedModel(file: String, labels: List<String>): Interpreter {
        val model = Interpreter(loadAsset(file), Interpreter.Options().setNumThreads(1))
        try {
            validateFloatModel(model)
            require(model.getInputTensor(0).shape().size == 4)
            requireYoloOutput(model, labels.size)
            return model
        } catch (error: Exception) {
            model.close()
            throw error
        }
    }

    private fun ensureModels() {
        ensureDetectorModel()
        ensureHandModel()
        ensureTowerModel()
    }

    private fun readNames(asset: String): List<String> {
        val text = context.assets.open(asset).bufferedReader().use { it.readText() }
        val json = JSONArray(text)
        return (0 until json.length()).map { json.getString(it) }
    }

    private fun loadAsset(name: String): MappedByteBuffer {
        val afd = context.assets.openFd(name)
        FileInputStream(afd.fileDescriptor).use { stream ->
            return stream.channel.map(FileChannel.MapMode.READ_ONLY, afd.startOffset, afd.declaredLength)
        }
    }

    private fun validateFloatModel(model: Interpreter) {
        require(model.getInputTensor(0).dataType() == DataType.FLOAT32)
        require(model.getOutputTensor(0).dataType() == DataType.FLOAT32)
    }


    /** Require a legible match clock; elixir is nullable and blocks strategy when unreadable. */
    private fun readHud(frame: Bitmap): Pair<Int?, Int?> {
        val result = Tasks.await(textRecognizer.process(InputImage.fromBitmap(frame, 0)), 1500, TimeUnit.MILLISECONDS)
        var seconds: Int? = null
        val elixir = readElixirBar(frame)
        val timerPattern = Regex("\\b([0-2]?\\d):([0-5]\\d)\\b")
        for (block in result.textBlocks) {
            for (line in block.lines) {
                val box = line.boundingBox ?: continue
                val value = line.text.trim()
                val timer = timerPattern.find(value)
                if (timer != null &&
                    box.centerX() in (frame.width * 0.30f).toInt()..(frame.width * 0.70f).toInt() &&
                    box.centerY() < (frame.height * 0.25f).toInt()) {
                    val mins = timer.groupValues[1].toIntOrNull()
                    val secs = timer.groupValues[2].toIntOrNull()
                    if (mins != null && secs != null) seconds = mins * 60 + secs
                }
            }
        }
        return Pair(elixir, seconds)
    }

    /**
     * Read the elixir meter by its pink filled segment. OCR is unreliable for
     * this tiny HUD element; the bar is a direct visual measurement.
     */
    private fun readElixirBar(frame: Bitmap): Int? {
        if (frame.width < 500 || frame.height < 250) return null

        // Clash Royale's elixir meter is in the lower-left HUD, beside the
        // four-card hand. The previous implementation sampled x=28.5%-95.5%,
        // which mostly covered the card art and could never reliably measure
        // elixir. Search only the dedicated lower-left HUD area instead.
        val x0 = (frame.width * 0.025f).toInt().coerceIn(0, frame.width - 1)
        val x1 = (frame.width * 0.285f).toInt().coerceIn(x0 + 1, frame.width)
        val y0 = (frame.height * 0.875f).toInt().coerceIn(0, frame.height - 1)
        val y1 = (frame.height * 0.985f).toInt().coerceIn(y0 + 1, frame.height)

        var firstFilled = -1
        var lastFilled = -1
        var filledColumns = 0
        val sampledColumns = 96
        for (column in 0 until sampledColumns) {
            val x = x0 + ((x1 - x0 - 1) * column / (sampledColumns - 1))
            var magentaSamples = 0
            for (row in 0 until 9) {
                val y = y0 + ((y1 - y0 - 1) * row / 8)
                val color = frame.getPixel(x, y)
                val r = Color.red(color)
                val g = Color.green(color)
                val b = Color.blue(color)
                if (r > 135 && b > 105 && r > g * 1.22f && b > g * 1.12f) {
                    magentaSamples++
                }
            }
            if (magentaSamples >= 2) {
                if (firstFilled < 0) firstFilled = column
                lastFilled = column
                filledColumns++
            }
        }
        if (filledColumns < 5 || firstFilled < 0 || lastFilled < firstFilled) return null

        // Normalize the detected horizontal fill span against the HUD width.
        // Keep a conservative clamp; this is a visual estimate, not OCR.
        val span = (lastFilled - firstFilled + 1).toFloat() / sampledColumns
        val ratio = (span / 0.78f).coerceIn(0f, 1f)
        if (!ratio.isFinite()) return null
        return kotlin.math.round(ratio * 10f).toInt().coerceIn(0, 10)
    }

    /**
     * Run the card-bar detector over the bottom hand region and assign detections
     * to the four known card slots. Ambiguous/missing slots remain null.
     */
    private data class HandRecognition(val card: String?, val confidence: Float)

    private fun classifyHand(frame: Bitmap, model: Interpreter): List<HandRecognition> {
        val top = (frame.height * 0.755f).toInt().coerceIn(0, frame.height - 1)
        val crop = Bitmap.createBitmap(frame, 0, top, frame.width, frame.height - top)
        val detections = try {
            detectObjects(crop, model, handNames, HAND_CONFIDENCE)
        } finally {
            crop.recycle()
        }
        val centers = listOf(0.311f, 0.498f, 0.687f, 0.875f)
        val candidates = detections
            .filter { it.cy in 0.10f..0.95f }
            .map {
                HandSlotAssignment.Candidate(
                    x = it.cx,
                    card = canonicalCardName(it.name),
                    confidence = it.confidence
                )
            }
        val assigned = HandSlotAssignment.assign(candidates, centers, 0.105f)
        return assigned.map { candidate ->
            HandRecognition(candidate?.card, candidate?.confidence ?: 0f)
        }
    }

    /**
     * Verify the selected card visually before placing it. In Clash Royale a
     * selected card is lifted above its normal hand-row position. Unknown
     * detections return null so the service aborts instead of placing blindly.
     */
    @Synchronized
    fun isCardSelected(frame: Bitmap, slot: Int, expectedCard: String): Boolean? {
        if (slot !in 0..3 || !ScreenGeometry.isValidFrame(frame.width, frame.height)) return null
        return try {
            ensureHandModel()
            val model = handDetector ?: return null
            val top = (frame.height * 0.755f).toInt().coerceIn(0, frame.height - 1)
            val crop = Bitmap.createBitmap(frame, 0, top, frame.width, frame.height - top)
            val detections = try {
                detectObjects(crop, model, handNames, HAND_CONFIDENCE)
            } finally {
                crop.recycle()
            }
            val centers = floatArrayOf(0.311f, 0.498f, 0.687f, 0.875f)
            val expected = canonicalCardName(expectedCard)
            val match = detections
                .filter {
                    kotlin.math.abs(it.cx - centers[slot]) <= 0.105f &&
                    canonicalCardName(it.name) == expected
                }
                .maxByOrNull { it.confidence }
                ?: return null
            match.cy < 0.55f
        } catch (error: Exception) {
            lastError = "Card-selection verification failed: " + error.javaClass.simpleName + ": " + (error.message ?: "no details")
            null
        }
    }

    private fun detectArena(frame: Bitmap, model: Interpreter): List<Detection> =
        detectObjects(frame, model, detectorNames, DETECTOR_CONFIDENCE)

    private fun detectObjects(
        frame: Bitmap,
        model: Interpreter,
        classNames: List<String>,
        confidenceThreshold: Float
    ): List<Detection> {
        val shape = model.getInputTensor(0).shape()
        val height: Int
        val width: Int
        if (shape[1] == 3) { width = shape[3]; height = shape[2] }
        else { height = shape[1]; width = shape[2] }
        require(width > 0 && height > 0)
        val boxed = letterbox(frame, width, height)
        val input = try {
            imageTensor(boxed.bitmap, width, height, shape[1] == 3)
        } finally {
            boxed.bitmap.recycle()
        }
        val outTensor = model.getOutputTensor(0)
        val outShape = outTensor.shape()
        require(outShape.size == 3 && outShape[0] == 1)
        val raw = Array(1) { Array(outShape[1]) { FloatArray(outShape[2]) } }
        model.run(input, raw)

        val a = outShape[1]
        val b = outShape[2]
        val featureFirst = a in (4 + classNames.size)..(5 + classNames.size)
        val featureCount = if (featureFirst) a else b
        val anchors = if (featureFirst) b else a
        require(featureCount == 4 + classNames.size || featureCount == 5 + classNames.size)
        val hasObjectness = featureCount == 5 + classNames.size
        val candidates = ArrayList<Detection>()
        val lb = letterboxGeometry(frame.width, frame.height, width, height)
        for (i in 0 until anchors) {
            fun value(feature: Int): Float =
                if (featureFirst) raw[0][feature][i] else raw[0][i][feature]
            val cx = value(0)
            val cy = value(1)
            val bw = value(2)
            val bh = value(3)
            val objectness = if (hasObjectness) value(4) else 1f
            val classOffset = if (hasObjectness) 5 else 4
            var bestIndex = -1
            var bestScore = 0f
            for (c in classNames.indices) {
                val score = value(classOffset + c) * objectness
                if (score > bestScore) { bestScore = score; bestIndex = c }
            }
            if (bestIndex < 0 || bestScore < confidenceThreshold) continue

            val l = ((cx - bw / 2f) - lb.padX) / lb.scale / frame.width
            val t = ((cy - bh / 2f) - lb.padY) / lb.scale / frame.height
            val r = ((cx + bw / 2f) - lb.padX) / lb.scale / frame.width
            val bot = ((cy + bh / 2f) - lb.padY) / lb.scale / frame.height
            val box = Detection(classNames[bestIndex], bestScore,
                l.coerceIn(0f,1f), t.coerceIn(0f,1f),
                r.coerceIn(0f,1f), bot.coerceIn(0f,1f))
            if (box.right > box.left && box.bottom > box.top) candidates.add(box)
        }
        // Bound quadratic NMS work on mobile CPUs; retain the strongest
        // candidates before suppression rather than sorting thousands of boxes.
        val bounded = candidates.sortedByDescending { it.confidence }
            .take(MAX_NMS_CANDIDATES)
        return nonMaximumSuppression(bounded).take(80)
    }

    /**
     * Determine team ownership from the troop's health-bar color, not its
     * current arena half. This keeps a blue troop blue after it crosses the
     * river and prevents an enemy deployment from being counted twice.
     *
     * The scan is restricted to the narrow strip immediately above the
     * detected unit. Ambiguous/no-bar detections are intentionally rejected.
     */
    private fun inferSideFromHealthBar(frame: Bitmap, box: Detection): String? {
        val left = (box.left * frame.width).toInt().coerceIn(0, frame.width - 1)
        val right = (box.right * frame.width).toInt().coerceIn(left + 1, frame.width)
        val top = (box.top * frame.height).toInt().coerceIn(1, frame.height - 1)
        val boxHeight = ((box.bottom - box.top) * frame.height).toInt().coerceAtLeast(12)
        val scanTop = (top - boxHeight * 0.22f).toInt().coerceAtLeast(0)
        val scanBottom = (top + boxHeight * 0.025f).toInt().coerceAtMost(frame.height - 1)
        val scanWidth = right - left
        if (scanWidth < 8 || scanBottom < scanTop) return null

        var red = 0
        var blue = 0
        // Sample multiple rows to tolerate small detector-box offsets.
        val stepX = (scanWidth / 48).coerceAtLeast(1)
        val stepY = ((scanBottom - scanTop + 1) / 4).coerceAtLeast(1)
        for (y in scanTop..scanBottom step stepY) {
            for (x in left until right step stepX) {
                val color = frame.getPixel(x, y)
                val r = Color.red(color)
                val g = Color.green(color)
                val b = Color.blue(color)
                if (r > 145 && r > g * 1.30f && r > b * 1.18f) red++
                if (b > 125 && b > r * 1.12f && b > g * 1.08f) blue++
            }
        }
        val total = red + blue
        if (total < 3) return null
        return when {
            red >= blue * 1.8 && red >= 3 -> "red"
            blue >= red * 1.8 && blue >= 3 -> "blue"
            else -> null
        }
    }

    private fun letterboxGeometry(sw: Int, sh: Int, tw: Int, th: Int): Geometry {
        val scale = min(tw.toFloat() / sw, th.toFloat() / sh)
        return Geometry(scale, (tw - sw * scale) / 2f, (th - sh * scale) / 2f)
    }

    private fun letterbox(source: Bitmap, tw: Int, th: Int): Letterbox {
        val scale = min(tw.toFloat() / source.width, th.toFloat() / source.height)
        val nw = (source.width * scale).toInt().coerceAtLeast(1)
        val nh = (source.height * scale).toInt().coerceAtLeast(1)
        val px = (tw - nw) / 2f
        val py = (th - nh) / 2f
        val result = Bitmap.createBitmap(tw, th, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(result)
        canvas.drawColor(Color.rgb(114, 114, 114))
        val scaled = Bitmap.createScaledBitmap(source, nw, nh, true)
        try {
            canvas.drawBitmap(scaled, px, py, Paint(Paint.FILTER_BITMAP_FLAG))
        } finally {
            // Android may return the original Bitmap when no resize is needed.
            // Never recycle the caller-owned screenshot in that case.
            if (scaled !== source) scaled.recycle()
        }
        return Letterbox(result, scale, px, py)
    }

    private fun imageTensor(bitmap: Bitmap, width: Int, height: Int, channelsFirst: Boolean): ByteBuffer {
        val resized = if (bitmap.width == width && bitmap.height == height) bitmap else Bitmap.createScaledBitmap(bitmap, width, height, true)
        val pixels = IntArray(width * height)
        resized.getPixels(pixels, 0, width, 0, 0, width, height)
        if (resized !== bitmap) resized.recycle()
        val buffer = ByteBuffer.allocateDirect(width * height * 3 * 4).order(ByteOrder.nativeOrder())
        if (channelsFirst) {
            for (c in 0..2) for (pixel in pixels) {
                val v = when (c) { 0 -> Color.red(pixel); 1 -> Color.green(pixel); else -> Color.blue(pixel) }
                buffer.putFloat(v / 255f)
            }
        } else {
            for (pixel in pixels) {
                buffer.putFloat(Color.red(pixel) / 255f)
                buffer.putFloat(Color.green(pixel) / 255f)
                buffer.putFloat(Color.blue(pixel) / 255f)
            }
        }
        buffer.rewind()
        return buffer
    }

    private fun nonMaximumSuppression(items: List<Detection>): List<Detection> {
        val kept = ArrayList<Detection>()
        for (item in items.sortedByDescending { it.confidence }) {
            if (kept.none { it.name == item.name && iou(it, item) > NMS_IOU }) kept.add(item)
        }
        return kept
    }

    private fun iou(a: Detection, b: Detection): Float {
        val iw = max(0f, min(a.right,b.right)-max(a.left,b.left))
        val ih = max(0f, min(a.bottom,b.bottom)-max(a.top,b.top))
        val intersection = iw * ih
        val union = (a.right-a.left)*(a.bottom-a.top) + (b.right-b.left)*(b.bottom-b.top) - intersection
        return if (union <= 0f) 0f else intersection / union
    }

    private fun softmaxProbability(values: FloatArray, index: Int): Float {
        val maxValue = values.maxOrNull() ?: return 0f
        var total = 0.0
        for (value in values) total += kotlin.math.exp((value - maxValue).toDouble())
        val rawTotal = values.sum()
        if (rawTotal in 0.90f..1.10f && values.all { it in 0f..1f }) return values[index]
        return (kotlin.math.exp((values[index] - maxValue).toDouble()) / total).toFloat()
    }

    private fun normalizeUnitName(raw: String): String {
        var key = raw.removePrefix("ally_").removePrefix("enemy_")
        key = key.removeSuffix("_evolution").removeSuffix("_hero").removeSuffix("_evo")
        return when (key) {
            "hog" -> "hog_rider"
            "archer" -> "archers"
            "arrow" -> "arrows"
            "barbarian" -> "barbarians"
            "bat" -> "bats"
            "battleram" -> "battle_ram"
            "bombtower" -> "bomb_tower"
            "goblin" -> "goblins"
            "goblinbarrel" -> "goblin_barrel"
            "goblindrill" -> "goblin_drill"
            "elixirgolem" -> "elixir_golem"
            "electrogiant" -> "electro_giant"
            "cursedhog" -> "cursed_hog"
            "elixirpump" -> "elixir_collector"
            "golem_mini", "elixir_golem_big", "elixir_golem_medium", "elixir_golem_blob" -> "elixir_golem"
            "guard" -> "guards"
            "infernodragon" -> "inferno_dragon"
            "infernotower" -> "inferno_tower"
            "log" -> "the_log"
            "mightyminer" -> "mighty_miner"
            "mini_pekka", "mini_p_e_k_k_a" -> "mini_pekka"
            "p_e_k_k_a" -> "pekka"
            "minion" -> "minions"
            "motherwitch" -> "mother_witch"
            "royale_giant" -> "royal_giant"
            "royalghost" -> "royal_ghost"
            "royal_hog" -> "royal_hogs"
            "skeleton" -> "skeletons"
            "skeletonking" -> "skeleton_king"
            "spear_goblin" -> "spear_goblins"
            "tesla_hidden" -> "tesla"
            "wallbreaker", "wall_breaker" -> "wall_breakers"
            "xbow" -> "x_bow"
            "zappy" -> "zappies"
            "elite_barbarian" -> "elite_barbarians"
            "rascal_boy", "rascal_girl" -> "rascals"
            "phoenix_big" -> "phoenix"
            "skeleton_dragon" -> "skeleton_dragons"
            else -> key
        }
    }

    private fun canonicalKey(raw: String): String =
        raw.lowercase().replace(Regex("[^a-z0-9]+"), "_").trim('_')

    private fun canonicalCardName(raw: String): String =
        normalizeUnitName(canonicalKey(raw))
}
