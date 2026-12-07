package com.helpagent.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.helpagent.app.ui.screens.HelpAgentRoot
import com.helpagent.app.ui.theme.HelpAgentTheme
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {

    private val canDrawOverlaysState = mutableStateOf(false)
    private val notificationsGrantedState = mutableStateOf(true)

    private val overlaySettingsLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) {
        refreshPermissions()
    }

    private val notificationPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        refreshPermissions()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
        )
        super.onCreate(savedInstanceState)

        val container = (application as HelpAgentApp).container
        val coordinator = container.coordinator
        refreshPermissions()

        // Sync FLAG_SECURE on MainActivity when user toggles privacy mode.
        lifecycleScope.launch {
            container.settings.state.collect { cfg ->
                if (cfg.overlayInvisible) {
                    window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                } else {
                    window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
                }
            }
        }

        handleIntentAction(intent)

        setContent {
            HelpAgentTheme {
                LaunchedEffect(Unit) {
                    coordinator.openOverlayPermissionRequest.collect {
                        openOverlayPermissionSettings()
                    }
                }
                val canDraw by canDrawOverlaysState
                val notifGranted by notificationsGrantedState
                HelpAgentRoot(
                    coordinator = coordinator,
                    canDrawOverlays = canDraw,
                    notificationsGranted = notifGranted,
                    onRequestOverlayPermission = { openOverlayPermissionSettings() },
                    onRequestNotificationPermission = { requestNotificationPermission() },
                )
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleIntentAction(intent)
    }

    override fun onResume() {
        super.onResume()
        refreshPermissions()
    }

    private fun handleIntentAction(intent: Intent?) {
        if (intent?.getStringExtra(EXTRA_ACTION) == ACTION_REQUEST_OVERLAY) {
            openOverlayPermissionSettings()
        }
    }

    private fun refreshPermissions() {
        canDrawOverlaysState.value = Settings.canDrawOverlays(this)
        notificationsGrantedState.value = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
    }

    private fun openOverlayPermissionSettings() {
        val intent = Intent(
            Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
            Uri.parse("package:$packageName"),
        )
        overlaySettingsLauncher.launch(intent)
    }

    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            refreshPermissions()
        }
    }

    companion object {
        const val EXTRA_ACTION = "extra_action"
        const val ACTION_REQUEST_OVERLAY = "request_overlay"
    }
}
