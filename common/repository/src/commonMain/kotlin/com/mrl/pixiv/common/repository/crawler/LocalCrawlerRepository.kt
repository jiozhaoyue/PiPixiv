package com.mrl.pixiv.common.repository.crawler

import com.mrl.pixiv.common.data.preference.ReservoirItem
import com.mrl.pixiv.common.repository.preference.LocalPreferenceEngine
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlin.math.pow
import kotlin.random.Random

/** 本地端侧爬虫执行状态（手机与桌面共用，无需外部引擎即可写入候选蓄水池）。 */
data class LocalCrawlerStatus(
    val running: Boolean = false,
    val lastMode: String = "",
    val discoveredCount: Int = 0,
    val visitedNodes: Int = 0,
    val lastError: String? = null,
)

/**
 * 纯 Kotlin 端侧视觉爬虫 Runner：
 * - `related_bfs` / `related_dfs` 邻近图扩散（带内存已访问节点集）；
 * - `tag_time_slice` 按 `end_date` 回滚切片绕过 `offset=5000`；
 * - 指数退避 + 随机抖动应对 HTTP 429；
 * - 发现作品直接写入 `LocalPreferenceEngine` 缩略图候选蓄水池（自动跳过墓碑锁）。
 */
class LocalCrawlerRepository(
    private val preferenceEngine: LocalPreferenceEngine,
    private val sleeper: suspend (Long) -> Unit = { delay(it) },
    private val rng: Random = Random.Default,
) {
    private val visitedNodes = mutableSetOf<String>()
    private val mutableStatus = MutableStateFlow(LocalCrawlerStatus())
    val status: StateFlow<LocalCrawlerStatus> = mutableStatus.asStateFlow()

    /** 执行 `related_illusts` BFS/DFS 邻近图扩散并填充本地缩略图候选蓄水池。 */
    suspend fun crawlRelatedGraph(
        seedIllustId: String,
        fetchRelated: suspend (illustId: String) -> List<ReservoirItem>,
        strategy: String = "bfs",
        maxDepth: Int = 2,
        maxNodes: Int = 60,
        minIntervalMs: Long = 1200L,
        maxRetries429: Int = 3,
    ): List<ReservoirItem> {
        mutableStatus.value = LocalCrawlerStatus(running = true, lastMode = "related_$strategy")
        val collected = mutableListOf<ReservoirItem>()
        val seenIds = mutableSetOf<String>()
        val frontier = ArrayDeque<Pair<String, Int>>()
        frontier.addLast(seedIllustId to 0)
        try {
            while (frontier.isNotEmpty() && collected.size < maxNodes) {
                currentCoroutineContext().ensureActive()
                val (nodeId, depth) = if (strategy == "dfs") frontier.removeLast() else frontier.removeFirst()
                if (!visitedNodes.add(nodeId)) continue
                if (minIntervalMs > 0 && collected.isNotEmpty()) {
                    sleeper((minIntervalMs * rng.nextDouble(1.0, 1.35)).toLong())
                }
                val neighbors = callWithBackoff(maxRetries429) { fetchRelated(nodeId) }
                for (item in neighbors) {
                    if (preferenceEngine.isTombstoned(item.postId)) continue
                    if (seenIds.add(item.postId)) collected.add(item)
                    if (collected.size >= maxNodes) break
                    if (depth + 1 <= maxDepth && item.postId !in visitedNodes) {
                        frontier.addLast(item.postId to (depth + 1))
                    }
                }
            }
            preferenceEngine.upsertReservoir(collected)
            mutableStatus.value = LocalCrawlerStatus(
                running = false,
                lastMode = "related_$strategy",
                discoveredCount = collected.size,
                visitedNodes = visitedNodes.size,
            )
            return collected
        } catch (e: CancellationException) {
            mutableStatus.value = mutableStatus.value.copy(running = false)
            throw e
        } catch (e: Exception) {
            currentCoroutineContext().ensureActive()
            mutableStatus.value = LocalCrawlerStatus(
                running = false,
                lastMode = "related_$strategy",
                discoveredCount = collected.size,
                visitedNodes = visitedNodes.size,
                lastError = e.message ?: e::class.simpleName,
            )
            throw e
        }
    }

    /** 按 `end_date` 回滚切片召回并写入本地候选蓄水池。 */
    suspend fun crawlTagTimeSlices(
        initialEndDate: String?,
        fetchSlice: suspend (endDate: String?) -> Pair<List<ReservoirItem>, String?>,
        maxSlices: Int = 8,
        maxResults: Int = 200,
        minIntervalMs: Long = 1200L,
        maxRetries429: Int = 3,
    ): List<ReservoirItem> {
        mutableStatus.value = LocalCrawlerStatus(running = true, lastMode = "tag_time_slice")
        val collected = mutableListOf<ReservoirItem>()
        val seenIds = mutableSetOf<String>()
        var endDate = initialEndDate
        try {
            repeat(maxSlices) { idx ->
                if (collected.size >= maxResults) return@repeat
                currentCoroutineContext().ensureActive()
                if (idx > 0 && minIntervalMs > 0) {
                    sleeper((minIntervalMs * rng.nextDouble(1.0, 1.35)).toLong())
                }
                val (items, nextEndDate) = callWithBackoff(maxRetries429) { fetchSlice(endDate) }
                if (items.isEmpty()) return@repeat
                var addedThisSlice = 0
                for (item in items) {
                    if (preferenceEngine.isTombstoned(item.postId)) continue
                    if (seenIds.add(item.postId)) {
                        collected.add(item)
                        addedThisSlice++
                    }
                    if (collected.size >= maxResults) break
                }
                if (addedThisSlice == 0 || nextEndDate.isNullOrBlank()) return@repeat
                endDate = nextEndDate
            }
            preferenceEngine.upsertReservoir(collected)
            mutableStatus.value = LocalCrawlerStatus(
                running = false,
                lastMode = "tag_time_slice",
                discoveredCount = collected.size,
                visitedNodes = visitedNodes.size,
            )
            return collected
        } catch (e: CancellationException) {
            mutableStatus.value = mutableStatus.value.copy(running = false)
            throw e
        } catch (e: Exception) {
            currentCoroutineContext().ensureActive()
            mutableStatus.value = LocalCrawlerStatus(
                running = false,
                lastMode = "tag_time_slice",
                discoveredCount = collected.size,
                visitedNodes = visitedNodes.size,
                lastError = e.message ?: e::class.simpleName,
            )
            throw e
        }
    }

    fun resetVisitedCache() {
        visitedNodes.clear()
    }

    private suspend fun <T> callWithBackoff(maxRetries: Int, block: suspend () -> T): T {
        var attempt = 0
        while (true) {
            try {
                return block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                val msg = e.message.orEmpty()
                val is429 = msg.contains("429") || msg.contains("rate limit", ignoreCase = true)
                if (!is429 || attempt >= maxRetries) throw e
                val waitMs = (1500.0 * 2.0.pow(attempt) * rng.nextDouble(1.0, 1.5)).toLong()
                sleeper(waitMs)
                attempt++
            }
        }
    }
}
