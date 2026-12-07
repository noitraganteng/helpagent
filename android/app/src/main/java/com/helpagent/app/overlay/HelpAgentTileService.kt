package com.helpagent.app.overlay

import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Intent
import android.os.Build
import android.provider.Settings
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import com.helpagent.app.CapturePermissionActivity
import com.helpagent.app.HelpAgentApp
import com.helpagent.app.MainActivity

/**
 * Android Quick Settings tile so users can scan any screen or toggle the floating
 * overlay straight from the notification shade.
 */
class HelpAgentTileService : TileService() {

    override fun onStartListening() {
        super.onStartListening()
        val tile = qsTile ?: return
        val app = application as? HelpAgentApp
        val active = app?.container?.coordinator?.overlayState?.value?.visible == true
        tile.state = if (active) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE
        tile.label = "HelpAgent"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            tile.subtitle = if (active) "Scan active" else "Tap to scan"
        }
        tile.updateTile()
    }

    @SuppressLint("StartActivityAndCollapseDeprecated")
    override fun onClick() {
        super.onClick()
        if (!Settings.canDrawOverlays(this)) {
            val openApp = Intent(this, MainActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                putExtra(MainActivity.EXTRA_ACTION, MainActivity.ACTION_REQUEST_OVERLAY)
            }
            launchAndCollapse(openApp)
            return
        }
        val app = application as HelpAgentApp
        val state = app.container.coordinator.overlayState.value
        val region = app.container.settings.current.captureMode == "region"
        if (state.projectionReady && state.serviceRunning) {
            FloatingOverlayService.triggerCapture(this, region = region)
            // Collapse shade via harmless activity finish isn't needed on running capture.
        } else {
            val permIntent = Intent(this, CapturePermissionActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                putExtra(CapturePermissionActivity.EXTRA_REGION, region)
            }
            launchAndCollapse(permIntent)
        }
    }

    @Suppress("DEPRECATION")
    private fun launchAndCollapse(intent: Intent) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            val pi = PendingIntent.getActivity(
                this,
                701,
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            startActivityAndCollapse(pi)
        } else {
            startActivityAndCollapse(intent)
        }
    }
}
