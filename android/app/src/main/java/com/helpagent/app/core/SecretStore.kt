package com.helpagent.app.core

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.util.concurrent.ConcurrentHashMap
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Hardware-backed Android Keystore (AES-256-GCM) API key store with an in-memory
 * read-through cache for instant lookups with zero disk or IPC stalls.
 */
class SecretStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    private val cache = ConcurrentHashMap<String, String>()

    fun get(providerId: String = Providers.DEFAULT_ID): String {
        val id = providerId.ifBlank { Providers.DEFAULT_ID }
        cache[id]?.let { return it }
        val encoded = prefs.getString(keyName(id), null).orEmpty()
        if (encoded.isBlank()) {
            cache[id] = ""
            return ""
        }
        val decrypted = runCatching { decrypt(encoded) }.getOrDefault("").trim()
        cache[id] = decrypted
        return decrypted
    }

    fun set(value: String, providerId: String = Providers.DEFAULT_ID) {
        val id = providerId.ifBlank { Providers.DEFAULT_ID }
        val cleaned = value.trim()
        if (cleaned.isEmpty()) {
            clear(id)
            return
        }
        val encrypted = encrypt(cleaned)
        prefs.edit().putString(keyName(id), encrypted).apply()
        cache[id] = cleaned
    }

    fun clear(providerId: String = Providers.DEFAULT_ID) {
        val id = providerId.ifBlank { Providers.DEFAULT_ID }
        prefs.edit().remove(keyName(id)).apply()
        cache[id] = ""
    }

    fun stored(providerId: String = Providers.DEFAULT_ID): Boolean = get(providerId).isNotEmpty()

    fun masked(providerId: String = Providers.DEFAULT_ID): String {
        val value = get(providerId)
        if (value.isEmpty()) return ""
        if (value.length <= 10) return "••••••"
        return "${value.take(5)}…${value.takeLast(4)}"
    }

    private fun keyName(id: String) = "enc_api_key:$id"

    private fun getOrCreateKey(): SecretKey {
        val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
        val existing = keyStore.getEntry(KEY_ALIAS, null) as? KeyStore.SecretKeyEntry
        if (existing != null) return existing.secretKey

        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
        val spec = KeyGenParameterSpec.Builder(
            KEY_ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        generator.init(spec)
        return generator.generateKey()
    }

    private fun encrypt(plainText: String): String {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val iv = cipher.iv
        val cipherBytes = cipher.doFinal(plainText.toByteArray(StandardCharsets.UTF_8))
        val combined = ByteArray(1 + iv.size + cipherBytes.size)
        combined[0] = iv.size.toByte()
        System.arraycopy(iv, 0, combined, 1, iv.size)
        System.arraycopy(cipherBytes, 0, combined, 1 + iv.size, cipherBytes.size)
        return Base64.encodeToString(combined, Base64.NO_WRAP)
    }

    private fun decrypt(encoded: String): String {
        val combined = Base64.decode(encoded, Base64.NO_WRAP)
        if (combined.size < 14) return ""
        val ivLen = combined[0].toInt() and 0xFF
        if (combined.size <= 1 + ivLen) return ""
        val iv = combined.copyOfRange(1, 1 + ivLen)
        val cipherBytes = combined.copyOfRange(1 + ivLen, combined.size)
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
        return String(cipher.doFinal(cipherBytes), StandardCharsets.UTF_8)
    }

    companion object {
        private const val PREFS_NAME = "helpagent_keystore_secrets"
        private const val ANDROID_KEYSTORE = "AndroidKeyStore"
        private const val KEY_ALIAS = "helpagent_api_keys_v1"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
    }
}
