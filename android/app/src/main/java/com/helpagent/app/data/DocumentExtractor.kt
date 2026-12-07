package com.helpagent.app.data

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import android.util.Base64
import com.helpagent.app.core.PendingAttachment
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.nio.charset.StandardCharsets
import java.util.UUID

object DocumentExtractor {
    private const val MAX_CHARS_PER_FILE = 28_000
    private const val MAX_IMAGE_EDGE = 1600
    private const val JPEG_QUALITY = 82

    suspend fun readUri(context: Context, uri: Uri): Result<PendingAttachment> = withContext(Dispatchers.IO) {
        runCatching {
            val resolver = context.contentResolver
            val mime = resolver.getType(uri).orEmpty().lowercase()
            val name = queryDisplayName(context, uri) ?: uri.lastPathSegment ?: "attachment"

            if (mime.startsWith("image/") || name.lowercase().matches(Regex(".*\\.(png|jpe?g|webp|bmp)$"))) {
                val stream = resolver.openInputStream(uri)
                    ?: error("Could not open image.")
                val bitmap = stream.use { BitmapFactory.decodeStream(it) }
                    ?: error("Could not decode image.")
                try {
                    val dataUrl = bitmapToJpegDataUrl(bitmap)
                    val dims = "${bitmap.width}×${bitmap.height}"
                    PendingAttachment(
                        id = UUID.randomUUID().toString(),
                        kind = "image",
                        name = "$name ($dims)",
                        imageDataUrl = dataUrl,
                    )
                } finally {
                    bitmap.recycle()
                }
            } else {
                val stream = resolver.openInputStream(uri)
                    ?: error("Could not open document.")
                val bytes = stream.use { input ->
                    val maxBytes = 256 * 1024
                    val buffer = ByteArrayOutputStream()
                    val chunk = ByteArray(8192)
                    var total = 0
                    while (total < maxBytes) {
                        val read = input.read(chunk, 0, minOf(chunk.size, maxBytes - total))
                        if (read <= 0) break
                        buffer.write(chunk, 0, read)
                        total += read
                    }
                    buffer.toByteArray()
                }
                val rawText = String(bytes, StandardCharsets.UTF_8)
                    .replace("\u0000", "")
                    .trim()
                if (rawText.isEmpty()) error("No readable text found in $name.")
                val truncated = rawText.length > MAX_CHARS_PER_FILE
                val included = if (truncated) rawText.take(MAX_CHARS_PER_FILE) else rawText
                PendingAttachment(
                    id = UUID.randomUUID().toString(),
                    kind = "file",
                    name = name,
                    textContent = included,
                    includedChars = included.length,
                    truncated = truncated,
                )
            }
        }
    }

    fun bitmapToJpegDataUrl(bitmap: Bitmap, maxEdge: Int = MAX_IMAGE_EDGE, quality: Int = JPEG_QUALITY): String {
        val w = bitmap.width
        val h = bitmap.height
        val target = if (maxOf(w, h) > maxEdge && w > 0 && h > 0) {
            val scale = maxEdge.toFloat() / maxOf(w, h).toFloat()
            Bitmap.createScaledBitmap(
                bitmap,
                maxOf(1, (w * scale).toInt()),
                maxOf(1, (h * scale).toInt()),
                true,
            )
        } else {
            bitmap
        }
        return try {
            val out = ByteArrayOutputStream()
            target.compress(Bitmap.CompressFormat.JPEG, quality, out)
            val b64 = Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)
            "data:image/jpeg;base64,$b64"
        } finally {
            if (target !== bitmap) target.recycle()
        }
    }

    private fun queryDisplayName(context: Context, uri: Uri): String? {
        return runCatching {
            context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) c.getString(0) else null
            }
        }.getOrNull()
    }
}
