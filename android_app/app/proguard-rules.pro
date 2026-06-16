# Keep kotlinx.serialization generated serializers.
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.**
-keepclassmembers class com.kaoguan.ai.data.** {
    *** Companion;
}
-keepclasseswithmembers class com.kaoguan.ai.data.** {
    kotlinx.serialization.KSerializer serializer(...);
}
