package com.radiin.royalai

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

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
                if (!RoyalAccessibilityService.serviceConnected) {
                    Toast.makeText(this@MainActivity, "اول Accessibility را برای ROYAL AI فعال کن", Toast.LENGTH_LONG).show()
                    startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                } else {
                    RoyalAccessibilityService.setAutomationEnabled(true)
                    refresh()
                    Toast.makeText(this@MainActivity, "ARM فعال شد؛ وارد نبرد Clash Royale شو", Toast.LENGTH_SHORT).show()
                }
            }
        }
        root.addView(armButton)
        root.addView(Button(this).apply {
            text = "STOP"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(false)
                refresh()
                Toast.makeText(this@MainActivity, "Automation stopped", Toast.LENGTH_SHORT).show()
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
        val connected = RoyalAccessibilityService.serviceConnected
        armButton.isEnabled = connected
        status.text = when {
            enabled -> "ARM ACTIVE"
            connected -> "Accessibility ready — press ARM"
            else -> "Accessibility service is OFF"
        }
        details.text = if (connected) {
            "VERSION 1 BASIC MODE: after ARM is active and Clash Royale is open, it tries to drag one of the four hand slots onto the center of your side every 5.2 seconds. It does not read elixir or identify cards. Keep the game in portrait mode. Press STOP to halt."
        } else {
            "Step 1: tap Enable Accessibility and switch ROYAL AI on. Return here; ARM will become available. Then open Clash Royale, enter a battle, and press ARM."
        }
    }
}
