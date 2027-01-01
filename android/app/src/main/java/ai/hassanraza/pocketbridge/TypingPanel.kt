package ai.hassanraza.pocketbridge

import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.text.InputFilter
import android.text.InputType
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView

/** A draft is local until Send. Never read the phone clipboard or preserve input state. */
internal class TypingPanel(context: Context, private val link: Link) : LinearLayout(context) {
    private val density = resources.displayMetrics.density
    private fun dp(n: Int) = (n * density).toInt()
    private val mint = Color.rgb(105, 232, 205)
    private val draft = EditText(context).apply {
        hint = "Type on your PC"
        contentDescription = "Text for PC"
        setTextColor(Color.WHITE)
        setHintTextColor(Color.rgb(159, 182, 196))
        isSaveEnabled = false
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        isSingleLine = true
        imeOptions = EditorInfo.IME_ACTION_DONE or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        filters = arrayOf(InputFilter.LengthFilter(97))
        setPadding(dp(12), dp(8), dp(8), dp(8))
    }
    private val feedback = TextView(context).apply {
        setTextColor(mint)
        textSize = 13f
        setPadding(dp(4), dp(6), dp(4), dp(8))
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        text = "Focus the PC window first. Send types one line. Enter is separate."
    }
    private val buttons = mutableListOf<Button>()

    private fun key(row: LinearLayout, label: String, primary: Boolean = false, action: () -> Unit) {
        val button = Button(context).apply {
            isAllCaps = false
            text = label
            textSize = if (label.length > 5) 12f else 15f
            minWidth = 0
            setPadding(0, 0, 0, 0)
            setTextColor(if (primary) Color.rgb(11, 37, 45) else Color.WHITE)
            background = GradientDrawable().apply {
                cornerRadius = dp(10).toFloat()
                setColor(if (primary) mint else Color.rgb(34, 57, 74))
            }
            setOnClickListener { action() }
        }
        buttons.add(button)
        row.addView(button, LayoutParams(0, dp(48), 1f).apply { setMargins(dp(2), dp(2), dp(2), dp(2)) })
    }

    private fun transmit(packet: ByteArray, clear: Boolean = false) {
        val sent = link.key(packet) {
                if (clear && Pad.text(draft.text.toString())?.contentEquals(packet) == true) draft.text.clear()
                buttons.forEach { it.isEnabled = true }
                feedback.text = if (clear) "Text sent to PC" else "Key sent to PC"
        }
        if (!sent) {
            feedback.text = "PC busy. Check the focused window and retry."
            return
        }
        buttons.forEach { it.isEnabled = false }
        feedback.text = "Sending…"
    }

    init {
        orientation = VERTICAL
        val send = LinearLayout(context)
        send.addView(draft, LayoutParams(0, dp(54), 3f))
        key(send, "Send", true) {
            val packet = Pad.text(draft.text.toString())
            if (packet == null) feedback.text = "Use 1–96 English letters, digits, spaces or ASCII symbols."
            else transmit(packet, true)
        }
        addView(send)
        addView(feedback)
        for (group in listOf(
            listOf("Esc" to 4, "Tab" to 3, "⌫" to 2, "Enter" to 1),
            listOf("←" to 5, "↑" to 7, "↓" to 8, "→" to 6),
            listOf("Home" to 10, "End" to 11, "PgUp" to 12, "PgDn" to 13, "Del" to 9),
            listOf("Select all" to 32, "Copy" to 33, "Cut" to 35, "Paste" to 34),
            listOf("Undo" to 36, "Find" to 37)
        )) {
            val row = LinearLayout(context)
            group.forEach { (label, code) -> key(row, label) { transmit(Pad.key(code)) } }
            addView(row)
        }
    }

    fun clearDraft() {
        draft.text.clear()
        draft.clearFocus()
    }
}
