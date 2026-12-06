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
            text = "2. ARM LIVE AI"
            setOnClickListener {
                if (!RoyalAccessibilityService.serviceConnected) {
                    Toast.makeText(this@MainActivity, "اول Accessibility را برای ROYAL AI فعال کن", Toast.LENGTH_LONG).show()
                    startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                } else if (!OnDeviceVision.hasRequiredAssets(this@MainActivity)) {
                    Toast.makeText(this@MainActivity, "مدل تشخیص کارت و نیرو هنوز آماده نیست؛ اجرای تصادفی غیرفعال است", Toast.LENGTH_LONG).show()
                    refresh()
                } else {
                    RoyalAccessibilityService.setAutomationEnabled(true)
                    refresh()
                    Toast.makeText(this@MainActivity, "LIVE AI فعال شد؛ وارد نبرد Clash Royale شو", Toast.LENGTH_SHORT).show()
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
        val visionReady = OnDeviceVision.hasRequiredAssets(this)
        armButton.isEnabled = connected && visionReady
        status.text = when {
            enabled -> "LIVE AI ACTIVE"
            !connected -> "Accessibility service is OFF"
            !visionReady -> "AI models are not installed yet"
            else -> "Live vision ready — press ARM"
        }
        details.text = when {
            !connected -> "Step 1: enable ROYAL AI under Android Accessibility settings."
            !visionReady -> "LIVE ADAPTIVE MODE requires both validated models: battlefield troop detector and four-slot card recognizer. Random card cycling has been removed so the app will not waste elixir or ignore enemy pushes. ARM unlocks automatically when the trained model package is installed."
            else -> "LIVE AI: reads the battlefield and hand, tracks visible enemy deployments, estimates elixir/cycle, chooses a defensive or offensive response, and verifies the hand transition after tapping the card and then its placement point. Keep Clash Royale in portrait mode. Press STOP to halt."
        }
    }
}
