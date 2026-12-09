package com.radiin.royalai

import android.graphics.Bitmap
import org.tensorflow.lite.Interpreter

/**
 * Runs one already-loaded TFLite YOLO model against a frame. Model loading,
 * checksum validation, class-label provenance and interpreter lifetime remain
 * owned by the model manager; this class owns input/output tensor orchestration.
 */
class YoloModelRunner(
    private val preprocessor: YoloImagePreprocessor = YoloImagePreprocessor(),
    private val maxCandidates: Int = 400,
    private val maxResults: Int = 80,
    private val nmsIou: Float = 0.48f
) {
    fun detect(
        frame: Bitmap,
        model: Interpreter,
        classNames: List<String>,
        confidenceThreshold: Float
    ): List<VisionDetection> {
        require(!frame.isRecycled && frame.width > 0 && frame.height > 0)
        val shape = model.getInputTensor(0).shape()
        require(shape.size == 4 && shape[0] == 1) { "YOLO input must be batch-one rank four" }
        val channelsFirst = shape[1] == 3
        val inputHeight = if (channelsFirst) shape[2] else shape[1]
        val inputWidth = if (channelsFirst) shape[3] else shape[2]
        require(inputWidth > 0 && inputHeight > 0)
        val prepared = preprocessor.letterbox(frame, inputWidth, inputHeight)
        val input = try {
            preprocessor.toTensor(prepared.bitmap, inputWidth, inputHeight, channelsFirst)
        } finally {
            prepared.bitmap.recycle()
        }
        val outputShape = model.getOutputTensor(0).shape()
        require(outputShape.size == 3 && outputShape[0] == 1)
        val raw = Array(1) { Array(outputShape[1]) { FloatArray(outputShape[2]) } }
        model.run(input, raw)
        return YoloOutputDecoder.decode(
            raw = raw,
            outputShape = outputShape,
            classNames = classNames,
            confidenceThreshold = confidenceThreshold,
            frameWidth = frame.width,
            frameHeight = frame.height,
            inputWidth = inputWidth,
            inputHeight = inputHeight,
            scale = prepared.transform.scale,
            padX = prepared.transform.padX,
            padY = prepared.transform.padY,
            maxCandidates = maxCandidates,
            maxResults = maxResults,
            nmsIou = nmsIou
        )
    }
}
