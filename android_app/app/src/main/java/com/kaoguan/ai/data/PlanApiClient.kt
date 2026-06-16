package com.kaoguan.ai.data

import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.logging.HttpLoggingInterceptor
import java.util.concurrent.TimeUnit

/**
 * HTTP client for the plan generation API. Uses snake_case throughout to
 * match the Python backend (simpler than dealing with alias mapping).
 *
 * MVP config: hardcoded base URL + API key. In production these would come
 * from a config service or build variants.
 */
class PlanApiClient(
    // TODO: Move to BuildConfig or a settings screen. For now, hardcode the
    // local dev server. Replace <YOUR_IP> with your computer's LAN IP.
    private val baseUrl: String = "http://192.168.84.18:8000",
    private val apiKey: String = "dev_key_2024_mvp",
) {
    private val json = Json { ignoreUnknownKeys = true }

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .addInterceptor(
            HttpLoggingInterceptor().apply {
                level = HttpLoggingInterceptor.Level.BODY
            }
        )
        .build()

    /**
     * Calls POST /api/plan/generate. Throws IOException on network failure,
     * or returns an error message string on HTTP error status.
     */
    suspend fun generatePlan(req: GeneratePlanRequest): Result<StudyPlan> =
        runCatching {
            val body = json.encodeToString(req)
                .toRequestBody("application/json".toMediaType())

            val request = Request.Builder()
                .url("$baseUrl/api/plan/generate")
                .post(body)
                .header("X-API-Key", apiKey)
                .build()

            client.newCall(request).execute().use { response ->
                val responseBody = response.body?.string() ?: ""
                if (!response.isSuccessful) {
                    return Result.failure(
                        Exception("API error ${response.code}: $responseBody")
                    )
                }
                val wrapper = json.decodeFromString<GeneratePlanResponse>(responseBody)
                Result.success(wrapper.plan)
            }
        }
}

// ---- Request/response models (snake_case to match Python backend) ----

@Serializable
data class GeneratePlanRequest(
    val diagnostic_result: DiagnosticResultReq,
    val available_slots: List<TimeSlotReq>,
    val exam_date: String,
    val horizon_days: Int = 7,
)

@Serializable
data class DiagnosticResultReq(
    val module_scores: Map<String, Double>,
    val weakest_modules: List<String>,
    val estimated_baseline: Double,
)

@Serializable
data class TimeSlotReq(
    val kind: String,
    val start_hour: Int,
    val start_minute: Int,
    val duration_minutes: Int,
)

@Serializable
data class GeneratePlanResponse(
    val plan: StudyPlan,
)
