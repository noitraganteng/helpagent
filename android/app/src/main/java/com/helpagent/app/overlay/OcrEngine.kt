package com.helpagent.app.overlay

import android.graphics.Bitmap
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.TextRecognizer
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

data class OcrResult(
    val text: String,
    val lineCount: Int,
    val blockCount: Int,
)

/**
 * Lazy on-device ML Kit Text Recognition v2 wrapper.
 * Nothing leaves the device during OCR extraction.
 */
class OcrEngine {
    @Volatile
    private var recognizer: TextRecognizer? = null

    private fun getRecognizer(): TextRecognizer {
        return recognizer ?: synchronized(this) {
            recognizer ?: TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS).also {
                recognizer = it
            }
        }
    }

    suspend fun recognize(bitmap: Bitmap): OcrResult {
        val image = InputImage.fromBitmap(bitmap, 0)
        return suspendCancellableCoroutine { cont ->
            getRecognizer().process(image)
                .addOnSuccessListener { visionText ->
                    val lines = mutableListOf<String>()
                    for (block in visionText.textBlocks) {
                        val blockLines = block.lines.map { it.text.trim() }.filter { it.isNotEmpty() }
                        if (blockLines.isNotEmpty()) {
                            lines.add(blockLines.joinToString("\n"))
                        }
                    }
                    val full = lines.joinToString("\n\n").trim()
                    val totalLines = visionText.textBlocks.sumOf { it.lines.size }
                    if (cont.isActive) {
                        cont.resume(
                            OcrResult(
                                text = full,
                                lineCount = totalLines,
                                blockCount = visionText.textBlocks.size,
                            )
                        )
                    }
                }
                .addOnFailureListener { err ->
                    if (cont.isActive) cont.resumeWithException(err)
                }
        }
    }

    fun close() {
        synchronized(this) {
            recognizer?.close()
            recognizer = null
        }
    }
}
