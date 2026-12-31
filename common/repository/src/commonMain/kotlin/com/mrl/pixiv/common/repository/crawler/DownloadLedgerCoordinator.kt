package com.mrl.pixiv.common.repository.crawler

import com.mrl.pixiv.common.data.preference.DownloadLedgerEntry
import kotlinx.atomicfu.locks.SynchronizedObject
import kotlinx.atomicfu.locks.synchronized
import kotlin.math.max
import kotlin.time.Clock
import kotlin.time.ExperimentalTime

/**
 * 统一任务账本协调器（`DownloadManager` ↔ `pixall-engine` ↔ `LocalCrawlerRepository` 无损热切）。
 * 主键为 `(illustId, pageIndex)`，以单调递增 `attemptToken` 防止旧引擎在切换后覆盖新进度。
 */
@OptIn(ExperimentalTime::class)
class DownloadLedgerCoordinator {
    private val lock = SynchronizedObject()
    private val entries = linkedMapOf<Pair<Long, Int>, DownloadLedgerEntry>()

    private fun nowIso(): String = Clock.System.now().toString()

    fun get(illustId: Long, pageIndex: Int): DownloadLedgerEntry? = synchronized(lock) {
        entries[illustId to pageIndex]
    }

    fun listAll(): List<DownloadLedgerEntry> = synchronized(lock) {
        entries.values.toList()
    }

    /** 幂等新增或按 `expectedToken` 乐观锁更新任务账本条目。 */
    fun upsert(
        illustId: Long,
        pageIndex: Int,
        activeEngine: String = DownloadLedgerEntry.ENGINE_NATIVE,
        status: String = DownloadLedgerEntry.STATUS_PENDING,
        byteOffset: Long = 0L,
        totalBytes: Long? = null,
        tempPath: String? = null,
        crawlerCursor: String? = null,
        sourceUrl: String? = null,
        expectedToken: Long? = null,
    ): DownloadLedgerEntry = synchronized(lock) {
        require(illustId >= 1L && pageIndex >= 0 && byteOffset >= 0L) {
            "无效账本参数：illustId=$illustId pageIndex=$pageIndex byteOffset=$byteOffset"
        }
        val key = illustId to pageIndex
        val existing = entries[key]
        if (existing == null) {
            check(expectedToken == null || expectedToken == 1L) {
                "预期代际 $expectedToken 与未创建条目不符"
            }
            val created = DownloadLedgerEntry(
                illustId = illustId,
                pageIndex = pageIndex,
                attemptToken = 1L,
                activeEngine = activeEngine,
                status = status,
                byteOffset = byteOffset,
                totalBytes = totalBytes,
                tempPath = tempPath,
                crawlerCursor = crawlerCursor,
                sourceUrl = sourceUrl,
                updatedAt = nowIso(),
            )
            entries[key] = created
            return created
        }
        check(expectedToken == null || expectedToken == existing.attemptToken) {
            "过期代际 expectedToken=$expectedToken，当前=${existing.attemptToken}"
        }
        val updated = existing.copy(
            activeEngine = activeEngine,
            status = status,
            byteOffset = max(existing.byteOffset, byteOffset),
            totalBytes = totalBytes ?: existing.totalBytes,
            tempPath = tempPath ?: existing.tempPath,
            crawlerCursor = crawlerCursor ?: existing.crawlerCursor,
            sourceUrl = sourceUrl ?: existing.sourceUrl,
            updatedAt = nowIso(),
        )
        entries[key] = updated
        updated
    }

    /** 挂起原引擎最新字节偏移与游标并原子递增 `attemptToken`，交接至 `targetEngine`。 */
    fun handoff(
        illustId: Long,
        pageIndex: Int,
        targetEngine: String,
        flushedByteOffset: Long? = null,
        totalBytes: Long? = null,
        tempPath: String? = null,
        crawlerCursor: String? = null,
        expectedToken: Long? = null,
    ): DownloadLedgerEntry = synchronized(lock) {
        val key = illustId to pageIndex
        val current = checkNotNull(entries[key]) { "账本条目不存在：($illustId, $pageIndex)" }
        check(expectedToken == null || expectedToken == current.attemptToken) {
            "过期代际 expectedToken=$expectedToken，当前=${current.attemptToken}"
        }
        val nextOffset = if (flushedByteOffset != null) {
            require(flushedByteOffset >= 0L) { "flushedByteOffset 不可为负" }
            max(current.byteOffset, flushedByteOffset)
        } else {
            current.byteOffset
        }
        val nextStatus = if (current.status == DownloadLedgerEntry.STATUS_SUCCEEDED ||
            current.status == DownloadLedgerEntry.STATUS_DEAD
        ) {
            current.status
        } else {
            DownloadLedgerEntry.STATUS_PAUSED
        }
        val handed = current.copy(
            attemptToken = current.attemptToken + 1L,
            activeEngine = targetEngine,
            status = nextStatus,
            byteOffset = nextOffset,
            totalBytes = totalBytes ?: current.totalBytes,
            tempPath = tempPath ?: current.tempPath,
            crawlerCursor = crawlerCursor ?: current.crawlerCursor,
            updatedAt = nowIso(),
        )
        entries[key] = handed
        handed
    }

    /** 仅当 `attemptToken` 匹配当前代际时推进偏移，防止旧任务污染新引擎进度。 */
    fun updateProgressForToken(
        illustId: Long,
        pageIndex: Int,
        attemptToken: Long,
        byteOffset: Long,
        totalBytes: Long? = null,
        status: String? = null,
        tempPath: String? = null,
    ): Boolean = synchronized(lock) {
        val key = illustId to pageIndex
        val current = entries[key] ?: return false
        if (current.attemptToken != attemptToken) return false
        entries[key] = current.copy(
            byteOffset = max(current.byteOffset, max(0L, byteOffset)),
            totalBytes = totalBytes ?: current.totalBytes,
            status = status ?: current.status,
            tempPath = tempPath ?: current.tempPath,
            updatedAt = nowIso(),
        )
        true
    }

    fun restore(items: List<DownloadLedgerEntry>) = synchronized(lock) {
        items.forEach { entries[it.illustId to it.pageIndex] = it }
    }
}
