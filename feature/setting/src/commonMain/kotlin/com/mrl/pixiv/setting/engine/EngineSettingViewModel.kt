package com.mrl.pixiv.setting.engine

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mrl.pixiv.common.data.engine.EngineAccountOut
import com.mrl.pixiv.common.data.engine.EngineJobOut
import com.mrl.pixiv.common.data.engine.EngineRuleOut
import com.mrl.pixiv.common.data.engine.EngineStatusResp
import com.mrl.pixiv.common.data.setting.EngineSettings
import com.mrl.pixiv.common.repository.EngineApiException
import com.mrl.pixiv.common.repository.EngineRepository
import com.mrl.pixiv.common.repository.SettingRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.koin.android.annotation.KoinViewModel

/** 引擎抓取来源选项，键名与 `engine/src/pixall/adapters/pixiv/sources.py` 严格一致。 */
internal enum class EngineJobSourceType(
    val wireValue: String,
    val requiresParam: Boolean,
) {
    SPECIFIC_ARTIST("specific_artist", true),
    TAG_SEARCH("tag_search", true),
    TAG_TIME_SLICE("tag_time_slice", true),
    RANKING("ranking", true),
    ACCOUNT_FOLLOWS("account_follows", false),
    ACCOUNT_BOOKMARKS("account_bookmarks", false),
    RELATED("related", true),
    RELATED_BFS("related_bfs", true),
    RELATED_DFS("related_dfs", true),
    MANUAL_IDS("manual_ids", true),
}

/** 引擎设置页一次性提示事件（经无重放事件流消费）。 */
internal sealed interface EngineCockpitEvent {
    data class Connected(val version: String) : EngineCockpitEvent
    data class JobCreated(val jobId: String, val status: String) : EngineCockpitEvent
    data class JobUpdated(val jobId: String) : EngineCockpitEvent
    data class JobRetried(val resetCount: Int) : EngineCockpitEvent
    data class JobPardoned(val pardonedCount: Int) : EngineCockpitEvent
    data class RuleCreated(val ruleValue: String) : EngineCockpitEvent
    data class RuleDeleted(val ruleId: String) : EngineCockpitEvent
    data class RulesReevaluated(val vetoedCount: Int) : EngineCockpitEvent
    data class AccountDeleted(val accountId: String) : EngineCockpitEvent
    data object InvalidJobParam : EngineCockpitEvent
    data object InvalidRuleValue : EngineCockpitEvent
    data class ErrorMessage(val message: String) : EngineCockpitEvent
}

/** 引擎驾驶舱界面状态。 */
internal data class EngineCockpitUiState(
    val enabled: Boolean = false,
    val baseUrl: String = EngineSettings.DEFAULT_BASE_URL,
    val bearerToken: String = "",
    val delegateDownloads: Boolean = false,
    val syncMuteRules: Boolean = false,
    val loading: Boolean = false,
    val busy: Boolean = false,
    val status: EngineStatusResp? = null,
    val statusError: String? = null,
    val accounts: List<EngineAccountOut> = emptyList(),
    val jobs: List<EngineJobOut> = emptyList(),
    val rules: List<EngineRuleOut> = emptyList(),
    val swaggerDocsUrl: String = "${EngineSettings.DEFAULT_BASE_URL}/docs",
    val lastLiveEvent: String? = null,
)

/**
 * PixAll 引擎设置与驾驶舱 ViewModel。
 * 一次性提示通过 `replay = 0` 的 `SharedFlow` 发送，避免重建或切页时重放。
 */
@KoinViewModel
class EngineSettingViewModel(
    private val engineRepository: EngineRepository,
) : ViewModel() {
    private val initial = SettingRepository.userPreferenceFlow.value.engineSettings
    private val mutableState = MutableStateFlow(
        EngineCockpitUiState(
            enabled = initial.enabled,
            baseUrl = initial.baseUrl,
            bearerToken = initial.bearerToken,
            delegateDownloads = initial.delegateDownloads,
            syncMuteRules = initial.syncMuteRules,
        ),
    )
    internal val state = mutableState.asStateFlow()

    private val mutableEvents = MutableSharedFlow<EngineCockpitEvent>(
        replay = 0,
        extraBufferCapacity = 8,
    )
    internal val events = mutableEvents.asSharedFlow()

    /** 更新开关配置并立即持久化。 */
    fun setEnabled(enabled: Boolean) {
        mutableState.update { it.copy(enabled = enabled) }
        persistSettings()
    }

    /** 更新委托下载开关并立即持久化。 */
    fun setDelegateDownloads(delegate: Boolean) {
        mutableState.update { it.copy(delegateDownloads = delegate) }
        persistSettings()
    }

    /** 更新规则同步开关并立即持久化。 */
    fun setSyncMuteRules(sync: Boolean) {
        mutableState.update { it.copy(syncMuteRules = sync) }
        persistSettings()
    }

    /** 更新地址输入；地址变化后清理已失效的历史状态与错误。 */
    fun updateBaseUrl(baseUrl: String) {
        val docsUrl = "${baseUrl.trim().trimEnd('/')}/docs"
        mutableState.update {
            if (it.baseUrl == baseUrl) it
            else it.copy(baseUrl = baseUrl, swaggerDocsUrl = docsUrl, status = null, statusError = null)
        }
    }

    /** 更新令牌输入；令牌变化后清理已失效的历史错误。 */
    fun updateBearerToken(token: String) {
        mutableState.update {
            if (it.bearerToken == token) it else it.copy(bearerToken = token, statusError = null)
        }
    }

    /** 恢复默认本地引擎地址（`http://127.0.0.1:4001`）。 */
    fun resetDefaultBaseUrl() {
        mutableState.update {
            it.copy(
                baseUrl = EngineSettings.DEFAULT_BASE_URL,
                swaggerDocsUrl = "${EngineSettings.DEFAULT_BASE_URL}/docs",
                status = null,
                statusError = null,
            )
        }
        persistSettings()
    }

    /** 持久化当前地址与令牌并主动探测引擎联通性及加载列表数据。 */
    fun saveAndTestConnection() {
        persistSettings()
        refreshAll(emitConnectedToast = true)
    }

    /** 刷新引擎状态、账号池、任务队列与规则列表。 */
    fun refreshAll(emitConnectedToast: Boolean = false) {
        persistSettings()
        viewModelScope.launch {
            mutableState.update { it.copy(loading = true, statusError = null) }
            try {
                val status = engineRepository.getStatus()
                val accounts = engineRepository.listAccounts()
                val jobs = engineRepository.listJobs()
                val rules = engineRepository.listRules()
                mutableState.update {
                    it.copy(
                        loading = false,
                        status = status,
                        statusError = null,
                        accounts = accounts,
                        jobs = jobs,
                        rules = rules,
                    )
                }
                if (emitConnectedToast) {
                    mutableEvents.tryEmit(EngineCockpitEvent.Connected(status.version))
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                val message = formatError(e)
                mutableState.update {
                    it.copy(loading = false, status = null, statusError = message)
                }
                mutableEvents.tryEmit(EngineCockpitEvent.ErrorMessage(message))
            }
        }
    }

    /** 删除引擎账号池中的指定账号。 */
    fun deleteAccount(accountId: String) {
        runAction {
            engineRepository.deleteAccount(accountId)
            val accounts = engineRepository.listAccounts()
            val status = engineRepository.getStatus()
            mutableState.update { it.copy(accounts = accounts, status = status) }
            mutableEvents.tryEmit(EngineCockpitEvent.AccountDeleted(accountId))
        }
    }

    /** 订阅引擎 `/api/v1/ws/events` 实时事件流（页面可见时调用，异常静默记录）。 */
    fun subscribeLiveEvents() {
        if (!mutableState.value.enabled) return
        viewModelScope.launch {
            try {
                engineRepository.observeEvents().collect { ev ->
                    mutableState.update { it.copy(lastLiveEvent = ev.kind) }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(lastLiveEvent = null) }
            }
        }
    }

    /** 按引擎 `sources.py` 契约创建抓取任务（支持 `fetch_thumbs` 候选蓄水池模式）。 */
    internal fun createJob(
        sourceType: EngineJobSourceType,
        rawParam: String,
        reservoirOnly: Boolean = false,
    ) {
        val params = buildJobParams(sourceType, rawParam)
        if (params == null) {
            mutableEvents.tryEmit(EngineCockpitEvent.InvalidJobParam)
            return
        }
        persistSettings()
        runAction {
            val created = engineRepository.createDownloadJob(
                sourceType = sourceType.wireValue,
                sourceParams = params,
                jobType = if (reservoirOnly) "fetch_thumbs" else "discover",
            )
            val jobs = engineRepository.listJobs()
            val status = engineRepository.getStatus()
            mutableState.update { it.copy(jobs = jobs, status = status) }
            mutableEvents.tryEmit(EngineCockpitEvent.JobCreated(created.id, created.status))
        }
    }

    /** 暂停指定任务。 */
    fun pauseJob(jobId: String) = mutateJob(jobId) {
        engineRepository.pauseJob(jobId)
        mutableEvents.tryEmit(EngineCockpitEvent.JobUpdated(jobId))
    }

    /** 恢复指定任务。 */
    fun resumeJob(jobId: String) = mutateJob(jobId) {
        engineRepository.resumeJob(jobId)
        mutableEvents.tryEmit(EngineCockpitEvent.JobUpdated(jobId))
    }

    /** 取消指定任务。 */
    fun cancelJob(jobId: String) = mutateJob(jobId) {
        engineRepository.cancelJob(jobId)
        mutableEvents.tryEmit(EngineCockpitEvent.JobUpdated(jobId))
    }

    /** 重试指定任务中的失败文件。 */
    fun retryJob(jobId: String) = mutateJob(jobId) {
        val resp = engineRepository.retryJob(jobId)
        mutableEvents.tryEmit(EngineCockpitEvent.JobRetried(resp.reset))
    }

    /** 特赦指定任务中的 `dead` 文件以便重新排队。 */
    fun pardonJob(jobId: String) = mutateJob(jobId) {
        val resp = engineRepository.pardonJob(jobId)
        mutableEvents.tryEmit(EngineCockpitEvent.JobPardoned(resp.pardoned))
    }

    /** 新增机械过滤规则。 */
    fun createRule(
        mode: String,
        ruleType: String,
        rawValue: String,
        scope: String,
        rawScopeRef: String,
    ) {
        val ruleValue = rawValue.trim()
        if (ruleValue.isEmpty()) {
            mutableEvents.tryEmit(EngineCockpitEvent.InvalidRuleValue)
            return
        }
        val scopeRef = rawScopeRef.trim().takeIf { it.isNotEmpty() && scope != "global" }
        persistSettings()
        runAction {
            val created = engineRepository.createMuteRule(
                ruleType = ruleType,
                ruleValue = ruleValue,
                mode = mode,
                scope = scope,
                scopeRef = scopeRef,
            )
            val rules = engineRepository.listRules()
            mutableState.update { it.copy(rules = rules) }
            mutableEvents.tryEmit(EngineCockpitEvent.RuleCreated(created.ruleValue))
        }
    }

    /** 删除指定规则。 */
    fun deleteRule(ruleId: String) {
        runAction {
            engineRepository.deleteRule(ruleId)
            val rules = engineRepository.listRules()
            mutableState.update { it.copy(rules = rules) }
            mutableEvents.tryEmit(EngineCockpitEvent.RuleDeleted(ruleId))
        }
    }

    /** 对所有 `pending` 队列执行规则回溯重评。 */
    fun reevaluateRules() {
        runAction {
            val resp = engineRepository.reevaluateRules()
            val status = engineRepository.getStatus()
            mutableState.update { it.copy(status = status) }
            mutableEvents.tryEmit(EngineCockpitEvent.RulesReevaluated(resp.count))
        }
    }

    private fun mutateJob(jobId: String, action: suspend () -> Unit) {
        runAction {
            action()
            val jobs = engineRepository.listJobs()
            val status = engineRepository.getStatus()
            mutableState.update { it.copy(jobs = jobs, status = status) }
        }
    }

    private fun runAction(block: suspend () -> Unit) {
        if (mutableState.value.busy) return
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableEvents.tryEmit(EngineCockpitEvent.ErrorMessage(formatError(e)))
            } finally {
                mutableState.update { it.copy(busy = false) }
            }
        }
    }

    private fun persistSettings() {
        val current = mutableState.value
        SettingRepository.setEngineSettings(
            EngineSettings(
                enabled = current.enabled,
                baseUrl = current.baseUrl.trim(),
                bearerToken = current.bearerToken.trim(),
                delegateDownloads = current.delegateDownloads,
                syncMuteRules = current.syncMuteRules,
            ),
        )
    }

    private fun buildJobParams(sourceType: EngineJobSourceType, rawParam: String): JsonObject? {
        val trimmed = rawParam.trim()
        return when (sourceType) {
            EngineJobSourceType.SPECIFIC_ARTIST -> {
                if (trimmed.isEmpty()) null else buildJsonObject { put("user_id", trimmed) }
            }
            EngineJobSourceType.TAG_SEARCH,
            EngineJobSourceType.TAG_TIME_SLICE -> {
                if (trimmed.isEmpty()) null else buildJsonObject { put("word", trimmed) }
            }
            EngineJobSourceType.RANKING -> {
                buildJsonObject { put("mode", trimmed.ifEmpty { "day" }) }
            }
            EngineJobSourceType.ACCOUNT_FOLLOWS -> JsonObject(emptyMap())
            EngineJobSourceType.ACCOUNT_BOOKMARKS -> buildJsonObject {
                put("user_id", "me")
                put("restrict", "public")
            }
            EngineJobSourceType.RELATED,
            EngineJobSourceType.RELATED_BFS,
            EngineJobSourceType.RELATED_DFS -> {
                if (trimmed.isEmpty()) null else buildJsonObject { put("illust_id", trimmed) }
            }
            EngineJobSourceType.MANUAL_IDS -> {
                val ids = trimmed.split(',', ' ', '\n', '\t')
                    .map { it.trim() }
                    .filter { it.isNotEmpty() }
                if (ids.isEmpty()) {
                    null
                } else {
                    buildJsonObject {
                        put("post_ids", JsonArray(ids.map(::JsonPrimitive)))
                    }
                }
            }
        }
    }

    private fun formatError(error: Exception): String = when (error) {
        is EngineApiException -> "HTTP ${error.httpStatus}: ${error.message}"
        else -> error.message?.takeIf { it.isNotBlank() } ?: error::class.simpleName.orEmpty()
    }
}
