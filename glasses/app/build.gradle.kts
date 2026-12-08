plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

// 开源版本默认指向本机；构建自己的 APK 时用 -PserverBaseUrl=http://你的服务器:端口 覆盖
val serverBaseUrl = (findProperty("serverBaseUrl") as String?) ?: "http://127.0.0.1:8081"

android {
    namespace = "com.antu.guide"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.antu.guide"
        // Rokid Glasses：YodaOS-Sprite 基于 Android 12（API 31）
        minSdk = 31
        targetSdk = 34
        versionCode = 1
        versionName = "0.1.0"

        // 按图索骥服务端（nginx 8081 -> 127.0.0.1:8102）
        buildConfigField("String", "SERVER_BASE_URL", "\"$serverBaseUrl\"")
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.ui.graphics)
    implementation(libs.androidx.material3)
}
