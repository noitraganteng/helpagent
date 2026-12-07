package com.helpagent.app.overlay

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.graphics.Rect
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.util.DisplayMetrics
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.ComposeView
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.lifecycle.setViewTreeViewModelStoreOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import com.helpagent.app.CapturePermissionActivity
import com.helpagent.app.HelpAgentApp
import com.helpagent.app.MainActivity
import com.helpagent.app.R
import com.helpagent.app.ui.theme.HelpAgentTheme
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.roundToInt

/**
 * Persistent foreground service hosting:
 *  1. Draggable private floating overlay (Standby Pill & Glass Answer Card) with live FLAG_SECURE.
 *  2. Compliant Android 14/15 MediaProjection screen capture (full screen or finger-drag region).
 *  3. Sweeping cyan laser scan beam overlay.
 *  4. Tray-style persistent notification with quick Scan / Show-Hide / Stop actions.
 */
class FloatingOverlayService : Service() {

    private lateinit var windowManager: WindowManager
    private lateinit var coordinator: OverlayCoordinator
    private val mainHandler = Handler(Looper.getMainLooper())

    private var lifecycleOwner: OverlayLifecycleOwner? = null
    private var overlayView: ComposeView? = null
    private var overlayParams: WindowManager.LayoutParams? = null

    private var auxiliaryView: ComposeView? = null
    private var auxiliaryLifecycle: OverlayLifecycleOwner? = null

    private var mediaProjection: MediaProjection? = null
    private var hasMediaProjectionFgs = false
    private var isCollapsed = false
    private var isVisible = false
    private val capturing = AtomicBoolean(false)

    private val projectionCallback = object : MediaProjection.Callback() {
        override fun onStop() {
            mainHandler.post {
                mediaProjection = null
                hasMediaProjectionFgs = false
                coordinator.setProjectionReady(false)
                updateNotification()
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        coordinator = (application as HelpAgentApp).container.coordinator
        createNotificationChannel()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val action = intent?.action ?: ACTION_SHOW
        when (action) {
            ACTION_SHOW -> {
                ensureForeground(requireProjectionType = false)
                val asPill = intent?.getBooleanExtra(EXTRA_AS_PILL, false) ?: false
                showOverlayWindow(asPill = asPill)
            }
            ACTION_HIDE -> {
                hideOverlayWindow()
                updateNotification()
            }
            ACTION_TOGGLE -> {
                ensureForeground(requireProjectionType = false)
                if (isVisible) {
                    hideOverlayWindow()
                } else {
                    showOverlayWindow(asPill = isCollapsed)
                }
                updateNotification()
            }
            ACTION_UPDATE_MODE -> {
                val collapsed = intent?.getBooleanExtra(EXTRA_AS_PILL, false) ?: false
                if (overlayView != null) {
                    applyWindowLayout(collapsed = collapsed)
                }
            }
            ACTION_SYNC_FLAGS -> {
                if (overlayView != null) {
                    applyWindowLayout(collapsed = isCollapsed)
                }
            }
            ACTION_DELIVER_PROJECTION -> {
                val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, 0) ?: 0
                val data: Intent? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    intent?.getParcelableExtra(EXTRA_RESULT_DATA, Intent::class.java)
                } else {
                    @Suppress("DEPRECATION")
                    intent?.getParcelableExtra(EXTRA_RESULT_DATA)
                }
                val region = intent?.getBooleanExtra(EXTRA_REGION, false) ?: false
                if (data != null) {
                    ensureForeground(requireProjectionType = true)
                    installMediaProjection(resultCode, data)
                    if (Settings.canDrawOverlays(this)) {
                        showOverlayWindow(asPill = isCollapsed)
                    }
                    mainHandler.postDelayed({
                        beginCaptureFlow(region = region)
                    }, 220L)
                } else {
                    ensureForeground(requireProjectionType = false)
                }
            }
            ACTION_CAPTURE -> {
                ensureForeground(requireProjectionType = hasMediaProjectionFgs)
                val region = intent?.getBooleanExtra(EXTRA_REGION, false) ?: false
                beginCaptureFlow(region = region)
            }
            ACTION_STOP -> {
                stopSelf()
                return START_NOT_STICKY
            }
        }
        return START_STICKY
    }

    private fun ensureForeground(requireProjectionType: Boolean) {
        val notification = buildNotification()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            val type = if (requireProjectionType) {
                hasMediaProjectionFgs = true
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
            } else if (hasMediaProjectionFgs) {
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
            } else {
                ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
            }
            startForeground(NOTIFICATION_ID, notification, type)
        } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val type = if (requireProjectionType || hasMediaProjectionFgs) {
                hasMediaProjectionFgs = true
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
            } else {
                0
            }
            if (type != 0) {
                startForeground(NOTIFICATION_ID, notification, type)
            } else {
                startForeground(NOTIFICATION_ID, notification)
            }
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun installMediaProjection(resultCode: Int, data: Intent) {
        runCatching {
            mediaProjection?.unregisterCallback(projectionCallback)
            mediaProjection?.stop()
        }
        val mgr = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        val projection = runCatching { mgr.getMediaProjection(resultCode, data) }.getOrNull()
        mediaProjection = projection
        if (projection != null) {
            // Mandatory on Android 14+ (API 34+) before createVirtualDisplay().
            projection.registerCallback(projectionCallback, mainHandler)
            coordinator.setProjectionReady(true)
        } else {
            coordinator.setProjectionReady(false)
        }
        updateNotification()
    }

    private fun screenDimensions(): Triple<Int, Int, Int> {
        val density = resources.displayMetrics.densityDpi
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val bounds = windowManager.maximumWindowMetrics.bounds
            Triple(bounds.width(), bounds.height(), density)
        } else {
            val dm = DisplayMetrics()
            @Suppress("DEPRECATION")
            windowManager.defaultDisplay.getRealMetrics(dm)
            Triple(dm.widthPixels, dm.heightPixels, dm.densityDpi)
        }
    }

    private fun showOverlayWindow(asPill: Boolean) {
        if (!Settings.canDrawOverlays(this)) {
            coordinator.emitToast("Enable \"Display over other apps\" in Android Settings.")
            return
        }
        isCollapsed = asPill
        if (overlayView == null) {
            val owner = OverlayLifecycleOwner().apply {
                onCreate()
                onStart()
            }
            val view = ComposeView(this).apply {
                setViewTreeLifecycleOwner(owner)
                setViewTreeSavedStateRegistryOwner(owner)
                setViewTreeViewModelStoreOwner(owner)
                setContent {
                    HelpAgentTheme {
                        val st by coordinator.overlayState.collectAsState()
                        FloatingOverlayContent(
                            state = st,
                            onDragBy = { dx, dy -> dragOverlay(dx, dy) },
                            onScanFullscreen = { beginCaptureFlow(region = false) },
                            onScanRegion = { beginCaptureFlow(region = true) },
                            onCollapse = { coordinator.setOverlayCollapsed(true) },
                            onExpand = { coordinator.setOverlayCollapsed(false) },
                            onDismiss = { hideOverlayWindow() },
                            onSelectPrompt = { coordinator.selectPrompt(it) },
                            onToggleSource = { coordinator.toggleSourceDrawer() },
                            onResendSource = { coordinator.sendEditedOverlaySource(it) },
                            onNewThread = { coordinator.newChat() },
                            onStop = { coordinator.stopGenerating() },
                            onSubmitFollowup = { coordinator.sendOverlayFollowup(it) },
                            onTogglePrivacy = { coordinator.toggleOverlayPrivacy() },
                            onOpenApp = { openMainApp() },
                        )
                    }
                }
            }
            val (screenW, screenH, _) = screenDimensions()
            val cardW = computeCardWidth(screenW)
            val params = WindowManager.LayoutParams(
                if (asPill) WindowManager.LayoutParams.WRAP_CONTENT else cardW,
                WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                computeFlags(collapsed = asPill),
                PixelFormat.TRANSLUCENT,
            ).apply {
                gravity = Gravity.TOP or Gravity.START
                x = if (asPill) maxOf(16, screenW - dpToPx(240)) else (screenW - cardW) / 2
                y = if (asPill) (screenH * 0.72f).roundToInt() else maxOf(dpToPx(64), (screenH * 0.16f).roundToInt())
                softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
            }
            lifecycleOwner = owner
            overlayView = view
            overlayParams = params
            windowManager.addView(view, params)
        } else {
            overlayView?.visibility = View.VISIBLE
            applyWindowLayout(collapsed = asPill)
        }
        isVisible = true
        coordinator.setServiceRunning(running = true, visible = true, collapsed = asPill)
        updateNotification()
    }

    private fun hideOverlayWindow() {
        overlayView?.visibility = View.GONE
        isVisible = false
        coordinator.setServiceRunning(running = true, visible = false, collapsed = isCollapsed)
        updateNotification()
    }

    private fun computeCardWidth(screenW: Int): Int {
        val margin = dpToPx(20)
        return minOf(screenW - margin, dpToPx(410)).coerceAtLeast(dpToPx(280))
    }

    private fun computeFlags(collapsed: Boolean): Int {
        var flags = WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
            WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH
        if (collapsed) {
            flags = flags or WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
        }
        if (coordinator.settings.current.overlayInvisible) {
            flags = flags or WindowManager.LayoutParams.FLAG_SECURE
        }
        return flags
    }

    private fun applyWindowLayout(collapsed: Boolean) {
        val view = overlayView ?: return
        val params = overlayParams ?: return
        val (screenW, screenH, _) = screenDimensions()
        val cardW = computeCardWidth(screenW)
        val changedMode = isCollapsed != collapsed
        isCollapsed = collapsed
        params.width = if (collapsed) WindowManager.LayoutParams.WRAP_CONTENT else cardW
        params.flags = computeFlags(collapsed)
        if (changedMode) {
            params.x = if (collapsed) {
                (screenW - dpToPx(245)).coerceAtLeast(12)
            } else {
                ((screenW - cardW) / 2).coerceAtLeast(10)
            }
            params.y = params.y.coerceIn(dpToPx(40), (screenH - dpToPx(120)).coerceAtLeast(dpToPx(40)))
        }
        runCatching { windowManager.updateViewLayout(view, params) }
    }

    private fun dragOverlay(dx: Float, dy: Float) {
        val view = overlayView ?: return
        val params = overlayParams ?: return
        val (screenW, screenH, _) = screenDimensions()
        params.x = (params.x + dx.roundToInt()).coerceIn(-dpToPx(24), screenW - dpToPx(72))
        params.y = (params.y + dy.roundToInt()).coerceIn(dpToPx(24), screenH - dpToPx(64))
        runCatching { windowManager.updateViewLayout(view, params) }
    }

    private fun beginCaptureFlow(region: Boolean) {
        if (mediaProjection == null) {
            // Seamlessly request MediaProjection consent via translucent helper activity.
            val intent = Intent(this, CapturePermissionActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                putExtra(CapturePermissionActivity.EXTRA_REGION, region)
            }
            startActivity(intent)
            return
        }
        if (!Settings.canDrawOverlays(this)) {
            grabFrame(cropRect = null)
            return
        }
        if (region) {
            showRegionSelector()
        } else {
            val showBeam = coordinator.settings.current.showScanBeam &&
                coordinator.settings.current.animationsEnabled
            if (showBeam) {
                grabFrameAfterHidingOverlay(cropRect = null, flashBeamAfter = true)
            } else {
                grabFrameAfterHidingOverlay(cropRect = null, flashBeamAfter = false)
            }
        }
    }

    private fun showRegionSelector() {
        removeAuxiliaryView()
        val wasVisible = isVisible
        overlayView?.visibility = View.INVISIBLE

        val owner = OverlayLifecycleOwner().apply {
            onCreate()
            onStart()
        }
        val view = ComposeView(this).apply {
            setViewTreeLifecycleOwner(owner)
            setViewTreeSavedStateRegistryOwner(owner)
            setViewTreeViewModelStoreOwner(owner)
            setContent {
                HelpAgentTheme {
                    RegionSelectorOverlay(
                        onSelected = { rect ->
                            removeAuxiliaryView()
                            mainHandler.postDelayed({
                                grabFrame(cropRect = rect)
                            }, 90L)
                        },
                        onCancel = {
                            removeAuxiliaryView()
                            if (wasVisible) overlayView?.visibility = View.VISIBLE
                        },
                    )
                }
            }
        }
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
                WindowManager.LayoutParams.FLAG_SECURE,
            PixelFormat.TRANSLUCENT,
        )
        auxiliaryLifecycle = owner
        auxiliaryView = view
        runCatching { windowManager.addView(view, params) }
    }

    private fun showScanBeam() {
        if (!Settings.canDrawOverlays(this)) return
        removeAuxiliaryView()
        val owner = OverlayLifecycleOwner().apply {
            onCreate()
            onStart()
        }
        val view = ComposeView(this).apply {
            setViewTreeLifecycleOwner(owner)
            setViewTreeSavedStateRegistryOwner(owner)
            setViewTreeViewModelStoreOwner(owner)
            setContent {
                ScanBeamOverlay(onFinished = { removeAuxiliaryView() })
            }
        }
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
                WindowManager.LayoutParams.FLAG_SECURE,
            PixelFormat.TRANSLUCENT,
        )
        auxiliaryLifecycle = owner
        auxiliaryView = view
        runCatching { windowManager.addView(view, params) }
    }

    private fun removeAuxiliaryView() {
        auxiliaryView?.let { v ->
            runCatching { windowManager.removeView(v) }
        }
        auxiliaryLifecycle?.let { owner ->
            runCatching {
                owner.onPause()
                owner.onDestroy()
            }
        }
        auxiliaryView = null
        auxiliaryLifecycle = null
    }

    private fun grabFrameAfterHidingOverlay(cropRect: Rect?, flashBeamAfter: Boolean) {
        overlayView?.visibility = View.INVISIBLE
        mainHandler.postDelayed({
            grabFrame(cropRect = cropRect, flashBeamAfter = flashBeamAfter)
        }, 110L)
    }

    @SuppressLint("WrongConstant")
    private fun grabFrame(cropRect: Rect?, flashBeamAfter: Boolean = false) {
        val projection = mediaProjection
        if (projection == null) {
            showOverlayWindow(asPill = false)
            val intent = Intent(this, CapturePermissionActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                putExtra(CapturePermissionActivity.EXTRA_REGION, cropRect != null)
            }
            startActivity(intent)
            return
        }
        if (!capturing.compareAndSet(false, true)) return

        val (width, height, density) = screenDimensions()
        val reader = ImageReader.newInstance(width, height, PixelFormat.RGBA_8888, 2)
        var virtualDisplay: VirtualDisplay? = null
        val handled = AtomicBoolean(false)

        fun cleanupDisplay() {
            runCatching { virtualDisplay?.release() }
            runCatching { reader.close() }
            virtualDisplay = null
        }

        val timeoutRunnable = Runnable {
            if (handled.compareAndSet(false, true)) {
                cleanupDisplay()
                capturing.set(false)
                showOverlayWindow(asPill = false)
                coordinator.setOverlayNotice("Timed out waiting for screen frame. Try again.", "warning")
            }
        }
        mainHandler.postDelayed(timeoutRunnable, 2500L)

        reader.setOnImageAvailableListener({ r ->
            if (!handled.compareAndSet(false, true)) return@setOnImageAvailableListener
            mainHandler.removeCallbacks(timeoutRunnable)
            var resultBitmap: Bitmap? = null
            try {
                val image = r.acquireLatestImage()
                if (image != null) {
                    image.use { img ->
                        val plane = img.planes[0]
                        val buffer = plane.buffer
                        val pixelStride = plane.pixelStride
                        val rowStride = plane.rowStride
                        val rowPadding = rowStride - pixelStride * width
                        val paddedWidth = width + rowPadding / pixelStride
                        val full = Bitmap.createBitmap(paddedWidth, height, Bitmap.Config.ARGB_8888)
                        full.copyPixelsFromBuffer(buffer)
                        val trimmed = if (paddedWidth != width) {
                            Bitmap.createBitmap(full, 0, 0, width, height).also { full.recycle() }
                        } else {
                            full
                        }
                        resultBitmap = if (cropRect != null) {
                            val left = cropRect.left.coerceIn(0, width - 1)
                            val top = cropRect.top.coerceIn(0, height - 1)
                            val cw = cropRect.width().coerceIn(1, width - left)
                            val ch = cropRect.height().coerceIn(1, height - top)
                            Bitmap.createBitmap(trimmed, left, top, cw, ch).also { trimmed.recycle() }
                        } else {
                            trimmed
                        }
                    }
                }
            } catch (_: Throwable) {
                resultBitmap?.recycle()
                resultBitmap = null
            } finally {
                cleanupDisplay()
                capturing.set(false)
            }

            if (flashBeamAfter) showScanBeam()
            showOverlayWindow(asPill = false)
            val bmp = resultBitmap
            if (bmp != null) {
                coordinator.processCapturedBitmap(bmp)
            } else {
                coordinator.setOverlayNotice("Could not read screen frame. Tap Scan to retry.", "warning")
            }
        }, mainHandler)

        try {
            virtualDisplay = projection.createVirtualDisplay(
                "HelpAgentCapture",
                width,
                height,
                density,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                reader.surface,
                null,
                mainHandler,
            )
        } catch (_: SecurityException) {
            // Android 14/15 single-use token expired — ask user for fresh consent.
            mainHandler.removeCallbacks(timeoutRunnable)
            handled.set(true)
            cleanupDisplay()
            capturing.set(false)
            mediaProjection = null
            coordinator.setProjectionReady(false)
            val intent = Intent(this, CapturePermissionActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                putExtra(CapturePermissionActivity.EXTRA_REGION, cropRect != null)
            }
            startActivity(intent)
        } catch (e: Exception) {
            mainHandler.removeCallbacks(timeoutRunnable)
            handled.set(true)
            cleanupDisplay()
            capturing.set(false)
            showOverlayWindow(asPill = false)
            coordinator.setOverlayNotice("Capture error: ${e.message}", "error")
        }
    }

    private fun openMainApp() {
        val intent = Intent(this, MainActivity::class.java).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        }
        startActivity(intent)
    }

    private fun createNotificationChannel() {
        val mgr = getSystemService(NotificationManager::class.java)
        val channel = NotificationChannel(
            CHANNEL_ID,
            getString(R.string.notif_channel_name),
            NotificationManager.IMPORTANCE_LOW,
        ).apply {
            description = getString(R.string.notif_channel_desc)
            setShowBadge(false)
        }
        mgr.createNotificationChannel(channel)
    }

    private fun updateNotification() {
        val mgr = getSystemService(NotificationManager::class.java)
        runCatching { mgr.notify(NOTIFICATION_ID, buildNotification()) }
    }

    private fun buildNotification(): Notification {
        val openIntent = PendingIntent.getActivity(
            this,
            100,
            Intent(this, MainActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            },
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val scanPending = if (mediaProjection != null) {
            PendingIntent.getService(
                this,
                101,
                Intent(this, FloatingOverlayService::class.java).apply { action = ACTION_CAPTURE },
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
        } else {
            PendingIntent.getActivity(
                this,
                101,
                Intent(this, CapturePermissionActivity::class.java).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                },
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
        }
        val togglePending = PendingIntent.getService(
            this,
            102,
            Intent(this, FloatingOverlayService::class.java).apply { action = ACTION_TOGGLE },
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val stopPending = PendingIntent.getService(
            this,
            103,
            Intent(this, FloatingOverlayService::class.java).apply { action = ACTION_STOP },
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

        val status = buildString {
            append(if (isVisible) "Overlay active" else "Hidden in shade")
            append(" · ")
            append(if (coordinator.settings.current.overlayInvisible) "private (FLAG_SECURE)" else "screen visible")
        }

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_qs_scan)
            .setContentTitle("HelpAgent")
            .setContentText(status)
            .setOngoing(true)
            .setSilent(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setContentIntent(openIntent)
            .addAction(0, "Scan", scanPending)
            .addAction(0, if (isVisible) "Hide" else "Show", togglePending)
            .addAction(0, "Stop", stopPending)
            .build()
    }

    private fun dpToPx(dp: Int): Int = (dp * resources.displayMetrics.density).roundToInt()

    override fun onDestroy() {
        removeAuxiliaryView()
        overlayView?.let { v -> runCatching { windowManager.removeView(v) } }
        lifecycleOwner?.let { o ->
            runCatching {
                o.onPause()
                o.onDestroy()
            }
        }
        overlayView = null
        lifecycleOwner = null
        runCatching {
            mediaProjection?.unregisterCallback(projectionCallback)
            mediaProjection?.stop()
        }
        mediaProjection = null
        hasMediaProjectionFgs = false
        coordinator.setProjectionReady(false)
        coordinator.setServiceRunning(running = false, visible = false, collapsed = false)
        super.onDestroy()
    }

    companion object {
        private const val CHANNEL_ID = "helpagent_overlay"
        private const val NOTIFICATION_ID = 4201

        const val ACTION_SHOW = "com.helpagent.action.SHOW"
        const val ACTION_HIDE = "com.helpagent.action.HIDE"
        const val ACTION_TOGGLE = "com.helpagent.action.TOGGLE"
        const val ACTION_UPDATE_MODE = "com.helpagent.action.UPDATE_MODE"
        const val ACTION_SYNC_FLAGS = "com.helpagent.action.SYNC_FLAGS"
        const val ACTION_CAPTURE = "com.helpagent.action.CAPTURE"
        const val ACTION_DELIVER_PROJECTION = "com.helpagent.action.DELIVER_PROJECTION"
        const val ACTION_STOP = "com.helpagent.action.STOP"

        const val EXTRA_AS_PILL = "extra_as_pill"
        const val EXTRA_REGION = "extra_region"
        const val EXTRA_RESULT_CODE = "extra_result_code"
        const val EXTRA_RESULT_DATA = "extra_result_data"

        fun startOverlay(context: Context, asPill: Boolean = false) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_SHOW
                putExtra(EXTRA_AS_PILL, asPill)
            }
            ContextCompat.startForegroundService(context, intent)
        }

        fun hideOverlay(context: Context) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_HIDE
            }
            runCatching { context.startService(intent) }
        }

        fun updateLayoutMode(context: Context, collapsed: Boolean) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_UPDATE_MODE
                putExtra(EXTRA_AS_PILL, collapsed)
            }
            runCatching { context.startService(intent) }
        }

        fun syncWindowFlags(context: Context) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_SYNC_FLAGS
            }
            runCatching { context.startService(intent) }
        }

        fun triggerCapture(context: Context, region: Boolean = false) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_CAPTURE
                putExtra(EXTRA_REGION, region)
            }
            ContextCompat.startForegroundService(context, intent)
        }

        fun deliverProjectionAndCapture(
            context: Context,
            resultCode: Int,
            data: Intent,
            region: Boolean,
        ) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_DELIVER_PROJECTION
                putExtra(EXTRA_RESULT_CODE, resultCode)
                putExtra(EXTRA_RESULT_DATA, data)
                putExtra(EXTRA_REGION, region)
            }
            ContextCompat.startForegroundService(context, intent)
        }

        fun stopService(context: Context) {
            val intent = Intent(context, FloatingOverlayService::class.java).apply {
                action = ACTION_STOP
            }
            runCatching { context.stopService(intent) }
        }
    }
}
