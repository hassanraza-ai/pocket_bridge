package ai.hassanraza.pocketbridge

internal object Accessory {
    fun label(value: String?, index: Int): String {
        val name = value.orEmpty().replace(Regex("[^A-Za-z0-9 ._()-]"), "").trim().take(32)
        return if (name.isBlank() || name.matches(Regex("(?i)([0-9a-f]{2}[- .]?){6}")))
            "Accessory $index" else name
    }

    fun battery(data: ByteArray?): Int? =
        data?.singleOrNull()?.toUByte()?.toInt()?.takeIf { it <= 100 }
}
