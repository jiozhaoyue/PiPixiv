package com.mrl.pixiv.common.datasource.remote

import com.mrl.pixiv.common.data.engine.EngineAccountOut
import com.mrl.pixiv.common.data.engine.EngineDeleteResp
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
import de.jensklingenberg.ktorfit.http.Body
import de.jensklingenberg.ktorfit.http.DELETE
import de.jensklingenberg.ktorfit.http.GET
import de.jensklingenberg.ktorfit.http.Header
import de.jensklingenberg.ktorfit.http.Headers
import de.jensklingenberg.ktorfit.http.POST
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

    @GET("api/v1/library")
    suspend fun listLibrary(
        @QueryMap query: Map<String, String> = emptyMap(),
        @Header("Authorization") authorization: String? = null,
    ): EngineLibraryListResp
}
