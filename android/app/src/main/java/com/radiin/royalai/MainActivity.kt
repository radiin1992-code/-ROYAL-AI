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
        val title = TextView(this).apply {
            text = "ROYAL AI"
            textSize = 28f
            gravity = Gravity.CENTER
        }
        status = TextView(this).apply {
            textSize = 16f
            gravity = Gravity.CENTER
            setPadding(0, 20, 0, 16)
        }
        root.addView(title)
        root.addView(status)
        root.addView(Button(this).apply {
            text = "1. Enable Accessibility"
            setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        })
        armButton = Button(this).apply {
            text = "2. ARM"
            setOnClickListener {
                if (OnDeviceVision.hasRequiredAssets(this@MainActivity)) {
                    RoyalAccessibilityService.setAutomationEnabled(true)
                } else {
                    RoyalAccessibilityService.setAutomationEnabled(false)
                }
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
            text = "Python strategy engine: embedded.\nTouch execution: guarded Android Accessibility gestures.\nVision models: not installed yet; automatic match play remains disabled until detection is trained and validated."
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
        val modelsReady = OnDeviceVision.hasRequiredAssets(this)
        if (!modelsReady && RoyalAccessibilityService.running) {
            RoyalAccessibilityService.setAutomationEnabled(false)
        }
        armButton.isEnabled = modelsReady
        armButton.text = if (modelsReady) "2. ARM" else "2. ARM (models missing)"
        val enabled = RoyalAccessibilityService.running && modelsReady
        status.text = when {
            enabled -> "Automation armed"
            !modelsReady -> "SAFE MODE — live vision models missing"
            else -> "Automation stopped"
        }
        details.text = if (modelsReady) {
            "Python strategy engine: embedded.\nTouch execution: guarded Android Accessibility gestures.\nVision assets: found. Recognition accuracy must still be validated on real match footage before live play."
        } else {
            "Python strategy engine: embedded.\nTouch execution: locked.\nLive vision: NOT READY.\nARM stays disabled to prevent unreliable placements. The app still needs a validated arena detector, hand-card recognizer, and matching class manifests from real match footage. Public card artwork alone is not enough."
        }
    }
}
