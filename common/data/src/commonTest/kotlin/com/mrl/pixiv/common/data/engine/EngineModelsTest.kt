package com.mrl.pixiv.common.data.engine

import com.mrl.pixiv.common.data.setting.EngineSettings
import com.mrl.pixiv.common.data.setting.UserPreference
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class EngineModelsTest {
    private val json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    @Test
    fun legacyUserPreferenceSnapshotDecodesWithDefaultEngineSettings() {
        val pref = json.decodeFromString<UserPreference>("{}")
        assertFalse(pref.engineSettings.enabled)
        assertEquals(EngineSettings.DEFAULT_BASE_URL, pref.engineSettings.baseUrl)
        assertNull(pref.engineSettings.authorizationHeaderOrNull())
    }

    @Test
    fun engineSettingsNormalizesUrlAndBearerHeader() {
        val settings = EngineSettings(
            enabled = true,
            baseUrl = "  http://127.0.0.1:8787///  ",
            bearerToken = "  secret-token  ",
            delegateDownloads = true,
            syncMuteRules = true,
        )
        assertEquals("http://127.0.0.1:8787", settings.normalizedBaseUrl())
        assertEquals("Bearer secret-token", settings.authorizationHeaderOrNull())
    }

    @Test
    fun engineStatusAndLibraryRoundTripMatchesOpenApiSchema() {
        val statusPayload = """
            {
              "version": "0.1.0",
              "accounts_total": 2,
              "jobs_total": 5,
              "files": {"done": 120, "failed": 1},
              "events_recent": 4
            }
        """.trimIndent()
        val status = json.decodeFromString<EngineStatusResp>(statusPayload)
        assertEquals("0.1.0", status.version)
        assertEquals(2, status.accountsTotal)
        assertEquals(120, status.files["done"])
        assertEquals(4, status.eventsRecent)

        val jobReq = EngineJobCreateReq(
            sourceType = "specific_artist",
            sourceParams = buildJsonObject { put("user_id", "12345") },
        )
        val encoded = json.encodeToString(jobReq)
        assertTrue(encoded.contains("\"source_platform\":\"pixiv\""))
        assertTrue(encoded.contains("\"source_type\":\"specific_artist\""))
        assertTrue(encoded.contains("\"job_type\":\"discover\""))

        val libraryPayload = """
            {
              "items": [{
                "platform": "pixiv",
                "post_id": "999",
                "creator_id": "42",
                "creator_name": "artist",
                "title": "demo",
                "tags": ["landscape"],
                "files": [{"id": "file-1", "page": 0, "status": "done", "local_path": "/tmp/999_p0.png"}]
              }],
              "total": 1,
              "offset": 0,
              "limit": 50
            }
        """.trimIndent()
        val library = json.decodeFromString<EngineLibraryListResp>(libraryPayload)
        assertEquals(1, library.total)
        assertEquals("999", library.items.single().postId)
        assertEquals("file-1", library.items.single().files.single().id)
        assertEquals("/tmp/999_p0.png", library.items.single().files.single().localPath)
    }
}
