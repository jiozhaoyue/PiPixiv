package com.mrl.pixiv.common.data.engine

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/**
 * 与 `engine/openapi.json` 严格对齐的 PixAll 引擎 REST API 数据契约。
 */
@Serializable
data class EngineErrorResp(
    val code: String,
    val message: String,
    val detail: JsonElement? = null,
    @SerialName("request_id")
    val requestId: String? = null,
)

@Serializable
data class EngineEventOut(
    val kind: String,
    val payload: JsonObject = JsonObject(emptyMap()),
    val at: String,
)

@Serializable
data class EngineStatusResp(
    val version: String,
    @SerialName("accounts_total")
    val accountsTotal: Int = 0,
    @SerialName("jobs_total")
    val jobsTotal: Int = 0,
    val files: Map<String, Int> = emptyMap(),
    @SerialName("events_recent")
    val eventsRecent: Int = 0,
)

@Serializable
data class EngineJobCreateReq(
    @SerialName("source_platform")
    val sourcePlatform: String = "pixiv",
    @SerialName("source_type")
    val sourceType: String,
    @SerialName("source_params")
    val sourceParams: JsonObject = JsonObject(emptyMap()),
    @SerialName("account_id")
    val accountId: String? = null,
    @SerialName("job_type")
    val jobType: String = "download",
)

@Serializable
data class EngineJobCreateResp(
    val id: String,
    val status: String,
    val found: Int? = null,
    val queued: Int? = null,
    val vetoed: Int? = null,
)

@Serializable
data class EngineJobOut(
    val id: String,
    val type: String,
    @SerialName("source_platform")
    val sourcePlatform: String,
    @SerialName("source_type")
    val sourceType: String,
    val status: String,
    val error: String = "",
    @SerialName("account_id")
    val accountId: String? = null,
)

@Serializable
data class EngineJobDetailOut(
    val id: String,
    val type: String,
    @SerialName("source_platform")
    val sourcePlatform: String,
    @SerialName("source_type")
    val sourceType: String,
    val status: String,
    val error: String = "",
    @SerialName("account_id")
    val accountId: String? = null,
    @SerialName("source_params")
    val sourceParams: JsonObject = JsonObject(emptyMap()),
)

@Serializable
data class EngineJobStatusOut(
    val id: String,
    val status: String,
)

@Serializable
data class EngineJobRetryOut(
    val id: String,
    val reset: Int,
)

@Serializable
data class EngineRuleCreateReq(
    val mode: String = "deny",
    @SerialName("rule_type")
    val ruleType: String,
    @SerialName("rule_value")
    val ruleValue: String,
    val scope: String = "global",
    @SerialName("scope_ref")
    val scopeRef: String? = null,
)

@Serializable
data class EngineRuleOut(
    val id: String,
    val mode: String,
    @SerialName("rule_type")
    val ruleType: String,
    @SerialName("rule_value")
    val ruleValue: String,
    val scope: String,
    @SerialName("scope_ref")
    val scopeRef: String? = null,
)

@Serializable
data class EngineDeleteResp(
    val deleted: Boolean,
    val id: String,
)

@Serializable
data class EngineAccountOut(
    val id: String,
    val platform: String,
    val alias: String,
    val status: String,
    @SerialName("token_masked")
    val tokenMasked: String,
    @SerialName("health_score")
    val healthScore: Double,
)

@Serializable
data class EngineLibraryFileOut(
    val id: String,
    val page: Int,
    val status: String,
    @SerialName("retry_count")
    val retryCount: Int = 0,
    @SerialName("last_error")
    val lastError: String = "",
    @SerialName("local_path")
    val localPath: String = "",
)

@Serializable
data class EngineLibraryItemOut(
    val platform: String,
    @SerialName("post_id")
    val postId: String,
    @SerialName("creator_id")
    val creatorId: String,
    @SerialName("creator_name")
    val creatorName: String = "",
    val title: String = "",
    @SerialName("post_type")
    val postType: String = "illust",
    @SerialName("cloud_status")
    val cloudStatus: String = "active",
    val tags: List<String> = emptyList(),
    val files: List<EngineLibraryFileOut> = emptyList(),
)

@Serializable
data class EngineLibraryListResp(
    val items: List<EngineLibraryItemOut> = emptyList(),
    val total: Int = 0,
    val offset: Int = 0,
    val limit: Int = 50,
)
