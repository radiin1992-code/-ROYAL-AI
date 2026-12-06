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
            text = "2. Start automation"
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
            text = "The companion only sends gestures while Clash Royale is the active app.\n\nThe local ROYAL AI Python bridge must also be running at 127.0.0.1:8765. Add real card and troop image templates before arming. This app does not bypass game protections."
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
