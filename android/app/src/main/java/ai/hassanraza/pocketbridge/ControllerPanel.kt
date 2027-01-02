package ai.hassanraza.pocketbridge

import android.content.Context
import android.graphics.Color
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import kotlin.math.min
import kotlin.math.roundToInt

/** Periodic full-state reports allow Linux to release a lost controller. */
internal class ControllerPanel(context: Context, private val send: (ByteArray) -> Unit) : LinearLayout(context) {
    private val density = resources.displayMetrics.density
    private var mode = ""
    private var mask = 0
    private var axes = 0 to 0
    private var threshold = .08f
    private var pen = InputReports.pen(false, 0f, 0f, 0f)
    private var contact = false
    private var pointer = -1
    private val heartbeat = object : Runnable {
        override fun run() {
            if (mode.isEmpty()) return
            report()
            postDelayed(this, 25)
        }
    }

    init {
        orientation = VERTICAL
        visibility = GONE
    }

    private fun report() {
        when (mode) {
            "game" -> send(InputReports.game(mask, axes.first, axes.second))
            "tablet" -> send(pen)
        }
    }

    fun begin(kind: String) {
        end()
        mode = kind
        visibility = VISIBLE
        if (kind == "game") game() else tablet()
        post(heartbeat)
    }

    fun neutral() {
        mask = 0
        axes = 0 to 0
        contact = false
        pointer = -1
        pen = InputReports.pen(false, 0f, 0f, 0f)
        report()
    }

    fun end() {
        removeCallbacks(heartbeat)
        mode = ""
        mask = 0
        axes = 0 to 0
        contact = false
        pointer = -1
        pen = InputReports.pen(false, 0f, 0f, 0f)
        removeAllViews()
        visibility = GONE
    }

    private fun surface(text: String, height: Int): TextView {
        val area = TextView(context).apply {
            this.text = text
            gravity = Gravity.CENTER
            setTextColor(Color.rgb(178, 227, 222))
            setBackgroundColor(Color.rgb(27, 58, 73))
        }
        addView(area, LayoutParams(-1, (density * height).roundToInt()))
        return area
    }

    private fun game() {
        val area = surface("Drag from the center to steer", 150)
        area.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN, MotionEvent.ACTION_MOVE -> {
                    view.parent.requestDisallowInterceptTouchEvent(true)
                    val radius = min(view.width, view.height) * .43f
                    axes = InputReports.stick((event.x - view.width / 2f) / radius,
                        (view.height / 2f - event.y) / radius, threshold)
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_POINTER_UP -> {
                    axes = 0 to 0
                    view.parent.requestDisallowInterceptTouchEvent(false)
                    report()
                }
            }
            true
        }
        for ((rowIndex, labels) in listOf(listOf("A", "B", "X", "Y"), listOf("LB", "RB", "LT", "RT")).withIndex()) {
            val row = LinearLayout(context)
            labels.forEachIndexed { index, label ->
                val bit = 1 shl (4 * rowIndex + index)
                val key = Button(context).apply {
                    text = label
                    setOnTouchListener { view, event ->
                        when (event.actionMasked) {
                            MotionEvent.ACTION_DOWN -> {
                                view.parent.requestDisallowInterceptTouchEvent(true)
                                mask = mask or bit
                                view.isPressed = true
                                report()
                            }
                            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                                mask = mask and bit.inv()
                                view.isPressed = false
                                report()
                            }
                        }
                        true
                    }
                }
                row.addView(key, LayoutParams(0, -2, 1f))
            }
            addView(row)
        }
        val caption = TextView(context).apply { text = "Stick dead zone" }
        addView(caption)
        addView(SeekBar(context).apply {
            contentDescription = "Stick dead zone"
            max = 30
            progress = (threshold * 100).roundToInt()
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                    threshold = value / 100f
                    caption.text = "Stick dead zone · $value%"
                }
                override fun onStartTrackingTouch(bar: SeekBar) {}
                override fun onStopTrackingTouch(bar: SeekBar) {}
            })
        })
    }

    private fun tablet() {
        val area = surface("Draw here · stylus pressure when available", 240)
        area.setOnTouchListener { view, event ->
            if (event.actionMasked == MotionEvent.ACTION_DOWN) {
                pointer = event.getPointerId(0)
                view.parent.requestDisallowInterceptTouchEvent(true)
            }
            val index = event.findPointerIndex(pointer)
            val release = event.actionMasked == MotionEvent.ACTION_CANCEL ||
                event.actionMasked == MotionEvent.ACTION_UP || index < 0 ||
                (event.actionMasked == MotionEvent.ACTION_POINTER_UP && event.actionIndex == index)
            if (release) {
                if (contact) {
                    pen = pen.copyOf().apply { this[1] = 0; this[6] = 0; this[7] = 0 }
                    report()
                }
                contact = false
                pointer = -1
                view.parent.requestDisallowInterceptTouchEvent(false)
            } else if (index >= 0) {
                val pressure = if (event.getToolType(index) == MotionEvent.TOOL_TYPE_STYLUS)
                    event.getPressure(index) else 1f
                pen = InputReports.pen(true, event.getX(index) / view.width, event.getY(index) / view.height, pressure)
                if (!contact) report()
                contact = true
            }
            true
        }
    }
}
