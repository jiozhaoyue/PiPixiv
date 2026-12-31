package com.mrl.pixiv.common.repository

import com.mrl.pixiv.common.data.setting.EngineSettings
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respond
import io.ktor.content.TextContent
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpMethod
import io.ktor.http.HttpStatusCode
import io.ktor.http.headersOf
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

class EngineRepositoryTest {
    private val jsonHeaders = headersOf(HttpHeaders.ContentType, "application/json")

    @Test
    fun getStatusNormalizesBaseUrlAndAttachesBearerHeader() = runTest {
        val engine = MockEngine { request ->
            assertEquals(HttpMethod.Get, request.method)
            assertEquals("http://127.0.0.1:8787/api/v1/status", request.url.toString())
            assertEquals("Bearer my-secret", request.headers[HttpHeaders.Authorization])
            respond(
                content = """{"version":"0.1.0","accounts_total":1,"jobs_total":3,"files":{"done":9},"events_recent":2}""",
                headers = jsonHeaders,
            )
        }
        val repo = EngineRepository(
            settingsProvider = {
                EngineSettings(
                    enabled = true,
                    baseUrl = "  http://127.0.0.1:8787/// ",
                    bearerToken = " my-secret ",
                )
            },
            clientFactory = { EngineRepository.mockEngineHttpClient(engine) },
        )
        val status = repo.getStatus()
        assertEquals("0.1.0", status.version)
        assertEquals(9, status.files["done"])
        assertEquals(2, status.eventsRecent)
    }

    @Test
    fun createDownloadJobAndRulesAndLibraryEncodeExpectedPayloads() = runTest {
        val engine = MockEngine { request ->
            assertNull(request.headers[HttpHeaders.Authorization])
            when (request.url.encodedPath) {
                "/api/v1/jobs" -> {
                    assertEquals(HttpMethod.Post, request.method)
                    val bodyText = (request.body as TextContent).text
                    assertTrue(bodyText.contains("\"source_platform\":\"pixiv\""))
                    assertTrue(bodyText.contains("\"source_type\":\"specific_artist\""))
                    assertTrue(bodyText.contains("\"job_type\":\"discover\""))
                    assertTrue(bodyText.contains("\"user_id\":\"10086\""))
                    respond("""{"id":"job-1","status":"pending","found":10,"queued":8,"vetoed":2}""", headers = jsonHeaders)
                }
                "/api/v1/jobs/job-1/pardon" -> {
                    assertEquals(HttpMethod.Post, request.method)
                    respond("""{"id":"job-1","pardoned":3}""", headers = jsonHeaders)
                }
                "/api/v1/rules" -> {
                    if (request.method == HttpMethod.Post) {
                        val bodyText = (request.body as TextContent).text
                        assertTrue(bodyText.contains("\"mode\":\"black\""))
                        assertTrue(bodyText.contains("\"rule_type\":\"creator\""))
                        assertTrue(bodyText.contains("\"rule_value\":\"42\""))
                        respond("""{"id":"rule-1","mode":"black","rule_type":"creator","rule_value":"42","scope":"global","scope_ref":null}""", headers = jsonHeaders)
                    } else {
                        assertEquals("black", request.url.parameters["mode"])
                        assertNull(request.url.parameters["scope"])
                        respond("""[{"id":"rule-1","mode":"black","rule_type":"creator","rule_value":"42","scope":"global","scope_ref":null}]""", headers = jsonHeaders)
                    }
                }
                "/api/v1/rules/reevaluate" -> {
                    assertEquals(HttpMethod.Post, request.method)
                    respond("""{"vetoed_post_ids":["999"],"count":1}""", headers = jsonHeaders)
                }
                "/api/v1/rules/rule-1" -> {
                    assertEquals(HttpMethod.Delete, request.method)
                    respond("""{"deleted":true,"id":"rule-1"}""", headers = jsonHeaders)
                }
                "/api/v1/library" -> {
                    assertEquals("active", request.url.parameters["cloud_status"])
                    assertEquals("20", request.url.parameters["limit"])
                    assertNull(request.url.parameters["offset"])
                    respond("""{"items":[],"total":0,"offset":0,"limit":20}""", headers = jsonHeaders)
                }
                else -> error("Unexpected path: ${request.url.encodedPath}")
            }
        }
        val repo = EngineRepository(
            settingsProvider = { EngineSettings(enabled = true, baseUrl = "http://127.0.0.1:8787") },
            clientFactory = { EngineRepository.mockEngineHttpClient(engine) },
        )

        val job = repo.createDownloadJob(
            sourceType = "specific_artist",
            sourceParams = buildJsonObject { put("user_id", "10086") },
        )
        assertEquals("job-1", job.id)
        assertEquals(8, job.queued)
        assertEquals(3, repo.pardonJob("job-1").pardoned)

        val rule = repo.createMuteRule(ruleType = "creator", ruleValue = "42")
        assertEquals("rule-1", rule.id)
        assertEquals(1, repo.listRules(mode = "black").size)
        assertEquals(1, repo.reevaluateRules().count)
        assertTrue(repo.deleteRule("rule-1").deleted)

        val lib = repo.listLibrary(cloudStatus = "active", limit = 20)
        assertEquals(20, lib.limit)
    }

    @Test
    fun structuredEngineErrorMapsToEngineApiExceptionAndInvalidBaseUrlThrows() = runTest {
        val engine = MockEngine {
            respond(
                content = """{"code":"UNAUTHORIZED","message":"invalid token","request_id":"req-123"}""",
                status = HttpStatusCode.Unauthorized,
                headers = jsonHeaders,
            )
        }
        val repo = EngineRepository(
            settingsProvider = { EngineSettings(enabled = true, baseUrl = "http://127.0.0.1:8787") },
            clientFactory = { EngineRepository.mockEngineHttpClient(engine) },
        )
        val err = assertFailsWith<EngineApiException> { repo.getStatus() }
        assertEquals(401, err.httpStatus)
        assertEquals("UNAUTHORIZED", err.error?.code)
        assertEquals("UNAUTHORIZED: invalid token", err.message)
        assertEquals("req-123", err.error?.requestId)

        val badRepo = EngineRepository(
            settingsProvider = { EngineSettings(enabled = true, baseUrl = "not-a-url") },
            clientFactory = { EngineRepository.mockEngineHttpClient(engine) },
        )
        assertFailsWith<IllegalArgumentException> { badRepo.getStatus() }
    }
}
