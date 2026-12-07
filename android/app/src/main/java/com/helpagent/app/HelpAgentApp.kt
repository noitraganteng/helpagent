package com.helpagent.app

import android.app.Application
import com.helpagent.app.core.AppContainer

class HelpAgentApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
