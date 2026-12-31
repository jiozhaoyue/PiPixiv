package com.mrl.pixiv.common.datasource.remote

import com.mrl.pixiv.common.data.engine.EngineAccountOut
import com.mrl.pixiv.common.data.engine.EngineDeleteResp
import com.mrl.pixiv.common.data.engine.EngineExposureRecordReq
import com.mrl.pixiv.common.data.engine.EngineExposureRecordResp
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
import com.mrl.pixiv.common.data.engine.EngineLedgerHandoffReq
import com.mrl.pixiv.common.data.engine.EngineLibraryListResp
import com.mrl.pixiv.common.data.engine.EngineLibraryStatsResp
import com.mrl.pixiv.common.data.engine.EnginePopularityPlanReq
import com.mrl.pixiv.common.data.engine.EnginePreferenceStatusResp
import com.mrl.pixiv.common.data.engine.EngineRuleCreateReq
import com.mrl.pixiv.common.data.engine.EngineRuleEvalReq
import com.mrl.pixiv.common.data.engine.EngineRuleEvalResp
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
import com.mrl.pixiv.common.data.preference.ConsoleDriverEntry
import com.mrl.pixiv.common.data.preference.DownloadLedgerEntry
import com.mrl.pixiv.common.data.preference.ExposurePolicyConfig
import com.mrl.pixiv.common.data.preference.PopularSearchPlan
import com.mrl.pixiv.common.data.preference.PopularSearchPolicyConfig
import com.mrl.pixiv.common.data.preference.PreferenceChannel
import de.jensklingenberg.ktorfit.http.Body
import de.jensklingenberg.ktorfit.http.DELETE
import de.jensklingenberg.ktorfit.http.GET
import de.jensklingenberg.ktorfit.http.Header
import de.jensklingenberg.ktorfit.http.Headers
import de.jensklingenberg.ktorfit.http.POST
import de.jensklingenberg.ktorfit.http.PUT
import de.jensklingenberg.ktorfit.http.Path
import de.jensklingenberg.ktorfit.http.QueryMap

interface EngineApi {
    @GET("api/v1/status")
    suspend fun getStatus(
        @Header("Authorization") authorization: String? = null,
    ): EngineStatusResp

    @GET("api/v1/accounts")
    suspend fun listAccounts(
        @Header("Authorization") authorization: String? = null,
    ): List<EngineAccountOut>

    @DELETE("api/v1/accounts/{accountId}")
    suspend fun deleteAccount(
        @Path("accountId") accountId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineDeleteResp

    @GET("api/v1/jobs")
    suspend fun listJobs(
        @Header("Authorization") authorization: String? = null,
    ): List<EngineJobOut>

    @Headers("Content-Type: application/json")
    @POST("api/v1/jobs")
    suspend fun createJob(
        @Body body: EngineJobCreateReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobCreateResp

    @GET("api/v1/jobs/{jobId}")
    suspend fun getJob(
        @Path("jobId") jobId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobDetailOut

    @POST("api/v1/jobs/{jobId}/pause")
    suspend fun pauseJob(
        @Path("jobId") jobId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobStatusOut

    @POST("api/v1/jobs/{jobId}/resume")
    suspend fun resumeJob(
        @Path("jobId") jobId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobStatusOut

    @POST("api/v1/jobs/{jobId}/cancel")
    suspend fun cancelJob(
        @Path("jobId") jobId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobStatusOut

    @POST("api/v1/jobs/{jobId}/retry")
    suspend fun retryJob(
        @Path("jobId") jobId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobRetryOut

    @POST("api/v1/jobs/{jobId}/pardon")
    suspend fun pardonJob(
        @Path("jobId") jobId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineJobPardonOut

    @GET("api/v1/rules")
    suspend fun listRules(
        @QueryMap query: Map<String, String> = emptyMap(),
        @Header("Authorization") authorization: String? = null,
    ): List<EngineRuleOut>

    @Headers("Content-Type: application/json")
    @POST("api/v1/rules")
    suspend fun createRule(
        @Body body: EngineRuleCreateReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineRuleOut

    @DELETE("api/v1/rules/{ruleId}")
    suspend fun deleteRule(
        @Path("ruleId") ruleId: String,
        @Header("Authorization") authorization: String? = null,
    ): EngineDeleteResp

    @POST("api/v1/rules/reevaluate")
    suspend fun reevaluateRules(
        @Header("Authorization") authorization: String? = null,
    ): EngineRulesReevaluateOut

    @GET("api/v1/library")
    suspend fun listLibrary(
        @QueryMap query: Map<String, String> = emptyMap(),
        @Header("Authorization") authorization: String? = null,
    ): EngineLibraryListResp

    @GET("api/v1/library/stats")
    suspend fun getLibraryStats(
        @Header("Authorization") authorization: String? = null,
    ): EngineLibraryStatsResp

    @Headers("Content-Type: application/json")
    @POST("api/v1/library/tombstone")
    suspend fun setTombstone(
        @Body body: EngineTombstoneReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineTombstoneResp

    @Headers("Content-Type: application/json")
    @POST("api/v1/library/upgrade")
    suspend fun upgradeLibrary(
        @Body body: EngineUpgradeReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineUpgradeResp

    @GET("api/v1/channels")
    suspend fun listChannels(
        @Header("Authorization") authorization: String? = null,
    ): List<PreferenceChannel>

    @Headers("Content-Type: application/json")
    @POST("api/v1/channels")
    suspend fun upsertChannel(
        @Body body: PreferenceChannel,
        @Header("Authorization") authorization: String? = null,
    ): PreferenceChannel

    @Headers("Content-Type: application/json")
    @POST("api/v1/feedback")
    suspend fun submitFeedbackBatch(
        @Body body: EngineFeedbackBatchReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineFeedbackBatchResp

    @GET("api/v1/feed")
    suspend fun getCuratedFeed(
        @QueryMap query: Map<String, String> = emptyMap(),
        @Header("Authorization") authorization: String? = null,
    ): EngineFeedResp

    @GET("api/v1/preference")
    suspend fun getPreferenceStatus(
        @Header("Authorization") authorization: String? = null,
    ): EnginePreferenceStatusResp

    @Headers("Content-Type: application/json")
    @POST("api/v1/preference/train")
    suspend fun trainPreference(
        @Body body: EngineTrainReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineTrainResp

    @GET("api/v1/vision/status")
    suspend fun getVisionStatus(
        @Header("Authorization") authorization: String? = null,
    ): EngineVisionStatusResp

    @Headers("Content-Type: application/json")
    @POST("api/v1/rules/evaluate")
    suspend fun evaluateRules(
        @Body body: EngineRuleEvalReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineRuleEvalResp

    @GET("api/v1/exposure/policy")
    suspend fun getExposurePolicy(
        @Header("Authorization") authorization: String? = null,
    ): ExposurePolicyConfig

    @Headers("Content-Type: application/json")
    @PUT("api/v1/exposure/policy")
    suspend fun putExposurePolicy(
        @Body body: ExposurePolicyConfig,
        @Header("Authorization") authorization: String? = null,
    ): ExposurePolicyConfig

    @Headers("Content-Type: application/json")
    @POST("api/v1/exposure/record")
    suspend fun recordExposure(
        @Body body: EngineExposureRecordReq,
        @Header("Authorization") authorization: String? = null,
    ): EngineExposureRecordResp

    @GET("api/v1/search/popularity-policy")
    suspend fun getPopularityPolicy(
        @Header("Authorization") authorization: String? = null,
    ): PopularSearchPolicyConfig

    @Headers("Content-Type: application/json")
    @PUT("api/v1/search/popularity-policy")
    suspend fun putPopularityPolicy(
        @Body body: PopularSearchPolicyConfig,
        @Header("Authorization") authorization: String? = null,
    ): PopularSearchPolicyConfig

    @Headers("Content-Type: application/json")
    @POST("api/v1/search/popularity-plan")
    suspend fun planPopularitySearch(
        @Body body: EnginePopularityPlanReq,
        @Header("Authorization") authorization: String? = null,
    ): PopularSearchPlan

    @GET("api/v1/ledger")
    suspend fun listLedger(
        @QueryMap query: Map<String, String> = emptyMap(),
        @Header("Authorization") authorization: String? = null,
    ): List<DownloadLedgerEntry>

    @Headers("Content-Type: application/json")
    @POST("api/v1/ledger/{illustId}/{pageIndex}/handoff")
    suspend fun handoffLedger(
        @Path("illustId") illustId: Long,
        @Path("pageIndex") pageIndex: Int,
        @Body body: EngineLedgerHandoffReq,
        @Header("Authorization") authorization: String? = null,
    ): DownloadLedgerEntry

    @GET("api/v1/consoles")
    suspend fun listConsoles(
        @Header("Authorization") authorization: String? = null,
    ): List<ConsoleDriverEntry>

    @Headers("Content-Type: application/json")
    @PUT("api/v1/consoles")
    suspend fun saveConsoles(
        @Body body: List<ConsoleDriverEntry>,
        @Header("Authorization") authorization: String? = null,
    ): List<ConsoleDriverEntry>
}
