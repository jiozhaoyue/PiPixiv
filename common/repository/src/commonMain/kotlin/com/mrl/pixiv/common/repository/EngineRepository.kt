package com.mrl.pixiv.common.repository

import com.mrl.pixiv.common.data.engine.EngineAccountOut
import com.mrl.pixiv.common.data.engine.EngineDeleteResp
import com.mrl.pixiv.common.data.engine.EngineErrorResp
import com.mrl.pixiv.common.data.engine.EngineJobCreateReq
import com.mrl.pixiv.common.data.engine.EngineJobCreateResp
import com.mrl.pixiv.common.data.engine.EngineJobDetailOut
import com.mrl.pixiv.common.data.engine.EngineJobOut
import com.mrl.pixiv.common.data.engine.EngineJobRetryOut
import com.mrl.pixiv.common.data.engine.EngineJobStatusOut
import com.mrl.pixiv.common.data.engine.EngineLibraryListResp
import com.mrl.pixiv.common.data.engine.EngineRuleCreateReq
import com.mrl.pixiv.common.data.engine.EngineRuleOut
import com.mrl.pixiv.common.data.engine.EngineStatusResp
import com.mrl.pixiv.common.data.setting.EngineSettings
import com.mrl.pixiv.common.datasource.remote.EngineApi
import com.mrl.pixiv.common.datasource.remote.createEngineApi
import com.mrl.pixiv.common.network.httpEngineFactory
import de.jensklingenberg.ktorfit.Ktorfit
import io.ktor.client.HttpClient
import io.ktor.client.engine.HttpClientEngine
import io.ktor.client.plugins.ResponseException
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.statement.bodyAsText
import io.ktor.serialization.kotlinx.json.json
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject

class EngineApiException(
    val httpStatus: Int,
    val error: EngineErrorResp?,
    override val message: String,
    cause: Throwable? = null,
) : IllegalStateException(message, cause)

/**
 * PixAll 本地/远程引擎 HTTP 仓库，统一处理地址规范化、可选 Bearer 鉴权与结构化错误映射。
 */
class EngineRepository(
    private val settingsProvider: () -> EngineSettings = { requireUserPreferenceValue.engineSettings },
    private val clientFactory: () -> HttpClient = { defaultEngineHttpClient() },
) {
    // 复用单个 HttpClient 实例与底层连接池，避免每次请求重复握手与销毁资源。
    private val httpClientDelegate = lazy(clientFactory)
    private val httpClient: HttpClient
        get() = httpClientDelegate.value

    /**
     * 当已初始化自定义或默认 HttpClient 时释放连接池资源。
     */
    fun close() {
        if (httpClientDelegate.isInitialized()) {
            httpClientDelegate.value.close()
        }
    }
    suspend fun getStatus(): EngineStatusResp = withApi { api, auth ->
        api.getStatus(authorization = auth)
    }

    suspend fun listAccounts(): List<EngineAccountOut> = withApi { api, auth ->
        api.listAccounts(authorization = auth)
    }

    suspend fun deleteAccount(accountId: String): EngineDeleteResp = withApi { api, auth ->
        api.deleteAccount(accountId = accountId, authorization = auth)
    }

    suspend fun listJobs(): List<EngineJobOut> = withApi { api, auth ->
        api.listJobs(authorization = auth)
    }

    suspend fun getJob(jobId: String): EngineJobDetailOut = withApi { api, auth ->
        api.getJob(jobId = jobId, authorization = auth)
    }

    suspend fun createDownloadJob(
        sourceType: String,
        sourceParams: JsonObject = JsonObject(emptyMap()),
        sourcePlatform: String = "pixiv",
        accountId: String? = null,
        jobType: String = "download",
    ): EngineJobCreateResp = withApi { api, auth ->
        api.createJob(
            body = EngineJobCreateReq(
                sourcePlatform = sourcePlatform,
                sourceType = sourceType,
                sourceParams = sourceParams,
                accountId = accountId,
                jobType = jobType,
            ),
            authorization = auth,
        )
    }

    suspend fun pauseJob(jobId: String): EngineJobStatusOut = withApi { api, auth ->
        api.pauseJob(jobId = jobId, authorization = auth)
    }

    suspend fun resumeJob(jobId: String): EngineJobStatusOut = withApi { api, auth ->
        api.resumeJob(jobId = jobId, authorization = auth)
    }

    suspend fun cancelJob(jobId: String): EngineJobStatusOut = withApi { api, auth ->
        api.cancelJob(jobId = jobId, authorization = auth)
    }

    suspend fun retryJob(jobId: String): EngineJobRetryOut = withApi { api, auth ->
        api.retryJob(jobId = jobId, authorization = auth)
    }

    suspend fun listRules(
        mode: String? = null,
        scope: String? = null,
    ): List<EngineRuleOut> = withApi { api, auth ->
        val query = buildMap {
            mode?.takeIf { it.isNotBlank() }?.let { put("mode", it) }
            scope?.takeIf { it.isNotBlank() }?.let { put("scope", it) }
        }
        api.listRules(query = query, authorization = auth)
    }

    suspend fun createMuteRule(
        ruleType: String,
        ruleValue: String,
        mode: String = "deny",
        scope: String = "global",
        scopeRef: String? = null,
    ): EngineRuleOut = withApi { api, auth ->
        api.createRule(
            body = EngineRuleCreateReq(
                mode = mode,
                ruleType = ruleType,
                ruleValue = ruleValue,
                scope = scope,
                scopeRef = scopeRef,
            ),
            authorization = auth,
        )
    }

    suspend fun deleteRule(ruleId: String): EngineDeleteResp = withApi { api, auth ->
        api.deleteRule(ruleId = ruleId, authorization = auth)
    }

    suspend fun listLibrary(
        cloudStatus: String? = null,
        fileStatus: String? = null,
        limit: Int? = null,
        offset: Int? = null,
    ): EngineLibraryListResp = withApi { api, auth ->
        val query = buildMap {
            cloudStatus?.takeIf { it.isNotBlank() }?.let { put("cloud_status", it) }
            fileStatus?.takeIf { it.isNotBlank() }?.let { put("file_status", it) }
            limit?.let { put("limit", it.toString()) }
            offset?.let { put("offset", it.toString()) }
        }
        api.listLibrary(query = query, authorization = auth)
    }

    private suspend fun <T> withApi(block: suspend (EngineApi, String?) -> T): T {
        val settings = settingsProvider()
        val baseUrl = settings.normalizedBaseUrl()
        require(baseUrl.startsWith("http://") || baseUrl.startsWith("https://")) {
            "Engine baseUrl must start with http:// or https://"
        }
        try {
            val ktorfit = Ktorfit.Builder()
                .baseUrl("$baseUrl/")
                .httpClient(httpClient)
                .build()
            return block(ktorfit.createEngineApi(), settings.authorizationHeaderOrNull())
        } catch (exc: ResponseException) {
            val status = exc.response.status.value
            val raw = runCatching { exc.response.bodyAsText() }.getOrNull().orEmpty()
            val parsed = runCatching { EngineJson.decodeFromString<EngineErrorResp>(raw) }.getOrNull()
            val detail = parsed?.let { "${it.code}: ${it.message}" } ?: "Engine HTTP $status"
            throw EngineApiException(
                httpStatus = status,
                error = parsed,
                message = detail,
                cause = exc,
            )
        }
    }

    companion object {
        val EngineJson: Json = Json {
            ignoreUnknownKeys = true
            encodeDefaults = true
        }

        fun defaultEngineHttpClient(): HttpClient = HttpClient(httpEngineFactory) {
            expectSuccess = true
            install(ContentNegotiation) {
                json(EngineJson)
            }
        }

        fun mockEngineHttpClient(engine: HttpClientEngine): HttpClient = HttpClient(engine) {
            expectSuccess = true
            install(ContentNegotiation) {
                json(EngineJson)
            }
        }
    }
}
