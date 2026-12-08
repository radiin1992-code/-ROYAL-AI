import java.util.Base64

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "com.radiin.royalai"
    compileSdk = 35

    androidResources {
        noCompress += "tflite"
    }

    defaultConfig {
        applicationId = "com.radiin.royalai"
        minSdk = 30
        targetSdk = 35
        versionCode = 10
        versionName = "0.5.5"

        ndk {
            // Physical ARM64 phones plus x86_64 Android emulators/Chromebooks.
            abiFilters += listOf("arm64-v8a", "x86_64")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("org.tensorflow:tensorflow-lite:2.17.0")
    implementation("com.google.mlkit:text-recognition:16.0.1")
    testImplementation("junit:junit:4.13.2")
}

chaquopy {
    defaultConfig {
        version = "3.10"
    }
}

val generateLauncherIcon by tasks.registering {
    val encodedIcon = layout.projectDirectory.file("src/main/launcher/royal_ai_icon.webp.base64")
    val generatedRes = layout.buildDirectory.dir("generated/res/launcherIcon")
    inputs.file(encodedIcon)
    outputs.dir(generatedRes)
    doLast {
        val iconFile = generatedRes.get().file("drawable-nodpi/royal_ai_icon.webp").asFile
        iconFile.parentFile.mkdirs()
        iconFile.writeBytes(Base64.getDecoder().decode(encodedIcon.asFile.readText().trim()))
    }
}

android.sourceSets.getByName("main").res.srcDir(layout.buildDirectory.dir("generated/res/launcherIcon"))
tasks.named("preBuild").configure { dependsOn(generateLauncherIcon) }
