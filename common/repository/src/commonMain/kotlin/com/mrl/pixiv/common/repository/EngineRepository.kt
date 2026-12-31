package com.mrl.pixiv.common.repository

import com.mrl.pixiv.common.data.engine.EngineAccountOut
import com.mrl.pixiv.common.data.engine.EngineDeleteResp
import com.mrl.pixiv.common.data.engine.EngineErrorResp
import com.mrl.pixiv.common.data.engine.EngineEventOut
import com.mrl.pixiv.common.data.engine.EngineFeedResp
import com.mrl.pixiv.common.data.engine.EngineFeedbackBatchReq
import com.mrl.pixiv.common.data.engine.EngineFeedbackBatchResp
import com.mrl.pixiv.common.data.engine.EngineJobCreateReq
import com.mrl.pixiv.common.data.engine.EngineJobCreateResp
import com.mrl.pixiv.common.data.engine.EngineJobDetailOut
import com.mrl.pixiv.common.data.engine.EngineJobOut
import com.mrl.pixiv.common.data.engine.EngineJobPardonOut
import com.mrl.pixiv.common.data.engine.EngineJobRetryOut
import com.mrl.pixiv.common.data.engine.EngineJobStatusOut
import com.mrl.pixiv.common.data.engine.EngineLibraryListResp
import com.mrl.pixiv.common.data.engine.EngineLibraryStatsResp
import com.mrl.pixiv.common.data.engine.EnginePreferenceStatusResp
import com.mrl.pixiv.common.data.engine.EngineRuleCreateReq
import com.mrl.pixiv.common.data.engine.EngineRuleOut
import com.mrl.pixiv.common.data.engine.EngineRulesReevaluateOut
import com.mrl.pixiv.common.data.engine.EngineStatusResp
import com.mrl.pixiv.common.data.engine.EngineTombstoneReq
import com.mrl.pixiv.common.data.engine.EngineTombstoneResp
import com.mrl.pixiv.common.data.engine.EngineTrainReq
import com.mrl.pixiv.common.data.engine.EngineTrainResp
import com.mrl.pixiv.common.data.engine.EngineUpgradeReq
import com.mrl.pixiv.common.data.engine.EngineUpgradeResp
import com.mrl.pixiv.common.data.engine.EngineVisionStatusResp
import com.mrl.pixiv.common.data.preference.FeedbackEvent
import com.mrl.pixiv.common.data.preference.PreferenceChannel
import com.mrl.pixiv.common.data.setting.EngineSettings
import com.mrl.pixiv.common.datasource.remote.EngineApi
import com.mrl.pixiv.common.datasource.remote.createEngineApi
import com.mrl.pixiv.common.network.httpEngineFactory
import com.mrl.pixiv.common.repository.preference.LocalPreferenceEngine
import de.jensklingenberg.ktorfit.Ktorfit
import io.ktor.client.HttpClient
import io.ktor.client.engine.HttpClientEngine
import io.ktor.client.plugins.ResponseException
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.plugins.websocket.WebSockets
import io.ktor.client.plugins.websocket.webSocket
import io.ktor.client.statement.bodyAsText
import io.ktor.serialization.kotlinx.json.json
import io.ktor.websocket.Frame
import io.ktor.websocket.readText
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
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
        jobType: String = "discover",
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

    suspend fun pardonJob(jobId: String): EngineJobPardonOut = withApi { api, auth ->
        api.pardonJob(jobId = jobId, authorization = auth)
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
        mode: String = "black",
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

    suspend fun reevaluateRules(): EngineRulesReevaluateOut = withApi { api, auth ->
        api.reevaluateRules(authorization = auth)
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

    suspend fun getLibraryStats(): EngineLibraryStatsResp = withApi { api, auth ->
        api.getLibraryStats(authorization = auth)
    }

    suspend fun setTombstone(
        postIds: List<String>,
        tombstone: Boolean = true,
        reason: String = "soft_delete",
    ): EngineTombstoneResp = withApi { api, auth ->
        api.setTombstone(
            body = EngineTombstoneReq(postIds = postIds, tombstone = tombstone, reason = reason),
            authorization = auth,
        )
    }

    suspend fun upgradeLibrary(postIds: List<String>): EngineUpgradeResp = withApi { api, auth ->
        api.upgradeLibrary(body = EngineUpgradeReq(postIds = postIds), authorization = auth)
    }

    suspend fun listChannels(): List<PreferenceChannel> = withApi { api, auth ->
        api.listChannels(authorization = auth)
    }

    suspend fun upsertChannel(channel: PreferenceChannel): PreferenceChannel = withApi { api, auth ->
        api.upsertChannel(body = channel, authorization = auth)
    }

    suspend fun submitFeedback(events: List<FeedbackEvent>): EngineFeedbackBatchResp = withApi { api, auth ->
        api.submitFeedbackBatch(body = EngineFeedbackBatchReq(events = events), authorization = auth)
    }

    /** 将本地离线 `sync_outbox` 中的反馈事件幂等补推至 `pixall-engine`。 */
    suspend fun flushOutbox(localEngine: LocalPreferenceEngine): EngineFeedbackBatchResp {
        val pending = localEngine.pendingOutboxEvents()
        if (pending.isEmpty()) return EngineFeedbackBatchResp(accepted = 0, duplicates = 0, totalEvents = 0)
        val resp = submitFeedback(pending)
        localEngine.markOutboxSynced(pending.map(FeedbackEvent::eventId))
        return resp
    }

    suspend fun getCuratedFeed(
        channelId: String = "default",
        mode: String = "balanced",
        limit: Int = 30,
    ): EngineFeedResp = withApi { api, auth ->
        api.getCuratedFeed(
            query = mapOf(
                "channel_id" to channelId,
                "mode" to mode,
                "limit" to limit.toString(),
            ),
            authorization = auth,
        )
    }

    suspend fun getPreferenceStatus(): EnginePreferenceStatusResp = withApi { api, auth ->
        api.getPreferenceStatus(authorization = auth)
    }

    suspend fun trainPreference(
        channelId: String = "default",
        l2Reg: Double = 1.0,
        epochs: Int = 80,
    ): EngineTrainResp = withApi { api, auth ->
        api.trainPreference(
            body = EngineTrainReq(channelId = channelId, l2Reg = l2Reg, epochs = epochs),
            authorization = auth,
        )
    }

    suspend fun getVisionStatus(): EngineVisionStatusResp = withApi { api, auth ->
        api.getVisionStatus(authorization = auth)
    }

    suspend fun evaluateDomainRules(
        body: com.mrl.pixiv.common.data.engine.EngineRuleEvalReq,
    ): com.mrl.pixiv.common.data.engine.EngineRuleEvalResp = withApi { api, auth ->
        api.evaluateRules(body = body, authorization = auth)
    }

    suspend fun getExposurePolicy(): com.mrl.pixiv.common.data.preference.ExposurePolicyConfig =
        withApi { api, auth -> api.getExposurePolicy(authorization = auth) }

    suspend fun updateExposurePolicy(
        config: com.mrl.pixiv.common.data.preference.ExposurePolicyConfig,
    ): com.mrl.pixiv.common.data.preference.ExposurePolicyConfig = withApi { api, auth ->
        api.putExposurePolicy(body = config, authorization = auth)
    }

    suspend fun recordExposure(
        body: com.mrl.pixiv.common.data.engine.EngineExposureRecordReq,
    ): com.mrl.pixiv.common.data.engine.EngineExposureRecordResp = withApi { api, auth ->
        api.recordExposure(body = body, authorization = auth)
    }

    suspend fun planPopularitySearch(
        body: com.mrl.pixiv.common.data.engine.EnginePopularityPlanReq,
    ): com.mrl.pixiv.common.data.preference.PopularSearchPlan = withApi { api, auth ->
        api.planPopularitySearch(body = body, authorization = auth)
    }

    suspend fun listLedger(
        activeEngine: String? = null,
        status: String? = null,
    ): List<com.mrl.pixiv.common.data.preference.DownloadLedgerEntry> = withApi { api, auth ->
        val query = buildMap {
            if (!activeEngine.isNullOrBlank()) put("active_engine", activeEngine)
            if (!status.isNullOrBlank()) put("status", status)
        }
        api.listLedger(query = query, authorization = auth)
    }

    suspend fun handoffLedger(
        illustId: Long,
        pageIndex: Int,
        body: com.mrl.pixiv.common.data.engine.EngineLedgerHandoffReq,
    ): com.mrl.pixiv.common.data.preference.DownloadLedgerEntry = withApi { api, auth ->
        api.handoffLedger(illustId = illustId, pageIndex = pageIndex, body = body, authorization = auth)
    }

    suspend fun listConsoles(): List<com.mrl.pixiv.common.data.preference.ConsoleDriverEntry> =
        withApi { api, auth -> api.listConsoles(authorization = auth) }

    suspend fun saveConsoles(
        drivers: List<com.mrl.pixiv.common.data.preference.ConsoleDriverEntry>,
    ): List<com.mrl.pixiv.common.data.preference.ConsoleDriverEntry> = withApi { api, auth ->
        api.saveConsoles(body = drivers, authorization = auth)
    }

    /** 返回引擎原生 FastAPI 交互式 Swagger UI 地址（局域网直连，零自写前端）。 */
    fun swaggerDocsUrl(): String = "${settingsProvider().normalizedBaseUrl()}/docs"

    /** 订阅引擎 `/api/v1/ws/events` 实时事件流（忽略心跳 `ping` 帧）。 */
    fun observeEvents(): Flow<EngineEventOut> = flow {
        val settings = settingsProvider()
        val baseUrl = settings.normalizedBaseUrl()
        val wsBase = when {
            baseUrl.startsWith("https://") -> "wss://${baseUrl.removePrefix("https://")}"
            baseUrl.startsWith("http://") -> "ws://${baseUrl.removePrefix("http://")}"
            else -> throw IllegalArgumentException("Engine baseUrl must start with http:// or https://")
        }
        val tokenQuery = settings.bearerToken.trim().takeIf { it.isNotEmpty() }?.let { "?token=$it" }.orEmpty()
        httpClient.webSocket(urlString = "$wsBase/api/v1/ws/events$tokenQuery") {
            for (frame in incoming) {
                if (frame is Frame.Text) {
                    val text = frame.readText()
                    if (text.contains("\"ping\"")) continue
                    val parsed = runCatching { EngineJson.decodeFromString<EngineEventOut>(text) }.getOrNull()
                    if (parsed != null) emit(parsed)
                }
            }
        }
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
            install(WebSockets)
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
