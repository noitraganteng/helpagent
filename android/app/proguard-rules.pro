# Keep ML Kit Text Recognition classes intact for release builds
-keep class com.google.mlkit.** { *; }
-dontwarn com.google.mlkit.**
-dontwarn okhttp3.**
-dontwarn okio.**
