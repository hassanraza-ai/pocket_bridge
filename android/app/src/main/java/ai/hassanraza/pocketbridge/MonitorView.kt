package ai.hassanraza.pocketbridge

import android.app.Activity
import android.app.Dialog
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Matrix
import android.view.WindowManager
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import okio.ByteString
import java.nio.ByteBuffer
import kotlin.math.min

/** Display-only, with a single decoded frame awaiting the next draw. */
internal class MonitorView(activity: Activity, stop: () -> Unit) {
    private val dialog = Dialog(activity, android.R.style.Theme_Material_NoActionBar_Fullscreen)
    private val image = ImageView(activity)
    private var rotated = false
    private var closed = false

    init {
        val panel = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.BLACK)
        }
        image.contentDescription = "Linux second monitor"
        image.scaleType = ImageView.ScaleType.MATRIX
        image.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> fit() }
        panel.addView(image, LinearLayout.LayoutParams(-1, 0, 1f))
        val bar = LinearLayout(activity)
        bar.addView(Button(activity).apply {
            text = "Rotate view"
            setOnClickListener { rotated = !rotated; fit() }
        }, LinearLayout.LayoutParams(0, -2, 1f))
        bar.addView(Button(activity).apply {
            text = "Stop display"
            setOnClickListener { stop() }
        }, LinearLayout.LayoutParams(0, -2, 1f))
        panel.addView(bar)
        dialog.setContentView(panel)
        dialog.window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE or
            WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        dialog.setOnCancelListener { stop() }
        dialog.setCanceledOnTouchOutside(false)
    }

    private fun fit() {
        val source = image.drawable ?: return
        if (image.width <= 0 || image.height <= 0) return
        val w = source.intrinsicWidth.toFloat()
        val h = source.intrinsicHeight.toFloat()
        val ratio = if (rotated) min(image.width / h, image.height / w)
                    else min(image.width / w, image.height / h)
        image.imageMatrix = Matrix().apply {
            postTranslate(-w / 2, -h / 2)
            if (rotated) postRotate(90f)
            postScale(ratio, ratio)
            postTranslate(image.width / 2f, image.height / 2f)
        }
    }

    fun showFrame(bitmap: Bitmap, ready: () -> Unit) {
        if (closed) return
        if (!dialog.isShowing) dialog.show()
        image.setImageBitmap(bitmap)
        fit()
        image.postOnAnimation { if (!closed) ready() }
    }

    fun close() {
        closed = true
        image.setImageDrawable(null)
        dialog.dismiss()
    }

    companion object {
        fun decode(packet: ByteString, sequence: Int): Bitmap? {
            if (packet.size !in 8..524293 || packet[0].toInt() != 12) return null
            val bytes = packet.toByteArray()
            if (ByteBuffer.wrap(bytes, 1, 4).int != sequence) return null
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeByteArray(bytes, 5, bytes.size - 5, bounds)
            if (bounds.outMimeType != "image/jpeg" ||
                (bounds.outWidth to bounds.outHeight) !in setOf(1280 to 720, 720 to 1280, 960 to 540)) return null
            return BitmapFactory.decodeByteArray(bytes, 5, bytes.size - 5)
        }
    }
}
