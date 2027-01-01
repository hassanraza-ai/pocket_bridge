package ai.hassanraza.pocketbridge

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Protect the reconnect credential at rest with an app-private Android Keystore key. */
internal class TrustedPc(context: Context, name: String = "usb_tether") {
    private val prefs = context.getSharedPreferences(name, Context.MODE_PRIVATE)
    private val alias = "PocketBridge.$name.v1"
    private val store by lazy { KeyStore.getInstance("AndroidKeyStore").apply { load(null) } }
    private val valid = Regex("[a-f0-9]{64}")
    val saved get() = prefs.contains("sealed_v1") || prefs.contains("key")

    private fun existing(): SecretKey? = store.getKey(alias, null) as? SecretKey

    private fun generate(): SecretKey {
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(alias,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setKeySize(256)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .build())
        return generator.generateKey()
    }

    fun remember(value: String): Boolean {
        if (!valid.matches(value)) return false
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, existing() ?: generate())
            check(cipher.iv.size == 12)
            val data = cipher.iv + cipher.doFinal(value.toByteArray(Charsets.US_ASCII))
            check(prefs.edit().remove("key")
                .putString("sealed_v1", Base64.encodeToString(data, Base64.NO_WRAP)).commit())
            true
        } catch (_: Exception) {
            forget()
            false
        }
    }

    fun read(): String? {
        if (!saved) return null
        return try {
            val encoded = prefs.getString("sealed_v1", null)
            if (encoded == null) {
                val legacy = checkNotNull(prefs.getString("key", null))
                check(remember(legacy))
                legacy
            } else {
                val data = Base64.decode(encoded, Base64.NO_WRAP)
                check(data.size == 12 + 64 + 16)
                val cipher = Cipher.getInstance("AES/GCM/NoPadding")
                cipher.init(Cipher.DECRYPT_MODE, checkNotNull(existing()), GCMParameterSpec(128, data, 0, 12))
                val value = String(cipher.doFinal(data, 12, data.size - 12), Charsets.US_ASCII)
                check(valid.matches(value))
                value
            }
        } catch (_: Exception) {
            forget()
            null
        }
    }

    fun forget(): Boolean {
        val cleared = prefs.edit().clear().commit()
        return try {
            if (store.containsAlias(alias)) store.deleteEntry(alias)
            cleared
        } catch (_: Exception) {
            false
        }
    }
}
