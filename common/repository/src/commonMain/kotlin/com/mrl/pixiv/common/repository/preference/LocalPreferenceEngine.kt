package com.mrl.pixiv.common.repository.preference

import com.mrl.pixiv.common.data.preference.CalibrationPair
import com.mrl.pixiv.common.data.preference.ConsoleDriverEntry
import com.mrl.pixiv.common.data.preference.ExposurePolicyConfig
import com.mrl.pixiv.common.data.preference.FeedbackEvent
import com.mrl.pixiv.common.data.preference.LearnedPreferenceModel
import com.mrl.pixiv.common.data.preference.PopularSearchPolicyConfig
import com.mrl.pixiv.common.data.preference.PreferenceChannel
import com.mrl.pixiv.common.data.preference.ReasonChip
import com.mrl.pixiv.common.data.preference.ReservoirItem
import com.mrl.pixiv.common.data.preference.RuleDomain
import com.mrl.pixiv.common.data.preference.ScoredFeedItem
import com.mrl.pixiv.common.data.preference.SessionExploreMode
import com.mrl.pixiv.common.data.preference.Sm2CardState
import com.mrl.pixiv.common.data.preference.TastePackData
import com.mrl.pixiv.common.data.preference.TombstoneEntry
import kotlinx.atomicfu.locks.SynchronizedObject
import kotlinx.atomicfu.locks.synchronized
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.json.Json
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.random.Random
import kotlin.time.Clock
import kotlin.time.ExperimentalTime

/**
 * 纯 Kotlin KMP 端侧 L0/L1 偏好学习与离线 `sync_outbox` 引擎。
 * 手机（Android）与桌面（Linux/Windows）均可在零外部服务器、零权重条件下本地毫秒级训练与评分。
 */
@OptIn(ExperimentalTime::class)
class LocalPreferenceEngine(
    private val loadPersistedJson: () -> String? = { null },
    private val savePersistedJson: (String) -> Unit = {},
) {
    private val lock = SynchronizedObject()
    private val json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    private val channelsMap = linkedMapOf<String, PreferenceChannel>()
    private val eventsMap = linkedMapOf<String, FeedbackEvent>()
    private val modelsMap = linkedMapOf<String, LearnedPreferenceModel>()
    private val tombstonesMap = linkedMapOf<String, TombstoneEntry>()
    private val sm2Map = linkedMapOf<String, Sm2CardState>()
    private val outboxIds = linkedSetOf<String>()
    private val reservoirMap = linkedMapOf<String, ReservoirItem>()
    private var exposurePolicyConfig = ExposurePolicyConfig()
    private var popularityPolicyConfig = PopularSearchPolicyConfig()
    private var consoleDriverEntries = ConsoleDriverEntry.defaultSeeds()

    private val mutableRevision = MutableStateFlow(0L)
    val revision: StateFlow<Long> = mutableRevision.asStateFlow()

    init {
        val restored = loadPersistedJson()?.let { raw ->
            runCatching { json.decodeFromString<TastePackData>(raw) }.getOrNull()
        }
        if (restored != null) {
            applyTastePackLocked(restored, replaceOutbox = false)
        }
        ensureDefaultChannelLocked()
    }

    private fun ensureDefaultChannelLocked() {
        if (!channelsMap.containsKey("default")) {
            channelsMap["default"] = PreferenceChannel.defaultPreset()
        }
    }

    private fun nowIso(): String = Clock.System.now().toString()

    private fun newEventId(): String =
        "ev-${Clock.System.now().toEpochMilliseconds()}-${Random.nextInt(100000, 999999)}"

    private fun persistAndNotifyLocked() {
        val snapshot = buildTastePackLocked()
        try {
            savePersistedJson(json.encodeToString(TastePackData.serializer(), snapshot))
        } catch (_: Exception) {
            // 持久化回调失败时不阻断内存偏好状态更新，避免界面交互中断
        }
        mutableRevision.value += 1L
    }

    fun listChannels(): List<PreferenceChannel> = synchronized(lock) {
        ensureDefaultChannelLocked()
        channelsMap.values.sortedWith(compareByDescending<PreferenceChannel> { it.isDefault }.thenBy { it.id })
    }

    fun upsertChannel(channel: PreferenceChannel) = synchronized(lock) {
        channelsMap[channel.id] = channel
        persistAndNotifyLocked()
    }

    fun listEvents(channelId: String? = null): List<FeedbackEvent> = synchronized(lock) {
        eventsMap.values.filter { channelId == null || it.channelId == channelId }
    }

    fun pendingOutboxEvents(): List<FeedbackEvent> = synchronized(lock) {
        outboxIds.mapNotNull { eventsMap[it] }
    }

    fun markOutboxSynced(eventIds: Collection<String>) = synchronized(lock) {
        outboxIds.removeAll(eventIds.toSet())
        mutableRevision.value += 1L
    }

    fun isTombstoned(postId: String): Boolean = synchronized(lock) {
        tombstonesMap.containsKey(postId)
    }

    fun listTombstones(): List<TombstoneEntry> = synchronized(lock) {
        tombstonesMap.values.toList()
    }

    fun upsertReservoir(items: List<ReservoirItem>): Int = synchronized(lock) {
        var added = 0
        for (item in items) {
            if (tombstonesMap.containsKey(item.postId)) continue
            if (!reservoirMap.containsKey(item.postId)) added++
            reservoirMap[item.postId] = item.copy(
                discoveredAt = item.discoveredAt.ifEmpty { nowIso() },
            )
        }
        mutableRevision.value += 1L
        added
    }

    fun listReservoir(includeTombstoned: Boolean = false): List<ReservoirItem> = synchronized(lock) {
        reservoirMap.values.filter { includeTombstoned || !tombstonesMap.containsKey(it.postId) }
    }

    fun getExposurePolicy(): ExposurePolicyConfig = synchronized(lock) { exposurePolicyConfig }

    fun updateExposurePolicy(config: ExposurePolicyConfig) = synchronized(lock) {
        exposurePolicyConfig = config
        persistAndNotifyLocked()
    }

    fun getPopularityPolicy(): PopularSearchPolicyConfig = synchronized(lock) { popularityPolicyConfig }

    fun updatePopularityPolicy(config: PopularSearchPolicyConfig) = synchronized(lock) {
        popularityPolicyConfig = config
        persistAndNotifyLocked()
    }

    fun getConsoleDrivers(): List<ConsoleDriverEntry> = synchronized(lock) { consoleDriverEntries.toList() }

    fun updateConsoleDrivers(drivers: List<ConsoleDriverEntry>) = synchronized(lock) {
        consoleDriverEntries = drivers.toList()
        persistAndNotifyLocked()
    }

    /** 按可见配置处置未打标曝光条目；默认 `IGNORE_UNRECORDED` 或命中豁免动作时不写账。 */
    fun recordExposureIfEnabled(
        postId: String,
        domain: RuleDomain = RuleDomain.HOME_RECOMMEND,
        completedActions: Collection<String> = emptyList(),
        channelId: String = "default",
        tags: List<String> = emptyList(),
        creatorId: String = "",
    ): FeedbackEvent? {
        val policy = getExposurePolicy()
        val action = policy.resolveUnmarkedAction(domain, completedActions) ?: return null
        return recordFeedback(
            postId = postId,
            action = action,
            channelId = channelId,
            tags = tags,
            creatorId = creatorId,
            note = "unmarked_exposure:${domain.name}",
        )
    }

    /** 记录显式或隐式反馈事件并入离线 `sync_outbox`，返回已生成的幂等 `FeedbackEvent`。 */
    fun recordFeedback(
        postId: String,
        action: String,
        channelId: String = "default",
        tags: List<String> = emptyList(),
        creatorId: String = "",
        weight: Double = 1.0,
        loserPostId: String = "",
        loserTags: List<String> = emptyList(),
        note: String = "",
        eventId: String? = null,
    ): FeedbackEvent = synchronized(lock) {
        ensureDefaultChannelLocked()
        val id = eventId ?: newEventId()
        val existing = eventsMap[id]
        if (existing != null) return existing
        val ev = FeedbackEvent(
            eventId = id,
            channelId = channelId,
            postId = postId,
            action = action,
            weight = weight,
            tags = tags.distinct(),
            creatorId = creatorId,
            loserPostId = loserPostId,
            loserTags = loserTags.distinct(),
            note = note,
            timestamp = nowIso(),
        )
        eventsMap[id] = ev
        outboxIds.add(id)
        if (action == "tombstone") {
            tombstonesMap[postId] = TombstoneEntry(
                postId = postId,
                reason = note.ifEmpty { "soft_delete" },
                createdAt = ev.timestamp,
            )
        }
        val quality = when (action) {
            "save" -> 5
            "like" -> 4
            "dwell", "zoom", "page_flip" -> 3
            "skip" -> 2
            "dislike" -> 1
            "tombstone", "block_creator", "block_tag" -> 0
            else -> null
        }
        if (quality != null) {
            val key = "$channelId::$postId"
            sm2Map[key] = updateSm2State(sm2Map[key], postId, channelId, quality)
        }
        persistAndNotifyLocked()
        ev
    }

    /** 撤销指定事件（支持墓碑锁回滚），并向 `sync_outbox` 追加幂等 `undo` 记录。 */
    fun undoEvent(targetEventId: String): FeedbackEvent? = synchronized(lock) {
        val target = eventsMap[targetEventId] ?: return null
        eventsMap[targetEventId] = target.copy(undone = true)
        if (target.action == "tombstone") {
            tombstonesMap.remove(target.postId)
        }
        val undoId = newEventId()
        val undoEv = FeedbackEvent(
            eventId = undoId,
            channelId = target.channelId,
            postId = target.postId,
            action = "undo",
            targetEventId = targetEventId,
            timestamp = nowIso(),
        )
        eventsMap[undoId] = undoEv
        outboxIds.add(undoId)
        persistAndNotifyLocked()
        undoEv
    }

    /** 一键纠偏单标签权重（立即记录 `tag_add`/`tag_remove` 并重训频道）。 */
    fun correctTagWeight(
        tag: String,
        positive: Boolean,
        channelId: String = "default",
    ): LearnedPreferenceModel {
        recordFeedback(
            postId = "tag-correction:$tag",
            action = if (positive) "tag_add" else "tag_remove",
            channelId = channelId,
            tags = listOf(tag),
            weight = 2.0,
            note = "manual_tag_correction",
        )
        return trainChannel(channelId)
    }

    /** 混合冷启动：导入已有收藏与关注画师作为初始种子事件。 */
    fun seedFromBookmarksAndFollows(
        bookmarks: List<ReservoirItem>,
        followedCreatorIds: List<String>,
        channelId: String = "default",
    ): Int {
        var added = 0
        for (item in bookmarks) {
            val evId = "seed-bm-${item.postId}"
            if (eventsMap[evId] == null) {
                recordFeedback(
                    postId = item.postId,
                    action = "save",
                    channelId = channelId,
                    tags = item.tags,
                    creatorId = item.creatorId,
                    weight = 0.8,
                    note = "cold_start_bookmark",
                    eventId = evId,
                )
                added++
            }
        }
        for (cid in followedCreatorIds.distinct().filter { it.isNotBlank() }) {
            val evId = "seed-follow-$cid"
            if (eventsMap[evId] == null) {
                recordFeedback(
                    postId = "creator:$cid",
                    action = "like",
                    channelId = channelId,
                    creatorId = cid,
                    weight = 0.6,
                    note = "cold_start_follow",
                    eventId = evId,
                )
                added++
            }
        }
        upsertReservoir(bookmarks)
        return added
    }

    /**
     * 在设备端 CPU 毫秒级训练单频道 L1 模型（L2 逻辑回归 + Bradley-Terry 成对排序）。
     */
    fun trainChannel(
        channelId: String = "default",
        l2Reg: Double = 1.0,
        lr: Double = 0.35,
        epochs: Int = 80,
        includeImplicit: Boolean = true,
    ): LearnedPreferenceModel = synchronized(lock) {
        ensureDefaultChannelLocked()
        val undoneIds = buildSet {
            for (ev in eventsMap.values) {
                if (ev.undone) add(ev.eventId)
                if (ev.action == "undo" && ev.targetEventId.isNotEmpty()) add(ev.targetEventId)
            }
        }
        val implicitActions = setOf("dwell", "zoom", "page_flip", "skip")
        val active = eventsMap.values.filter { ev ->
            ev.channelId == channelId &&
                ev.eventId !in undoneIds &&
                ev.action != "undo" &&
                (includeImplicit || ev.action !in implicitActions)
        }

        val pointwise = mutableListOf<PointSample>()
        val pairwise = mutableListOf<PairSample>()
        for (ev in active) {
            val cand = reservoirMap[ev.postId]
            val tags = (ev.tags + (cand?.tags ?: emptyList())).distinct()
            val creator = ev.creatorId.ifEmpty { cand?.creatorId.orEmpty() }
            if (ev.action == "pair_prefer" && ev.loserPostId.isNotEmpty()) {
                val loserCand = reservoirMap[ev.loserPostId]
                val loserTags = (ev.loserTags + (loserCand?.tags ?: emptyList())).distinct()
                val loserCreator = loserCand?.creatorId.orEmpty()
                pairwise.add(PairSample(tags, creator, loserTags, loserCreator, max(0.05, ev.weight)))
                continue
            }
            val spec = ACTION_LABEL_WEIGHT[ev.action] ?: continue
            pointwise.add(PointSample(spec.first, max(0.05, spec.second * ev.weight), tags, creator))
        }

        val sampleCount = pointwise.size + pairwise.size
        if (sampleCount == 0) {
            val emptyModel = LearnedPreferenceModel(
                channelId = channelId,
                modelKind = "hybrid",
                l2Reg = l2Reg,
                trainedSamples = 0,
                updatedAt = nowIso(),
            )
            modelsMap[channelId] = emptyModel
            persistAndNotifyLocked()
            return emptyModel
        }

        val tagW = mutableMapOf<String, Double>()
        val creatorW = mutableMapOf<String, Double>()
        var bias = 0.0
        val decay = max(0.0, 1.0 - lr * (l2Reg / max(1.0, sampleCount.toDouble())))
        val step = lr / max(1.0, sampleCount.toDouble())

        repeat(epochs) {
            for (s in pointwise) {
                var z = bias + (if (s.creator.isNotEmpty()) creatorW[s.creator] ?: 0.0 else 0.0)
                for (t in s.tags) z += tagW[t] ?: 0.0
                val err = (s.label - sigmoid(z)) * s.weight
                bias += step * err
                for (t in s.tags) tagW[t] = (tagW[t] ?: 0.0) * decay + step * err
                if (s.creator.isNotEmpty()) {
                    creatorW[s.creator] = (creatorW[s.creator] ?: 0.0) * decay + step * 1.15 * err
                }
            }
            for (p in pairwise) {
                var zw = bias + (if (p.winCreator.isNotEmpty()) creatorW[p.winCreator] ?: 0.0 else 0.0)
                for (t in p.winTags) zw += tagW[t] ?: 0.0
                var zl = bias + (if (p.loseCreator.isNotEmpty()) creatorW[p.loseCreator] ?: 0.0 else 0.0)
                for (t in p.loseTags) zl += tagW[t] ?: 0.0
                val grad = (1.0 - sigmoid(zw - zl)) * p.weight * step
                for (t in p.winTags) tagW[t] = (tagW[t] ?: 0.0) * decay + grad
                for (t in p.loseTags) tagW[t] = (tagW[t] ?: 0.0) * decay - grad
                if (p.winCreator.isNotEmpty()) {
                    creatorW[p.winCreator] = (creatorW[p.winCreator] ?: 0.0) * decay + grad * 1.1
                }
                if (p.loseCreator.isNotEmpty()) {
                    creatorW[p.loseCreator] = (creatorW[p.loseCreator] ?: 0.0) * decay - grad * 1.1
                }
            }
        }

        val model = LearnedPreferenceModel(
            channelId = channelId,
            modelKind = "hybrid",
            bias = round5(bias),
            tagWeights = tagW.filterValues { abs(it) >= 1e-4 }
                .entries.sortedByDescending { abs(it.value) }
                .associate { it.key to round5(it.value) },
            creatorWeights = creatorW.filterValues { abs(it) >= 1e-4 }
                .entries.sortedByDescending { abs(it.value) }
                .associate { it.key to round5(it.value) },
            l2Reg = l2Reg,
            trainedSamples = sampleCount,
            updatedAt = nowIso(),
        )
        modelsMap[channelId] = model
        persistAndNotifyLocked()
        return model
    }

    fun getModel(channelId: String = "default"): LearnedPreferenceModel? = synchronized(lock) {
        modelsMap[channelId]
    }

    /** 按频道规则与可调 80/15/5 探索配比编排本地 AI 精选流。 */
    fun buildCuratedFeed(
        channelId: String = "default",
        mode: SessionExploreMode = SessionExploreMode.BALANCED,
        limit: Int = 30,
        candidatesOverride: List<ReservoirItem>? = null,
    ): List<ScoredFeedItem> = synchronized(lock) {
        ensureDefaultChannelLocked()
        val channel = channelsMap[channelId] ?: PreferenceChannel.defaultPreset()
        val model = modelsMap[channelId]
        val undoneIds = buildSet {
            for (ev in eventsMap.values) {
                if (ev.undone) add(ev.eventId)
                if (ev.action == "undo" && ev.targetEventId.isNotEmpty()) add(ev.targetEventId)
            }
        }
        val hiddenIds = eventsMap.values
            .filter {
                it.channelId == channelId &&
                    it.action == "permanent_hide" &&
                    it.eventId !in undoneIds &&
                    !it.undone
            }
            .mapTo(mutableSetOf()) { it.postId }
        val pool = (candidatesOverride ?: reservoirMap.values.toList())
            .filterNot { tombstonesMap.containsKey(it.postId) || it.postId in hiddenIds }
            .filter { item ->
                val low = item.tags.map(String::lowercase).toSet()
                val incOk = channel.includeTags.isEmpty() || channel.includeTags.any { it.lowercase() in low }
                val excOk = channel.excludeTags.none { it.lowercase() in low }
                incOk && excOk
            }
        val scored = pool.map { scoreItem(model, it) }

        val (rFit, rAdj, rFresh) = when (mode) {
            SessionExploreMode.PURE -> Triple(1.0, 0.0, 0.0)
            SessionExploreMode.EXPLORE -> Triple(0.45, 0.35, 0.20)
            SessionExploreMode.BALANCED -> {
                val sum = max(
                    1e-6,
                    channel.exploreRatioFit + channel.exploreRatioAdjacent + channel.exploreRatioFresh,
                )
                Triple(
                    channel.exploreRatioFit / sum,
                    channel.exploreRatioAdjacent / sum,
                    channel.exploreRatioFresh / sum,
                )
            }
        }
        val fitPool = scored.filter { it.bucket == "fit" }.sortedByDescending { it.score }
        val adjPool = scored.filter { it.bucket == "adjacent" }
            .sortedWith(compareByDescending<ScoredFeedItem> { it.uncertainty }.thenByDescending { it.score })
        val freshPool = scored.filter { it.bucket == "fresh" }
            .sortedWith(compareByDescending<ScoredFeedItem> { it.bookmarkCount }.thenByDescending { it.score })

        val nFit = (limit * rFit).roundToInt()
        val nAdj = (limit * rAdj).roundToInt()
        val nFresh = if (rFresh > 0.0) max(0, limit - nFit - nAdj) else 0

        val result = mutableListOf<ScoredFeedItem>()
        val used = mutableSetOf<String>()
        listOf(fitPool to nFit, adjPool to nAdj, freshPool to nFresh).forEach { (bucketList, quota) ->
            var left = quota
            for (item in bucketList) {
                if (result.size >= limit || left <= 0) break
                if (used.add(item.postId)) {
                    result.add(item)
                    left--
                }
            }
        }
        if (result.size < limit) {
            for (item in scored.sortedByDescending { it.score }) {
                if (result.size >= limit) break
                if (used.add(item.postId)) result.add(item)
            }
        }
        result
    }

    /** 主动学习：选取最具信息增益的二选一校准对（默认最多 20 对）。 */
    fun selectCalibrationPairs(
        channelId: String = "default",
        pairCount: Int = 20,
    ): List<CalibrationPair> = synchronized(lock) {
        val model = modelsMap[channelId]
        val candidates = reservoirMap.values
            .filterNot { tombstonesMap.containsKey(it.postId) }
            .map { scoreItem(model, it) }
            .sortedWith(compareByDescending<ScoredFeedItem> { it.uncertainty }.thenByDescending { it.bookmarkCount })
        val pairs = mutableListOf<CalibrationPair>()
        val seen = mutableSetOf<Pair<String, String>>()
        for (i in candidates.indices) {
            for (j in i + 1 until candidates.size) {
                if (pairs.size >= pairCount) return pairs
                val a = candidates[i].postId
                val b = candidates[j].postId
                val key = if (a <= b) a to b else b to a
                if (seen.add(key)) pairs.add(CalibrationPair(a, b))
            }
        }
        pairs
    }

    fun exportTastePack(): TastePackData = synchronized(lock) { buildTastePackLocked() }

    fun importTastePack(pack: TastePackData): Int = synchronized(lock) {
        applyTastePackLocked(pack, replaceOutbox = false)
        persistAndNotifyLocked()
        pack.events.size
    }

    private fun buildTastePackLocked(): TastePackData = TastePackData(
        schemaVersion = 1,
        exportedAt = nowIso(),
        sourceApp = "pipixiv-pixall",
        channels = channelsMap.values.toList(),
        models = modelsMap.toMap(),
        events = eventsMap.values.toList(),
        rules = emptyList(),
        tombstones = tombstonesMap.values.toList(),
        sm2States = sm2Map.values.toList(),
        exposurePolicy = exposurePolicyConfig,
        searchPopularityPolicy = popularityPolicyConfig,
        consoleDrivers = consoleDriverEntries.toList(),
    )

    private fun applyTastePackLocked(pack: TastePackData, replaceOutbox: Boolean) {
        pack.channels.forEach { channelsMap[it.id] = it }
        pack.models.forEach { (k, v) -> modelsMap[k] = v }
        pack.events.forEach { ev ->
            if (!eventsMap.containsKey(ev.eventId)) eventsMap[ev.eventId] = ev
        }
        pack.tombstones.forEach { tombstonesMap[it.postId] = it }
        pack.sm2States.forEach { sm2Map["${it.channelId}::${it.postId}"] = it }
        pack.exposurePolicy?.let { exposurePolicyConfig = it }
        pack.searchPopularityPolicy?.let { popularityPolicyConfig = it }
        if (pack.consoleDrivers.isNotEmpty()) consoleDriverEntries = pack.consoleDrivers.toList()
        if (replaceOutbox) outboxIds.clear()
        ensureDefaultChannelLocked()
    }

    private fun scoreItem(model: LearnedPreferenceModel?, item: ReservoirItem): ScoredFeedItem {
        if (model == null) {
            return ScoredFeedItem(
                postId = item.postId,
                creatorId = item.creatorId,
                creatorName = item.creatorName,
                title = item.title,
                thumbUrl = item.thumbUrl,
                tags = item.tags,
                bookmarkCount = item.bookmarkCount,
                isR18 = item.isR18,
                isAi = item.isAi,
                score = 50.0,
                uncertainty = 1.0,
                bucket = "fresh",
            )
        }
        var z = model.bias
        val reasons = mutableListOf<ReasonChip>()
        var matched = false
        for (tag in item.tags) {
            val w = model.tagWeights[tag] ?: continue
            if (abs(w) >= 1e-4) {
                z += w
                reasons.add(ReasonChip(kind = "tag", key = tag, delta = round5(w)))
                matched = true
            }
        }
        val cw = model.creatorWeights[item.creatorId]
        if (cw != null && abs(cw) >= 1e-4) {
            z += cw
            reasons.add(ReasonChip(kind = "creator", key = item.creatorId, delta = round5(cw)))
            matched = true
        }
        val prob = sigmoid(z)
        val bucket = when {
            !matched -> "fresh"
            prob >= 0.60 -> "fit"
            else -> "adjacent"
        }
        return ScoredFeedItem(
            postId = item.postId,
            creatorId = item.creatorId,
            creatorName = item.creatorName,
            title = item.title,
            thumbUrl = item.thumbUrl,
            tags = item.tags,
            bookmarkCount = item.bookmarkCount,
            isR18 = item.isR18,
            isAi = item.isAi,
            score = round2(prob * 100.0),
            uncertainty = round5(1.0 - abs(2.0 * prob - 1.0)),
            bucket = bucket,
            reasons = reasons.sortedByDescending { abs(it.delta) }.take(8),
        )
    }

    private fun updateSm2State(
        prev: Sm2CardState?,
        postId: String,
        channelId: String,
        quality: Int,
    ): Sm2CardState {
        val q = quality.coerceIn(0, 5)
        val ease0 = prev?.ease ?: 2.5
        val reps0 = prev?.reps ?: 0
        val interval0 = prev?.intervalDays ?: 1.0
        val (reps, interval) = if (q < 3) {
            0 to 1.0
        } else {
            val nextInterval = when (reps0) {
                0 -> 1.0
                1 -> 3.0
                else -> round2(interval0 * ease0)
            }
            (reps0 + 1) to nextInterval
        }
        val ease = max(1.3, round5(ease0 + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))))
        val nextAt = Clock.System.now().toEpochMilliseconds() + (interval * 86_400_000.0).toLong()
        return Sm2CardState(
            postId = postId,
            channelId = channelId,
            ease = ease,
            intervalDays = interval,
            reps = reps,
            nextReviewAt = kotlin.time.Instant.fromEpochMilliseconds(nextAt).toString(),
        )
    }

    private data class PointSample(
        val label: Double,
        val weight: Double,
        val tags: List<String>,
        val creator: String,
    )

    private data class PairSample(
        val winTags: List<String>,
        val winCreator: String,
        val loseTags: List<String>,
        val loseCreator: String,
        val weight: Double,
    )

    companion object {
        private val ACTION_LABEL_WEIGHT: Map<String, Pair<Double, Double>> = mapOf(
            "like" to (1.0 to 1.0),
            "save" to (1.0 to 1.2),
            "tag_add" to (1.0 to 0.5),
            "zoom" to (1.0 to 0.2),
            "page_flip" to (1.0 to 0.25),
            "dwell" to (1.0 to 0.15),
            "skip" to (0.0 to 0.25),
            "weak_dislike" to (0.0 to 0.35),
            "implicit_dislike" to (0.0 to 0.9),
            "dislike" to (0.0 to 1.0),
            "permanent_hide" to (0.0 to 2.0),
            "tombstone" to (0.0 to 1.6),
            "block_creator" to (0.0 to 1.8),
            "block_tag" to (0.0 to 1.4),
            "tag_remove" to (0.0 to 0.5),
        )

        private fun sigmoid(x: Double): Double = if (x >= 0.0) {
            val z = exp(-x)
            1.0 / (1.0 + z)
        } else {
            val z = exp(x)
            z / (1.0 + z)
        }

        private fun round2(v: Double): Double = (v * 100.0).roundToInt() / 100.0
        private fun round5(v: Double): Double = (v * 100000.0).roundToInt() / 100000.0
    }
}
