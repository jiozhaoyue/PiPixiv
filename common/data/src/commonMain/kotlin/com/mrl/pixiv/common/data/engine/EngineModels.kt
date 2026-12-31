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
    val jobType: String = "discover",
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
data class EngineJobPardonOut(
    val id: String,
    val pardoned: Int,
)

@Serializable
data class EngineRuleCreateReq(
    val mode: String = "black",
    @SerialName("rule_type")
    val ruleType: String,
    @SerialName("rule_value")
    val ruleValue: String,
    val scope: String = "global",
    @SerialName("scope_ref")
    val scopeRef: String? = null,
)

@Serializable
data class EngineRulesReevaluateOut(
    @SerialName("vetoed_post_ids")
    val vetoedPostIds: List<String> = emptyList(),
    val count: Int = 0,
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

@Serializable
data class EngineLibraryStatsResp(
    @SerialName("posts_total")
    val postsTotal: Int = 0,
    @SerialName("reservoir_total")
    val reservoirTotal: Int = 0,
    @SerialName("upgraded_total")
    val upgradedTotal: Int = 0,
    @SerialName("cloud_deleted_total")
    val cloudDeletedTotal: Int = 0,
    @SerialName("tombstoned_total")
    val tombstonedTotal: Int = 0,
    @SerialName("files_by_status")
    val filesByStatus: Map<String, Int> = emptyMap(),
    @SerialName("feedback_total")
    val feedbackTotal: Int = 0,
    @SerialName("channels_total")
    val channelsTotal: Int = 0,
)

@Serializable
data class EngineTombstoneReq(
    @SerialName("post_ids")
    val postIds: List<String>,
    val tombstone: Boolean = true,
    val reason: String = "soft_delete",
)

@Serializable
data class EngineTombstoneResp(
    val updated: Int = 0,
    val tombstone: Boolean = true,
)

@Serializable
data class EngineUpgradeReq(
    @SerialName("post_ids")
    val postIds: List<String>,
)

@Serializable
data class EngineUpgradeResp(
    val upgraded: Int = 0,
)

@Serializable
data class EngineFeedbackBatchReq(
    val events: List<com.mrl.pixiv.common.data.preference.FeedbackEvent>,
)

@Serializable
data class EngineFeedbackBatchResp(
    val accepted: Int = 0,
    val duplicates: Int = 0,
    @SerialName("total_events")
    val totalEvents: Int = 0,
)

@Serializable
data class EngineFeedReasonDto(
    val kind: String = "tag",
    val key: String = "",
    val delta: Double = 0.0,
)

@Serializable
data class EngineFeedItemDto(
    val platform: String = "pixiv",
    @SerialName("post_id")
    val postId: String,
    @SerialName("creator_id")
    val creatorId: String = "",
    @SerialName("creator_name")
    val creatorName: String = "",
    val title: String = "",
    @SerialName("post_type")
    val postType: String = "illust",
    @SerialName("thumb_url")
    val thumbUrl: String = "",
    val tags: List<String> = emptyList(),
    @SerialName("pool_stage")
    val poolStage: String = "reservoir",
    @SerialName("bookmark_count")
    val bookmarkCount: Int = 0,
    @SerialName("is_r18")
    val isR18: Boolean = false,
    @SerialName("is_ai")
    val isAi: Boolean = false,
    val score: Double = 50.0,
    val bucket: String = "fresh",
    val reasons: List<EngineFeedReasonDto> = emptyList(),
)

@Serializable
data class EngineFeedResp(
    @SerialName("channel_id")
    val channelId: String = "default",
    val mode: String = "balanced",
    val items: List<EngineFeedItemDto> = emptyList(),
)

@Serializable
data class EngineTrainReq(
    @SerialName("channel_id")
    val channelId: String = "default",
    @SerialName("l2_reg")
    val l2Reg: Double = 1.0,
    val epochs: Int = 80,
)

@Serializable
data class EngineTrainResp(
    @SerialName("channel_id")
    val channelId: String = "default",
    @SerialName("model_kind")
    val modelKind: String = "hybrid",
    val bias: Double = 0.0,
    @SerialName("tag_weights")
    val tagWeights: Map<String, Double> = emptyMap(),
    @SerialName("creator_weights")
    val creatorWeights: Map<String, Double> = emptyMap(),
    @SerialName("trained_samples")
    val trainedSamples: Int = 0,
    @SerialName("backend_used")
    val backendUsed: String = "builtin_l1",
    @SerialName("updated_at")
    val updatedAt: String = "",
)

@Serializable
data class EnginePreferenceStatusResp(
    val enabled: Boolean = true,
    val module: String = "preference",
    val mode: String = "builtin_l1",
    @SerialName("vector_backends")
    val vectorBackends: Map<String, Boolean> = emptyMap(),
    @SerialName("trained_channels")
    val trainedChannels: List<String> = emptyList(),
)

@Serializable
data class EngineVisionStatusResp(
    @SerialName("local_package_installed")
    val localPackageInstalled: Boolean = false,
    @SerialName("onnxruntime_installed")
    val onnxruntimeInstalled: Boolean = false,
    @SerialName("remote_endpoint")
    val remoteEndpoint: String = "",
    val mode: String = "builtin_l1",
    @SerialName("vector_backends")
    val vectorBackends: Map<String, Boolean> = emptyMap(),
)

@Serializable
data class EngineRuleEvalReq(
    val domain: String = "HOME_RECOMMEND",
    @SerialName("post_id")
    val postId: String,
    @SerialName("creator_id")
    val creatorId: String = "",
    val title: String = "",
    val tags: List<String> = emptyList(),
    val caption: String = "",
    @SerialName("series_id")
    val seriesId: String? = null,
    @SerialName("is_ai")
    val isAi: Boolean = false,
    @SerialName("is_r18")
    val isR18: Boolean = false,
    val rating: String? = null,
    @SerialName("context_account_id")
    val contextAccountId: String? = null,
    @SerialName("context_target")
    val contextTarget: String? = null,
)

@Serializable
data class EngineRuleEvalResp(
    val vetoed: Boolean = false,
    val reason: String = "",
    val domain: String = "HOME_RECOMMEND",
)

@Serializable
data class EngineExposureRecordReq(
    @SerialName("post_id")
    val postId: String,
    @SerialName("channel_id")
    val channelId: String = "default",
    val domain: String = "HOME_RECOMMEND",
    @SerialName("completed_actions")
    val completedActions: List<String> = emptyList(),
    val tags: List<String> = emptyList(),
    @SerialName("creator_id")
    val creatorId: String = "",
    @SerialName("event_id")
    val eventId: String? = null,
)

@Serializable
data class EngineExposureRecordResp(
    val recorded: Boolean = false,
    val action: String? = null,
    @SerialName("event_id")
    val eventId: String? = null,
)

@Serializable
data class EnginePopularityPlanReq(
    val word: String,
    @SerialName("expand_deep")
    val expandDeep: Boolean = true,
    val policy: com.mrl.pixiv.common.data.preference.PopularSearchPolicyConfig? = null,
)

@Serializable
data class EngineLedgerHandoffReq(
    @SerialName("target_engine")
    val targetEngine: String,
    @SerialName("flushed_byte_offset")
    val flushedByteOffset: Long? = null,
    @SerialName("total_bytes")
    val totalBytes: Long? = null,
    @SerialName("temp_path")
    val tempPath: String? = null,
    @SerialName("crawler_cursor")
    val crawlerCursor: String? = null,
    @SerialName("expected_token")
    val expectedToken: Long? = null,
)
