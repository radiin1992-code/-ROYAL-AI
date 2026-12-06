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
    private lateinit var details: TextView
    private lateinit var armButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(28, 36, 28, 36)
        }
        root.addView(TextView(this).apply {
            text = "ROYAL AI"
            textSize = 28f
            gravity = Gravity.CENTER
        })
        status = TextView(this).apply {
            textSize = 16f
            gravity = Gravity.CENTER
            setPadding(0, 20, 0, 16)
        }
        root.addView(status)
        root.addView(Button(this).apply {
            text = "1. Enable Accessibility"
            setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        })
        armButton = Button(this).apply {
            text = "2. ARM BASIC AUTO-PLAY"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(true)
                refresh()
            }
        }
        root.addView(armButton)
        root.addView(Button(this).apply {
            text = "STOP"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(false)
                refresh()
            }
        })
        details = TextView(this).apply {
            textSize = 14f
            setPadding(0, 24, 0, 0)
        }
        root.addView(details)
        setContentView(root)
        refresh()
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    private fun refresh() {
        val enabled = RoyalAccessibilityService.running
        armButton.isEnabled = true
        status.text = if (enabled) "Basic auto-play armed" else "Automation stopped"
        details.text = "BASIC MODE: attempts one card every 5.2 seconds, cycling through the four hand slots and placing it near the center of your side. It does not recognize cards, check elixir, detect enemies, or choose counters. Enter an active battle before pressing ARM. STOP disables gestures."
    }
}
