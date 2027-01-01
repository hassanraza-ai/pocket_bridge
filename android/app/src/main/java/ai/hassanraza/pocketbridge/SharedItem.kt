package ai.hassanraza.pocketbridge

import android.net.Uri
import org.json.JSONObject
import java.security.MessageDigest

internal data class SharedItem(val kind: String, val name: String, val size: Long) {
    init {
        require(kind == "file" || kind == "text")
        require(size in 0..33554432L)
        require(kind != "text" || (name == "Text" && size in 1..4096L))
        require(name.isNotEmpty() && name.toByteArray().size <= 240 && name == name.trim(' ', '.'))
        require(name.none { it in "/\\:*?\"<>|" || it.category in listOf(CharCategory.CONTROL,
            CharCategory.FORMAT, CharCategory.PRIVATE_USE, CharCategory.UNASSIGNED) })
    }

    fun offer(): String = "offer:" + JSONObject().put("kind", kind).put("name", name).put("size", size)

    companion object {
        fun parse(value: String): SharedItem {
            require(value.length <= 2048)
            val data = JSONObject(value)
            require(data.length() == 3 && data.get("name") is String && data.get("kind") is String)
            require(data.get("size") is Int || data.get("size") is Long)
            return SharedItem(data.getString("kind"), data.getString("name"), data.getLong("size"))
        }
    }
}

internal data class ChosenFile(val item: SharedItem, val uri: Uri)
internal fun MessageDigest.result() = digest().joinToString("") { "%02x".format(it) }
