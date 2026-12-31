package com.mrl.pixiv.setting.curated

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mrl.pixiv.common.data.AiType
import com.mrl.pixiv.common.data.Filter
import com.mrl.pixiv.common.data.preference.CalibrationPair
import com.mrl.pixiv.common.data.preference.FeedbackEvent
import com.mrl.pixiv.common.data.preference.PreferenceChannel
import com.mrl.pixiv.common.data.preference.ReasonChip
import com.mrl.pixiv.common.data.preference.ReservoirItem
import com.mrl.pixiv.common.data.preference.ScoredFeedItem
import com.mrl.pixiv.common.data.preference.SessionExploreMode
import com.mrl.pixiv.common.repository.EngineRepository
import com.mrl.pixiv.common.repository.PixivRepository
import com.mrl.pixiv.common.repository.SettingRepository
import com.mrl.pixiv.common.repository.crawler.LocalCrawlerRepository
import com.mrl.pixiv.common.repository.preference.LocalPreferenceEngine
import com.mrl.pixiv.common.repository.preference.TastePackCodec
import io.github.vinceglb.filekit.PlatformFile
import io.github.vinceglb.filekit.readBytes
import io.github.vinceglb.filekit.write
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.IO
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.koin.android.annotation.KoinViewModel

internal sealed interface CuratedFeedEvent {
    data class Trained(val samples: Int, val backend: String) : CuratedFeedEvent
    data class OutboxSynced(val accepted: Int, val duplicates: Int) : CuratedFeedEvent
    data class Crawled(val count: Int) : CuratedFeedEvent
    data class PushedToEngine(val postId: String) : CuratedFeedEvent
    data object Undone : CuratedFeedEvent
    data object Exported : CuratedFeedEvent
    data class Imported(val channels: Int, val events: Int) : CuratedFeedEvent
    data class ErrorMessage(val message: String) : CuratedFeedEvent
}

internal data class CuratedFeedUiState(
    val channels: List<PreferenceChannel> = listOf(PreferenceChannel.defaultPreset()),
    val selectedChannelId: String = "default",
    val exploreMode: SessionExploreMode = SessionExploreMode.BALANCED,
    val focusSwipeMode: Boolean = false,
    val showFeedbackControls: Boolean = true,
    val collectImplicitSignals: Boolean = true,
    val useRemoteEngine: Boolean = false,
    val items: List<ScoredFeedItem> = emptyList(),
    val calibrationPairs: List<CalibrationPair> = emptyList(),
    val activeIndex: Int = 0,
    val outboxCount: Int = 0,
    val reservoirCount: Int = 0,
    val trainedSamples: Int = 0,
    val lastUndoEventId: String? = null,
    val busy: Boolean = false,
)

/**
 * AI 精选流与专注滑卡 ViewModel：
 * - 手机与电脑均可在本地直接运行 L1 训练、评分、`related_bfs` / 时间窗爬虫与 20 对冷启动校准；
 * - 启用引擎后自动切换拉取 `pixall-engine` 精选流并支持幂等补推离线 `sync_outbox`。
 */
@KoinViewModel
class AiCuratedFeedViewModel(
    private val localPreference: LocalPreferenceEngine,
    private val localCrawler: LocalCrawlerRepository,
    private val engineRepository: EngineRepository,
) : ViewModel() {
    private val mutableState = MutableStateFlow(
        CuratedFeedUiState(
            useRemoteEngine = SettingRepository.userPreferenceFlow.value.engineSettings.enabled,
        ),
    )
    internal val state = mutableState.asStateFlow()

    private val mutableEvents = MutableSharedFlow<CuratedFeedEvent>(replay = 0, extraBufferCapacity = 8)
    internal val events = mutableEvents.asSharedFlow()

    init {
        refreshFeed()
    }

    fun selectChannel(channelId: String) {
        mutableState.update { it.copy(selectedChannelId = channelId, activeIndex = 0) }
        refreshFeed()
    }

    fun selectExploreMode(mode: SessionExploreMode) {
        mutableState.update { it.copy(exploreMode = mode, activeIndex = 0) }
        refreshFeed()
    }

    fun setFocusSwipeMode(enabled: Boolean) {
        mutableState.update { it.copy(focusSwipeMode = enabled, activeIndex = 0) }
    }

    fun setShowFeedbackControls(show: Boolean) {
        mutableState.update { it.copy(showFeedbackControls = show) }
    }

    fun setCollectImplicitSignals(collect: Boolean) {
        mutableState.update { it.copy(collectImplicitSignals = collect) }
    }

    fun setUseRemoteEngine(useRemote: Boolean) {
        mutableState.update { it.copy(useRemoteEngine = useRemote, activeIndex = 0) }
        refreshFeed()
    }

    fun refreshFeed() {
        val current = mutableState.value
        val channels = localPreference.listChannels()
        if (current.useRemoteEngine) {
            viewModelScope.launch {
                mutableState.update { it.copy(busy = true) }
                try {
                    val resp = engineRepository.getCuratedFeed(
                        channelId = current.selectedChannelId,
                        mode = current.exploreMode.wireValue,
                        limit = 40,
                    )
                    val mapped = resp.items.map { dto ->
                        ScoredFeedItem(
                            postId = dto.postId,
                            creatorId = dto.creatorId,
                            creatorName = dto.creatorName,
                            title = dto.title,
                            thumbUrl = dto.thumbUrl,
                            tags = dto.tags,
                            bookmarkCount = dto.bookmarkCount,
                            isR18 = dto.isR18,
                            isAi = dto.isAi,
                            score = dto.score,
                            bucket = dto.bucket,
                            reasons = dto.reasons.map { ReasonChip(it.kind, it.key, it.delta) },
                            fromRemote = true,
                        )
                    }
                    mutableState.update {
                        it.copy(
                            busy = false,
                            channels = channels,
                            items = mapped,
                            outboxCount = localPreference.pendingOutboxEvents().size,
                            reservoirCount = localPreference.listReservoir().size,
                            trainedSamples = localPreference.getModel(it.selectedChannelId)?.trainedSamples ?: 0,
                        )
                    }
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    currentCoroutineContext().ensureActive()
                    emitLocalFeed(channels, current.selectedChannelId, current.exploreMode)
                    mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Remote feed unavailable"))
                }
            }
        } else {
            emitLocalFeed(channels, current.selectedChannelId, current.exploreMode)
        }
    }

    private fun emitLocalFeed(
        channels: List<PreferenceChannel>,
        channelId: String,
        mode: SessionExploreMode,
    ) {
        val items = localPreference.buildCuratedFeed(channelId = channelId, mode = mode, limit = 40)
        mutableState.update {
            it.copy(
                busy = false,
                channels = channels,
                items = items,
                outboxCount = localPreference.pendingOutboxEvents().size,
                reservoirCount = localPreference.listReservoir().size,
                trainedSamples = localPreference.getModel(channelId)?.trainedSamples ?: 0,
                calibrationPairs = localPreference.selectCalibrationPairs(channelId, pairCount = 20),
            )
        }
    }

    fun recordAction(item: ScoredFeedItem, action: String) {
        val current = mutableState.value
        if (!current.collectImplicitSignals && action in setOf("dwell", "zoom", "page_flip", "skip")) {
            advanceCard()
            return
        }
        val ev = localPreference.recordFeedback(
            postId = item.postId,
            action = action,
            channelId = current.selectedChannelId,
            tags = item.tags,
            creatorId = item.creatorId,
        )
        mutableState.update { it.copy(lastUndoEventId = ev.eventId) }
        refreshFeed()
        if (current.focusSwipeMode) advanceCard()
    }

    fun recordPairChoice(winner: ReservoirItem, loser: ReservoirItem) {
        val ev = localPreference.recordFeedback(
            postId = winner.postId,
            action = "pair_prefer",
            channelId = mutableState.value.selectedChannelId,
            tags = winner.tags,
            creatorId = winner.creatorId,
            loserPostId = loser.postId,
            loserTags = loser.tags,
        )
        mutableState.update { it.copy(lastUndoEventId = ev.eventId) }
        trainNow()
    }

    fun correctTag(tag: String, positive: Boolean) {
        localPreference.correctTagWeight(tag, positive, mutableState.value.selectedChannelId)
        refreshFeed()
    }

    fun undoLast() {
        val target = mutableState.value.lastUndoEventId ?: return
        if (localPreference.undoEvent(target) != null) {
            mutableState.update { it.copy(lastUndoEventId = null) }
            mutableEvents.tryEmit(CuratedFeedEvent.Undone)
            refreshFeed()
        }
    }

    fun advanceCard() {
        mutableState.update {
            if (it.items.isEmpty()) it else it.copy(activeIndex = (it.activeIndex + 1) % it.items.size)
        }
    }

    /** 在手机或桌面本地即时训练 L1 模型；连接远端时同时触发远端训练。 */
    fun trainNow() {
        val current = mutableState.value
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                val localModel = localPreference.trainChannel(
                    channelId = current.selectedChannelId,
                    includeImplicit = current.collectImplicitSignals,
                )
                if (current.useRemoteEngine) {
                    val remote = engineRepository.trainPreference(channelId = current.selectedChannelId)
                    mutableEvents.tryEmit(CuratedFeedEvent.Trained(remote.trainedSamples, remote.backendUsed))
                } else {
                    mutableEvents.tryEmit(CuratedFeedEvent.Trained(localModel.trainedSamples, "local_kotlin_l1"))
                }
                refreshFeed()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Train failed"))
            }
        }
    }

    /** 幂等同步离线 `sync_outbox` 至局域网 `pixall-engine`。 */
    fun syncOutboxToEngine() {
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                val resp = engineRepository.flushOutbox(localPreference)
                mutableEvents.tryEmit(CuratedFeedEvent.OutboxSynced(resp.accepted, resp.duplicates))
                refreshFeed()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Sync failed"))
            }
        }
    }

    /** 使用 App 内置 Pixiv API 在本机直接抓公开榜单或收藏种子填充候选蓄水池。 */
    fun fetchLocalRankingSeed() {
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                val resp = PixivRepository.getIllustRanking("day")
                val items = resp.illusts.map { illust ->
                    ReservoirItem(
                        platform = "pixiv",
                        postId = illust.id.toString(),
                        creatorId = illust.user.id.toString(),
                        creatorName = illust.user.name,
                        title = illust.title,
                        postType = illust.type.name.lowercase(),
                        thumbUrl = illust.imageUrls.medium,
                        tags = illust.tags?.map { it.name }.orEmpty(),
                        bookmarkCount = illust.totalBookmarks.toInt(),
                        isR18 = illust.xRestrict.value >= 1,
                        isAi = illust.illustAIType == AiType.AiGeneratedWorks,
                    )
                }
                val added = localPreference.upsertReservoir(items)
                mutableEvents.tryEmit(CuratedFeedEvent.Crawled(added))
                refreshFeed()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Ranking crawl failed"))
            }
        }
    }

    /** 基于当前首个候选在手机或桌面本地运行 `related_bfs` 扩散抓取。 */
    fun crawlRelatedLocally(seedId: String) {
        val clean = seedId.trim().toLongOrNull() ?: return
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                val found = localCrawler.crawlRelatedGraph(
                    seedIllustId = clean.toString(),
                    strategy = "bfs",
                    maxDepth = 1,
                    maxNodes = 40,
                    fetchRelated = { id ->
                        val rel = PixivRepository.getIllustRelated(id.toLong(), Filter.ANDROID.value)
                        rel.illusts.map { illust ->
                            ReservoirItem(
                                platform = "pixiv",
                                postId = illust.id.toString(),
                                creatorId = illust.user.id.toString(),
                                creatorName = illust.user.name,
                                title = illust.title,
                                postType = illust.type.name.lowercase(),
                                thumbUrl = illust.imageUrls.medium,
                                tags = illust.tags?.map { it.name }.orEmpty(),
                                bookmarkCount = illust.totalBookmarks.toInt(),
                                isR18 = illust.xRestrict.value >= 1,
                                isAi = illust.illustAIType == AiType.AiGeneratedWorks,
                            )
                        }
                    },
                )
                mutableEvents.tryEmit(CuratedFeedEvent.Crawled(found.size))
                refreshFeed()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Related crawl failed"))
            }
        }
    }

    fun pushToEngineDownload(postId: String) {
        viewModelScope.launch {
            try {
                engineRepository.createDownloadJob(
                    sourceType = "manual_ids",
                    sourceParams = buildJsonObject {
                        put("post_ids", JsonArray(listOf(JsonPrimitive(postId))))
                    },
                )
                mutableEvents.tryEmit(CuratedFeedEvent.PushedToEngine(postId))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Push failed"))
            }
        }
    }

    /** 导出便携口味包 `.zip` 至用户所选文件（兼容 Android 16+ SAF 与桌面对话框）。 */
    fun exportTastePack(file: PlatformFile) {
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                val bytes = withContext(Dispatchers.IO) {
                    TastePackCodec.encodeZipBytes(localPreference.exportTastePack())
                }
                withContext(Dispatchers.IO) {
                    file.write(bytes)
                }
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.Exported)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Export failed"))
            }
        }
    }

    /** 从便携口味包 `.zip` 导入频道、模型权重、反馈事件与墓碑规则。 */
    fun importTastePack(file: PlatformFile) {
        viewModelScope.launch {
            mutableState.update { it.copy(busy = true) }
            try {
                val pack = withContext(Dispatchers.IO) {
                    TastePackCodec.decodeZipBytes(file.readBytes())
                }
                val importedEvents = localPreference.importTastePack(pack)
                mutableEvents.tryEmit(CuratedFeedEvent.Imported(pack.channels.size, importedEvents))
                refreshFeed()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                mutableState.update { it.copy(busy = false) }
                mutableEvents.tryEmit(CuratedFeedEvent.ErrorMessage(e.message ?: "Import failed"))
            }
        }
    }

    internal fun reservoirMap(): Map<String, ReservoirItem> =
        localPreference.listReservoir(includeTombstoned = true).associateBy { it.postId }

    @Suppress("unused")
    private fun eventIdsOf(events: List<FeedbackEvent>): List<String> = events.map { it.eventId }
}
