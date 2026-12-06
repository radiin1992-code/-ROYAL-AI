package com.radiin.royalai

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

class MainActivity : Activity() {
    private lateinit var status: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(28, 36, 28, 36)
        }
        status = TextView(this).apply { textSize = 16f }
        root.addView(status)
        root.addView(Button(this).apply {
            text = "1. Enable Accessibility service"
            setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        })
        root.addView(Button(this).apply {
            text = "2. Start"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(true)
                refresh()
            }
        })
        root.addView(Button(this).apply {
            text = "STOP immediately"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(false)
                refresh()
            }
        })
        root.addView(TextView(this).apply {
            text = "The Python strategy engine is bundled inside this app. No separate Python bridge is required.\n\nLive decisions remain safely disabled until a validated on-device detection model is installed. Gestures are only considered while Clash Royale is the active app."
            textSize = 14f
            setPadding(0, 24, 0, 0)
        })
        setContentView(root)
        refresh()
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    private fun refresh() {
        status.text = if (RoyalAccessibilityService.running) "Automation: ARMED" else "Automation: STOPPED"
    }
}
