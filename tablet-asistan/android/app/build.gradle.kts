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
        versionName = "2.0.$surumKodu"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // Güvenlik kuralı testleri hem bilgisayarda hem emülatörde (Android'in kendi regex motoruyla) çalışır.
    sourceSets {
        getByName("androidTest").java.srcDir("src/test/java")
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
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
}

dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    androidTestImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test:rules:1.6.1")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
}
