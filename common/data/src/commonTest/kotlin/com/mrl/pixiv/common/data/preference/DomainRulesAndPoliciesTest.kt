package com.mrl.pixiv.common.data.preference

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class DomainRulesAndPoliciesTest {
    @Test
    fun domainRulesRespectPriorityAndAllEntityTypes() {
        val candidate = DomainRuleCandidate(
            postId = "9001",
            creatorId = "42",
            title = "Blue Sunset",
            caption = "calm sea",
            tags = listOf("landscape", "anime_2026"),
            seriesId = "S-7",
            isAi = true,
            isR18 = false,
        )
        val rules = listOf(
            TastePackRuleItem(
                domain = RuleDomain.AI_FEED,
                listKind = RuleListKind.BLACK,
                entityType = RuleEntityType.AI_FLAG,
                mode = "black",
                ruleType = "keyword",
                ruleValue = "true",
            ),
            TastePackRuleItem(
                domain = RuleDomain.AI_FEED,
                listKind = RuleListKind.WHITE,
                entityType = RuleEntityType.CREATOR_ID,
                mode = "white",
                ruleType = "creator",
                ruleValue = "42",
            ),
            TastePackRuleItem(
                domain = RuleDomain.SEARCH,
                listKind = RuleListKind.BLACK,
                entityType = RuleEntityType.TAG_REGEX,
                mode = "black",
                ruleType = "tag",
                ruleValue = "^anime_\\d+$",
            ),
            TastePackRuleItem(
                domain = RuleDomain.RANKING,
                listKind = RuleListKind.ONLY_WHITE,
                entityType = RuleEntityType.SERIES_ID,
                mode = "white",
                ruleType = "keyword",
                ruleValue = "S-9",
            ),
            TastePackRuleItem(
                domain = RuleDomain.BOOKMARK,
                listKind = RuleListKind.BLACK,
                entityType = RuleEntityType.RATING,
                mode = "black",
                ruleType = "keyword",
                ruleValue = "all_ages",
            ),
            TastePackRuleItem(
                domain = RuleDomain.FOLLOWING,
                listKind = RuleListKind.BLACK,
                entityType = RuleEntityType.ACCOUNT_ID,
                mode = "black",
                ruleType = "keyword",
                ruleValue = "acct-1",
            ),
            TastePackRuleItem(
                domain = RuleDomain.HOME_RECOMMEND,
                listKind = RuleListKind.BLACK,
                entityType = RuleEntityType.POST_ID,
                mode = "black",
                ruleType = "keyword",
                ruleValue = "9001",
            ),
            TastePackRuleItem(
                domain = RuleDomain.NOVEL,
                listKind = RuleListKind.BLACK,
                entityType = RuleEntityType.KEYWORD,
                mode = "black",
                ruleType = "keyword",
                ruleValue = "calm",
            ),
        )

        assertFalse(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.AI_FEED).vetoed)
        assertTrue(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.SEARCH).vetoed)
        assertTrue(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.RANKING).vetoed)
        assertTrue(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.BOOKMARK).vetoed)
        assertTrue(
            DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.FOLLOWING, contextAccountId = "acct-1").vetoed,
        )
        assertFalse(
            DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.FOLLOWING, contextAccountId = "acct-2").vetoed,
        )
        assertTrue(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.HOME_RECOMMEND).vetoed)
        assertTrue(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.NOVEL).vetoed)
        assertFalse(DomainRuleEvaluator.evaluate(candidate, rules, RuleDomain.COMMENT).vetoed)
    }

    @Test
    fun exposurePolicyDefaultsToIgnoreAndRespectsExemptions() {
        val defaultPolicy = ExposurePolicyConfig()
        assertEquals(UnmarkedExposurePolicy.IGNORE_UNRECORDED, defaultPolicy.unmarkedAction)
        assertNull(defaultPolicy.resolveUnmarkedAction(RuleDomain.HOME_RECOMMEND, emptyList()))

        val hidePolicy = defaultPolicy.copy(unmarkedAction = UnmarkedExposurePolicy.PERMANENT_HIDE)
        assertNull(hidePolicy.resolveUnmarkedAction(RuleDomain.HOME_RECOMMEND, listOf("bookmark")))
        assertNull(hidePolicy.resolveUnmarkedAction(RuleDomain.SEARCH, emptyList()))
        assertEquals("permanent_hide", hidePolicy.resolveUnmarkedAction(RuleDomain.HOME_RECOMMEND, emptyList()))
    }

    @Test
    fun popularityPlanCoversThreeTiers() {
        val preview = buildPopularityPlan("sky", expandDeep = false)
        assertEquals(PopularSearchTier.POPULAR_PREVIEW, preview.selectedTier)
        assertEquals(30, preview.previewLimit)

        val deep = buildPopularityPlan("sky", expandDeep = true)
        assertEquals(PopularSearchTier.USERS_MILESTONE_SLICE, deep.selectedTier)
        assertTrue(deep.queries.any { it.contains("1000users入り") })

        val premium = buildPopularityPlan(
            "sky",
            PopularSearchPolicyConfig(premiumProxyEndpoint = "https://proxy.example/popular"),
            expandDeep = true,
        )
        assertEquals(PopularSearchTier.PREMIUM_PROXY_DIRECT, premium.selectedTier)
    }
}
