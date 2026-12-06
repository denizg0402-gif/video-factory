plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val surumKodu = System.getenv("GITHUB_RUN_NUMBER")?.toIntOrNull() ?: 1

android {
    namespace = "com.nova.asistan"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.nova.asistan"
        minSdk = 29
        targetSdk = 35
        versionCode = surumKodu
        versionName = "1.0.$surumKodu"
    }

    // Sabit imza anahtarı: her yeni sürüm eskisinin üzerine (kaldırmadan) kurulabilsin diye.
    signingConfigs {
        create("nova") {
            storeFile = file("nova.keystore")
            storePassword = "novaasistan"
            keyAlias = "nova"
            keyPassword = "novaasistan"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("nova")
        }
        debug {
            signingConfig = signingConfigs.getByName("nova")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
}
