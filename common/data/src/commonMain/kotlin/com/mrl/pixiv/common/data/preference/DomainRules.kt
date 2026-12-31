package com.mrl.pixiv.common.data.preference

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** 跨仓 9 域枚举（单源对齐 `contracts/preference-schema.json` v1.1）。 */
@Serializable
enum class RuleDomain {
    HOME_RECOMMEND,
    SEARCH,
    RANKING,
    FOLLOWING,
    BOOKMARK,
    CRAWLER_ENQUEUE,
    AI_FEED,
    NOVEL,
    COMMENT,
}

/** 跨仓 3 类名单枚举。 */
@Serializable
enum class RuleListKind {
    BLACK,
    WHITE,
    ONLY_WHITE,
}

/** 跨仓 9 类匹配实体枚举。 */
@Serializable
enum class RuleEntityType {
    CREATOR_ID,
    POST_ID,
    TAG_EXACT,
    TAG_REGEX,
    KEYWORD,
    SERIES_ID,
    AI_FLAG,
    RATING,
    ACCOUNT_ID,
}

/** 系统推荐流未打标曝光处置策略（出厂默认 `IGNORE_UNRECORDED`）。 */
@Serializable
enum class UnmarkedExposurePolicy {
    IGNORE_UNRECORDED,
    WEAK_DISLIKE,
    IMPLICIT_DISLIKE,
    PERMANENT_HIDE,
}

/** 热度排序三档策略枚举。 */
@Serializable
enum class PopularSearchTier {
    POPULAR_PREVIEW,
    USERS_MILESTONE_SLICE,
    PREMIUM_PROXY_DIRECT,
}

/** 可配置未打标曝光策略载荷。 */
@Serializable
data class ExposurePolicyConfig(
    @SerialName("unmarked_action")
    val unmarkedAction: UnmarkedExposurePolicy = UnmarkedExposurePolicy.IGNORE_UNRECORDED,
    @SerialName("exempt_actions")
    val exemptActions: List<String> = DEFAULT_EXEMPT_ACTIONS,
    val domains: List<RuleDomain> = listOf(RuleDomain.HOME_RECOMMEND),
) {
    /** 依据当前配置判定是否需要记录未打标曝光负反馈；命中豁免或默认策略时返回 `null`。 */
    fun resolveUnmarkedAction(
        domain: RuleDomain,
        completedActions: Collection<String>,
    ): String? {
        if (domains.isNotEmpty() && domain !in domains) return null
        val exempt = exemptActions.map(String::lowercase).toSet()
        if (completedActions.any { it.lowercase() in exempt }) return null
        return when (unmarkedAction) {
            UnmarkedExposurePolicy.IGNORE_UNRECORDED -> null
            UnmarkedExposurePolicy.WEAK_DISLIKE -> "weak_dislike"
            UnmarkedExposurePolicy.IMPLICIT_DISLIKE -> "implicit_dislike"
            UnmarkedExposurePolicy.PERMANENT_HIDE -> "permanent_hide"
        }
    }

    companion object {
        val DEFAULT_EXEMPT_ACTIONS: List<String> = listOf("bookmark", "like", "save", "download", "tag_add")
    }
}

/** 三档热度检索策略配置。 */
@Serializable
data class PopularSearchPolicyConfig(
    @SerialName("enabled_tiers")
    val enabledTiers: List<PopularSearchTier> = listOf(
        PopularSearchTier.POPULAR_PREVIEW,
        PopularSearchTier.USERS_MILESTONE_SLICE,
        PopularSearchTier.PREMIUM_PROXY_DIRECT,
    ),
    @SerialName("milestone_tags")
    val milestoneTags: List<String> = DEFAULT_MILESTONE_TAGS,
    @SerialName("premium_proxy_endpoint")
    val premiumProxyEndpoint: String? = null,
) {
    companion object {
        val DEFAULT_MILESTONE_TAGS: List<String> = listOf("1000users入り", "5000users入り", "10000users入り")
        const val POPULAR_PREVIEW_LIMIT: Int = 30
    }
}

/** 三档热度执行计划输出。 */
@Serializable
data class PopularSearchPlan(
    val word: String,
    @SerialName("selected_tier")
    val selectedTier: PopularSearchTier,
    @SerialName("fallback_chain")
    val fallbackChain: List<PopularSearchTier>,
    val queries: List<String>,
    @SerialName("coverage_status")
    val coverageStatus: String,
    @SerialName("preview_limit")
    val previewLimit: Int? = null,
)

/** 按可见配置生成三档热度检索计划（显式披露档位与覆盖范围）。 */
fun buildPopularityPlan(
    word: String,
    policy: PopularSearchPolicyConfig = PopularSearchPolicyConfig(),
    expandDeep: Boolean = true,
): PopularSearchPlan {
    val cleanWord = word.trim()
    val enabled = policy.enabledTiers.toSet()
    val hasPremium = PopularSearchTier.PREMIUM_PROXY_DIRECT in enabled &&
        !policy.premiumProxyEndpoint.isNullOrBlank()
    val hasMilestone = PopularSearchTier.USERS_MILESTONE_SLICE in enabled &&
        policy.milestoneTags.isNotEmpty()
    val hasPreview = PopularSearchTier.POPULAR_PREVIEW in enabled

    val chain = buildList {
        if (hasPremium) add(PopularSearchTier.PREMIUM_PROXY_DIRECT)
        if (hasMilestone) add(PopularSearchTier.USERS_MILESTONE_SLICE)
        if (hasPreview) add(PopularSearchTier.POPULAR_PREVIEW)
    }
    require(chain.isNotEmpty()) { "至少需要启用一档热度策略" }

    return when {
        hasPremium -> PopularSearchPlan(
            word = cleanWord,
            selectedTier = PopularSearchTier.PREMIUM_PROXY_DIRECT,
            fallbackChain = chain,
            queries = listOf(cleanWord),
            coverageStatus = "full_premium_direct",
            previewLimit = null,
        )

        expandDeep && hasMilestone -> PopularSearchPlan(
            word = cleanWord,
            selectedTier = PopularSearchTier.USERS_MILESTONE_SLICE,
            fallbackChain = chain,
            queries = policy.milestoneTags.map { "$cleanWord $it".trim() },
            coverageStatus = "milestone_time_slice",
            previewLimit = null,
        )

        hasPreview -> PopularSearchPlan(
            word = cleanWord,
            selectedTier = PopularSearchTier.POPULAR_PREVIEW,
            fallbackChain = chain,
            queries = listOf(cleanWord),
            coverageStatus = "preview_limited_30",
            previewLimit = PopularSearchPolicyConfig.POPULAR_PREVIEW_LIMIT,
        )

        else -> PopularSearchPlan(
            word = cleanWord,
            selectedTier = PopularSearchTier.USERS_MILESTONE_SLICE,
            fallbackChain = chain,
            queries = policy.milestoneTags.map { "$cleanWord $it".trim() },
            coverageStatus = "milestone_time_slice",
            previewLimit = null,
        )
    }
}

/** 统一任务账本条目（与 `pixall-engine` `/api/v1/ledger` 字段逐字对齐）。 */
@Serializable
data class DownloadLedgerEntry(
    @SerialName("illust_id")
    val illustId: Long,
    @SerialName("page_index")
    val pageIndex: Int = 0,
    @SerialName("attempt_token")
    val attemptToken: Long = 1L,
    @SerialName("active_engine")
    val activeEngine: String = ENGINE_NATIVE,
    val status: String = STATUS_PENDING,
    @SerialName("byte_offset")
    val byteOffset: Long = 0L,
    @SerialName("total_bytes")
    val totalBytes: Long? = null,
    @SerialName("temp_path")
    val tempPath: String? = null,
    @SerialName("crawler_cursor")
    val crawlerCursor: String? = null,
    @SerialName("source_url")
    val sourceUrl: String? = null,
    @SerialName("updated_at")
    val updatedAt: String = "",
) {
    companion object {
        const val ENGINE_NATIVE = "pipixiv_native"
        const val ENGINE_REMOTE = "pixall_engine"
        const val ENGINE_LOCAL_CRAWLER = "local_crawler"

        const val STATUS_PENDING = "pending"
        const val STATUS_RUNNING = "running"
        const val STATUS_PAUSED = "paused"
        const val STATUS_SUCCEEDED = "succeeded"
        const val STATUS_FAILED = "failed"
        const val STATUS_DEAD = "dead"
    }
}

/** 可插拔外部控制台驱动注册表条目（全部外显可调，零隐藏硬编码端点）。 */
@Serializable
data class ConsoleDriverEntry(
    val id: String,
    val kind: String,
    val enabled: Boolean = false,
    @SerialName("base_url")
    val baseUrl: String? = null,
    @SerialName("is_default")
    val isDefault: Boolean = false,
) {
    companion object {
        fun defaultSeeds(): List<ConsoleDriverEntry> = listOf(
            ConsoleDriverEntry(id = "builtin_jobs", kind = "builtin_jobs", enabled = true, isDefault = true),
            ConsoleDriverEntry(id = "swagger_docs", kind = "swagger_docs", enabled = true, baseUrl = "/docs"),
            ConsoleDriverEntry(id = "ariang", kind = "ariang", enabled = false, baseUrl = null),
            ConsoleDriverEntry(id = "crawlab_lite", kind = "crawlab_lite", enabled = false, baseUrl = null),
            ConsoleDriverEntry(id = "fiftyone", kind = "fiftyone", enabled = false, baseUrl = null),
        )
    }
}

/** 分域求值候选作品快照。 */
data class DomainRuleCandidate(
    val postId: String,
    val creatorId: String = "",
    val title: String = "",
    val caption: String = "",
    val tags: List<String> = emptyList(),
    val seriesId: String? = null,
    val isAi: Boolean = false,
    val isR18: Boolean = false,
    val rating: String? = null,
    val accountId: String? = null,
)

/** 分域规则求值结果。 */
data class DomainRuleDecision(
    val vetoed: Boolean,
    val reason: String,
)

/**
 * 强类型 9×3×9 分域枚举规则求值器。
 * 冲突求值固定顺序：域内白名单 → 域内 `ONLY_WHITE` 校验 → 域内黑名单 → 全局默认放行。
 */
object DomainRuleEvaluator {
    fun evaluate(
        candidate: DomainRuleCandidate,
        rules: List<TastePackRuleItem>,
        domain: RuleDomain,
        contextAccountId: String? = null,
        contextTarget: String? = null,
    ): DomainRuleDecision {
        val applicable = rules.filter { rule ->
            (rule.domain ?: RuleDomain.CRAWLER_ENQUEUE) == domain &&
                scopeMatches(rule, candidate, contextAccountId, contextTarget)
        }

        // 1. 域内显式白名单优先放行
        applicable.firstOrNull { rule ->
            resolvedListKind(rule) == RuleListKind.WHITE &&
                entityMatches(rule, candidate, contextAccountId)
        }?.let { hit ->
            return DomainRuleDecision(
                vetoed = false,
                reason = "domain_white:$domain:${resolvedEntityType(hit)}:${hit.ruleValue}",
            )
        }

        // 2. 域内 ONLY_WHITE 约束
        val onlyWhites = applicable.filter { resolvedListKind(it) == RuleListKind.ONLY_WHITE }
        if (onlyWhites.isNotEmpty() && onlyWhites.none { entityMatches(it, candidate, contextAccountId) }) {
            return DomainRuleDecision(
                vetoed = true,
                reason = "domain_only_white_miss:$domain",
            )
        }

        // 3. 域内黑名单否决
        applicable.firstOrNull { rule ->
            resolvedListKind(rule) == RuleListKind.BLACK &&
                entityMatches(rule, candidate, contextAccountId)
        }?.let { hit ->
            return DomainRuleDecision(
                vetoed = true,
                reason = "domain_black:$domain:${resolvedEntityType(hit)}:${hit.ruleValue}",
            )
        }

        // 4. 全局默认放行
        return DomainRuleDecision(vetoed = false, reason = "global_default:$domain")
    }

    private fun resolvedListKind(rule: TastePackRuleItem): RuleListKind =
        rule.listKind ?: when {
            rule.mode == "white" && rule.scope == "creator" -> RuleListKind.ONLY_WHITE
            rule.mode == "white" -> RuleListKind.WHITE
            else -> RuleListKind.BLACK
        }

    private fun resolvedEntityType(rule: TastePackRuleItem): RuleEntityType =
        rule.entityType ?: when (rule.ruleType) {
            "tag" -> RuleEntityType.TAG_EXACT
            "creator" -> RuleEntityType.CREATOR_ID
            else -> RuleEntityType.KEYWORD
        }

    private fun scopeMatches(
        rule: TastePackRuleItem,
        candidate: DomainRuleCandidate,
        contextAccountId: String?,
        contextTarget: String?,
    ): Boolean = when (rule.scope) {
        "global" -> true
        "account" -> !rule.scopeRef.isNullOrBlank() && rule.scopeRef == contextAccountId
        "target" -> !rule.scopeRef.isNullOrBlank() && rule.scopeRef == contextTarget
        "creator" -> !rule.scopeRef.isNullOrBlank() && rule.scopeRef == candidate.creatorId
        else -> false
    }

    private fun entityMatches(
        rule: TastePackRuleItem,
        candidate: DomainRuleCandidate,
        contextAccountId: String?,
    ): Boolean {
        val raw = rule.ruleValue.trim()
        val low = raw.lowercase()
        return when (resolvedEntityType(rule)) {
            RuleEntityType.CREATOR_ID -> candidate.creatorId.lowercase() == low
            RuleEntityType.POST_ID -> candidate.postId.lowercase() == low
            RuleEntityType.TAG_EXACT -> candidate.tags.any { it.lowercase() == low }
            RuleEntityType.TAG_REGEX -> runCatching {
                val regex = Regex(raw, RegexOption.IGNORE_CASE)
                candidate.tags.any { regex.containsMatchIn(it) }
            }.getOrDefault(false)

            RuleEntityType.KEYWORD ->
                candidate.title.lowercase().contains(low) || candidate.caption.lowercase().contains(low)

            RuleEntityType.SERIES_ID ->
                !candidate.seriesId.isNullOrBlank() && candidate.seriesId.lowercase() == low

            RuleEntityType.AI_FLAG -> candidate.isAi == (low in setOf("1", "true", "yes", "ai"))
            RuleEntityType.RATING -> {
                val rating = (candidate.rating ?: if (candidate.isR18) "r18" else "all_ages").lowercase()
                rating == low
            }

            RuleEntityType.ACCOUNT_ID -> {
                val acct = (contextAccountId ?: candidate.accountId).orEmpty().lowercase()
                acct.isNotEmpty() && acct == low
            }
        }
    }
}
