package com.radiin.royalai

import android.content.Context
import org.json.JSONArray
import org.tensorflow.lite.DataType
import org.tensorflow.lite.Interpreter
import java.io.FileInputStream
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel

/**
 * Owns one coherent set of runtime model interpreters and their label maps.
 * A session is published only after every model has passed tensor validation.
 * Partial initialization is closed on failure.
 */
internal class VisionModelSession private constructor(
    val detector: Interpreter,
    val handDetector: Interpreter,
    val towerDetector: Interpreter,
    val detectorNames: List<String>,
    val handNames: List<String>,
    val towerNames: List<String>
) : AutoCloseable {
    override fun close() {
        runCatching { detector.close() }
        runCatching { handDetector.close() }
        runCatching { towerDetector.close() }
    }

    companion object {
        private const val DETECTOR = "royal_ai_detector.tflite"
        private const val HAND = "royal_ai_hand_detector.tflite"
        private const val TOWER = "royal_ai_tower_detector.tflite"
        private const val DETECTOR_CLASSES = "royal_ai_detector_classes.json"
        private const val HAND_CLASSES = "royal_ai_hand_classes.json"
        private const val TOWER_CLASSES = "royal_ai_tower_classes.json"

        fun load(context: Context): VisionModelSession {
            var detector: Interpreter? = null
            var hand: Interpreter? = null
            var tower: Interpreter? = null
            try {
                val detectorNames = readNames(context, DETECTOR_CLASSES)
                val handNames = readNames(context, HAND_CLASSES)
                val towerNames = readNames(context, TOWER_CLASSES)
                validateLabels(detectorNames, 50, "troop")
                validateLabels(handNames, 100, "hand")
                validateLabels(towerNames, 1, "tower")

                val options = Interpreter.Options().setNumThreads(2)
                detector = Interpreter(mapAsset(context, DETECTOR), options)
                hand = Interpreter(mapAsset(context, HAND), options)
                tower = Interpreter(mapAsset(context, TOWER), options)

                validateModel(detector, detectorNames.size, "troop")
                validateModel(hand, handNames.size, "hand")
                validateModel(tower, towerNames.size, "tower")

                return VisionModelSession(
                    detector, hand, tower, detectorNames, handNames, towerNames
                )
            } catch (error: Exception) {
                runCatching { detector?.close() }
                runCatching { hand?.close() }
                runCatching { tower?.close() }
                throw IllegalStateException(
                    "Unable to create a complete vision model session: ${error.message ?: error.javaClass.simpleName}",
                    error
                )
            }
        }

        internal fun validateLabels(labels: List<String>, minimum: Int, name: String) {
            require(labels.size >= minimum) { "$name model has too few labels: ${labels.size} < $minimum" }
            require(labels.none { it.isBlank() }) { "$name model contains a blank label" }
            require(labels.map { it.trim().lowercase() }.toSet().size == labels.size) {
                "$name model contains duplicate labels"
            }
        }

        private fun readNames(context: Context, asset: String): List<String> {
            val text = context.assets.open(asset).bufferedReader().use { it.readText() }
            val json = JSONArray(text)
            return (0 until json.length()).map { json.getString(it) }
        }

        private fun mapAsset(context: Context, name: String): MappedByteBuffer {
            context.assets.openFd(name).use { descriptor ->
                FileInputStream(descriptor.fileDescriptor).use { stream ->
                    return stream.channel.map(
                        FileChannel.MapMode.READ_ONLY,
                        descriptor.startOffset,
                        descriptor.declaredLength
                    )
                }
            }
        }

        private fun validateModel(model: Interpreter, classCount: Int, name: String) {
            require(model.getInputTensor(0).dataType() == DataType.FLOAT32) {
                "$name input tensor must be float32"
            }
            require(model.getOutputTensor(0).dataType() == DataType.FLOAT32) {
                "$name output tensor must be float32"
            }
            val input = model.getInputTensor(0).shape()
            require(input.size == 4 && input[0] == 1) {
                "$name input must be batch-one rank four: ${input.contentToString()}"
            }
            val output = model.getOutputTensor(0).shape()
            require(output.size == 3 && output[0] == 1) {
                "$name output must be batch-one rank three: ${output.contentToString()}"
            }
            require(
                output[1] == 4 + classCount || output[1] == 5 + classCount ||
                    output[2] == 4 + classCount || output[2] == 5 + classCount
            ) { "$name output class dimension does not match its label map" }
        }
    }
}
