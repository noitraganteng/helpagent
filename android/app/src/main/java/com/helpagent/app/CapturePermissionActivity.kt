package com.helpagent.app

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import com.helpagent.app.overlay.FloatingOverlayService

/**
 * Translucent one-shot activity allowing MediaProjection consent to be requested
 * cleanly from the floating overlay, notification action, or Quick Settings tile.
 */
class CapturePermissionActivity : ComponentActivity() {
    private var regionMode: Boolean = false

    private val projectionLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val data = result.data
        if (result.resultCode == Activity.RESULT_OK && data != null) {
            FloatingOverlayService.deliverProjectionAndCapture(
                context = this,
                resultCode = result.resultCode,
                data = data,
                region = regionMode,
            )
        } else {
            val app = application as HelpAgentApp
            app.container.coordinator.setOverlayNotice(
                "Screen capture permission was canceled.",
                "info",
            )
            app.container.coordinator.emitToast("Screen capture canceled")
        }
        finish()
        overridePendingTransition(0, 0)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        regionMode = intent.getBooleanExtra(EXTRA_REGION, false)
        val mgr = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        projectionLauncher.launch(mgr.createScreenCaptureIntent())
    }

    companion object {
        const val EXTRA_REGION = "extra_region"
    }
}
