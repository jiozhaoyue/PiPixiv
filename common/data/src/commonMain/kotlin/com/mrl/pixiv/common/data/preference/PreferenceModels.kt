package com.mrl.pixiv.common.data.preference

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** 偏好会话探索模式。 */
@Serializable
enum class SessionExploreMode(val wireValue: String) {
    PURE("pure"),
    BALANCED("balanced"),
    EXPLORE("explore"),
}

/** 偏好频道配置（对齐 `contracts/preference-schema.json`）。 */
@Serializable
data class PreferenceChannel(
    val id: String,
    val name: String,
    val description: String = "",
    @SerialName("include_tags")
    val includeTags: List<String> = emptyList(),
    @SerialName("exclude_tags")
    val excludeTags: List<String> = emptyList(),
    @SerialName("explore_ratio_fit")
    val exploreRatioFit: Double = 0.80,
    @SerialName("explore_ratio_adjacent")
    val exploreRatioAdjacent: Double = 0.15,
    @SerialName("explore_ratio_fresh")
    val exploreRatioFresh: Double = 0.05,
    @SerialName("sm2_interval_days")
    val sm2IntervalDays: Double = 3.0,
    @SerialName("is_default")
    val isDefault: Boolean = false,
) {
    companion object {
        fun defaultPreset(): PreferenceChannel = PreferenceChannel(
            id = "default",
            name = "General",
            description = "Default general visual preference channel (80/15/5).",
            isDefault = true,
        )
    }
}

/** 幂等偏好反馈事件（同时作为本地离线 `sync_outbox` 记录与远端上传载荷）。 */
@Serializable
data class FeedbackEvent(
    @SerialName("event_id")
    val eventId: String,
    @SerialName("channel_id")
    val channelId: String = "default",
    @SerialName("post_id")
    val postId: String,
    val page: Int = 0,
    val action: String,
    val domain: RuleDomain? = null,
    val weight: Double = 1.0,
    val tags: List<String> = emptyList(),
    @SerialName("creator_id")
    val creatorId: String = "",
    @SerialName("loser_post_id")
    val loserPostId: String = "",
    @SerialName("loser_tags")
    val loserTags: List<String> = emptyList(),
    @SerialName("target_event_id")
    val targetEventId: String = "",
    val note: String = "",
    val undone: Boolean = false,
    val timestamp: String = "",
)

/** 单频道 L1 偏好模型权重快照（与 `pixall-vision` 字节级字段一致）。 */
@Serializable
data class LearnedPreferenceModel(
    @SerialName("channel_id")
    val channelId: String,
    @SerialName("model_kind")
    val modelKind: String = "hybrid",
    val bias: Double = 0.0,
    @SerialName("tag_weights")
    val tagWeights: Map<String, Double> = emptyMap(),
    @SerialName("creator_weights")
    val creatorWeights: Map<String, Double> = emptyMap(),
    @SerialName("embedding_weights")
    val embeddingWeights: List<Double> = emptyList(),
    @SerialName("l2_reg")
    val l2Reg: Double = 1.0,
    @SerialName("trained_samples")
    val trainedSamples: Int = 0,
    @SerialName("updated_at")
    val updatedAt: String = "",
)

/** SM-2 衰减复评卡片状态。 */
@Serializable
data class Sm2CardState(
    @SerialName("post_id")
    val postId: String,
    @SerialName("channel_id")
    val channelId: String = "default",
    val ease: Double = 2.5,
    @SerialName("interval_days")
    val intervalDays: Double = 1.0,
    val reps: Int = 0,
    @SerialName("next_review_at")
    val nextReviewAt: String = "",
)

/** 机械过滤规则快照（随口味包导入导出）。 */
@Serializable
data class TastePackRuleItem(
    val domain: RuleDomain? = null,
    @SerialName("list_kind")
    val listKind: RuleListKind? = null,
    @SerialName("entity_type")
    val entityType: RuleEntityType? = null,
    val priority: String? = null,
    val mode: String = "black",
    @SerialName("rule_type")
    val ruleType: String,
    @SerialName("rule_value")
    val ruleValue: String,
    val scope: String = "global",
    @SerialName("scope_ref")
    val scopeRef: String? = null,
)

/** 软删墓碑锁定记录（支持撤销）。 */
@Serializable
data class TombstoneEntry(
    @SerialName("post_id")
    val postId: String,
    val platform: String = "pixiv",
    val reason: String = "soft_delete",
    @SerialName("created_at")
    val createdAt: String = "",
)

/** 跨三端互通的口味包数据结构（对应 `contracts/preference-schema.json`）。 */
@Serializable
data class TastePackData(
    @SerialName("schema_version")
    val schemaVersion: Int = 1,
    @SerialName("exported_at")
    val exportedAt: String = "",
    @SerialName("source_app")
    val sourceApp: String = "pipixiv-pixall",
    val channels: List<PreferenceChannel> = emptyList(),
    val models: Map<String, LearnedPreferenceModel> = emptyMap(),
    val events: List<FeedbackEvent> = emptyList(),
    val rules: List<TastePackRuleItem> = emptyList(),
    val tombstones: List<TombstoneEntry> = emptyList(),
    @SerialName("sm2_states")
    val sm2States: List<Sm2CardState> = emptyList(),
    @SerialName("exposure_policy")
    val exposurePolicy: ExposurePolicyConfig? = null,
    @SerialName("search_popularity_policy")
    val searchPopularityPolicy: PopularSearchPolicyConfig? = null,
    @SerialName("download_ledger")
    val downloadLedger: List<DownloadLedgerEntry> = emptyList(),
    @SerialName("console_drivers")
    val consoleDrivers: List<ConsoleDriverEntry> = emptyList(),
)

/** 本地视觉爬虫缩略图候选蓄水池条目。 */
@Serializable
data class ReservoirItem(
    val platform: String = "pixiv",
    val postId: String,
    val creatorId: String = "",
    val creatorName: String = "",
    val title: String = "",
    val postType: String = "illust",
    val thumbUrl: String = "",
    val tags: List<String> = emptyList(),
    val bookmarkCount: Int = 0,
    val isR18: Boolean = false,
    val isAi: Boolean = false,
    val cloudDeleted: Boolean = false,
    val discoveredAt: String = "",
)

/** 单图可解释加减分理由条目。 */
@Serializable
data class ReasonChip(
    val kind: String,
    val key: String,
    val delta: Double,
)

/** 精选流展示条目（本地 L1 与远端 `pixall-engine` 共用结构）。 */
@Serializable
data class ScoredFeedItem(
    val postId: String,
    val creatorId: String = "",
    val creatorName: String = "",
    val title: String = "",
    val thumbUrl: String = "",
    val tags: List<String> = emptyList(),
    val bookmarkCount: Int = 0,
    val isR18: Boolean = false,
    val isAi: Boolean = false,
    val score: Double = 50.0,
    val uncertainty: Double = 1.0,
    val bucket: String = "fresh",
    val reasons: List<ReasonChip> = emptyList(),
    val fromRemote: Boolean = false,
)

/** 偏好校准二选一配对条目。 */
@Serializable
data class CalibrationPair(
    val firstPostId: String,
    val secondPostId: String,
)
