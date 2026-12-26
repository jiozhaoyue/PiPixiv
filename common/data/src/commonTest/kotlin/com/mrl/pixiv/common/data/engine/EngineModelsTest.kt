package com.mrl.pixiv.common.data.engine

import com.mrl.pixiv.common.data.setting.EngineSettings
import com.mrl.pixiv.common.data.setting.UserPreference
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
    fun userPreferenceLegacyJsonDefaultsEngineSettings() {
        val pref = json.decodeFromString<UserPreference>("{}")
        assertFalse(pref.engineSettings.enabled)
        assertEquals(EngineSettings.DEFAULT_BASE_URL, pref.engineSettings.baseUrl)
        assertNull(pref.engineSettings.authorizationHeaderOrNull())
    }

    @Test
    fun engineSettingsNormalizesUrlAndBearerHeader() {
        val cfg = EngineSettings(
            enabled = true,
            baseUrl = "  http://127.0.0.1:8787///  ",
            bearerToken = "  secret-token  ",
            delegateDownloads = true,
            syncMuteRules = true,
        )
        assertEquals("http://127.0.0.1:8787", cfg.normalizedBaseUrl())
        assertEquals("Bearer secret-token", cfg.authorizationHeaderOrNull())
        assertTrue(cfg.delegateDownloads)
    }

    @Test
    fun statusAndJobAndRuleRoundTripMatchesOpenApiContract() {
        val statusRaw = """
            {
              "version": "0.1.0",
              "accounts_total": 3,
              "jobs_total": 12,
              "files": {"done": 10, "pending": 2},
              "events_recent": [{"kind": "job.created", "payload": {"id": 1}, "at": "2026-12-27T00:00:00Z"}]
            }
        """.trimIndent()
        val status = json.decodeFromString<EngineStatusResp>(statusRaw)
        assertEquals("0.1.0", status.version)
        assertEquals(3, status.accountsTotal)
        assertEquals(10, status.files["done"])
        assertEquals(1, status.eventsRecent.size)

        val jobReq = EngineJobCreateReq(
            sourcePlatform = "pixiv",
            sourceType = "illust",
            sourceParams = buildJsonObject { put("illust_id", "123456") },
        )
        val encoded = json.encodeToString(jobReq)
        assertTrue(encoded.contains("\"source_platform\":\"pixiv\""))
        assertTrue(encoded.contains("\"source_type\":\"illust\""))

        val rule = json.decodeFromString<EngineRuleOut>(
            """{"id":7,"mode":"deny","rule_type":"tag","rule_value":"R-18G","scope":"global","scope_ref":null}"""
        )
        assertEquals(7, rule.id)
        assertEquals("tag", rule.ruleType)
        assertEquals("R-18G", rule.ruleValue)
    }
}
