package com.mrl.pixiv.common.repository.preference

import com.mrl.pixiv.common.data.preference.DownloadLedgerEntry
import com.mrl.pixiv.common.data.preference.ExposurePolicyConfig
import com.mrl.pixiv.common.data.preference.ReservoirItem
import com.mrl.pixiv.common.data.preference.RuleDomain
import com.mrl.pixiv.common.data.preference.SessionExploreMode
import com.mrl.pixiv.common.data.preference.UnmarkedExposurePolicy
import com.mrl.pixiv.common.repository.crawler.DownloadLedgerCoordinator
import com.mrl.pixiv.common.repository.crawler.LocalCrawlerRepository
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class LocalPreferenceAndCrawlerTest {
    @Test
    fun localL1TrainingUndoTombstoneAndTastePackZipRoundtrip() {
        var persisted: String? = null
        val engine = LocalPreferenceEngine(
            loadPersistedJson = { persisted },
            savePersistedJson = { persisted = it },
        )
        val cLike = ReservoirItem(postId = "10", creatorId = "u1", tags = listOf("landscape", "sunset"))
        val cDis = ReservoirItem(postId = "11", creatorId = "u2", tags = listOf("mecha", "dark"))
        val cFresh = ReservoirItem(postId = "12", creatorId = "u3", tags = listOf("unseen"), bookmarkCount = 999)
        engine.upsertReservoir(listOf(cLike, cDis, cFresh))

        engine.recordFeedback(postId = "10", action = "like", tags = cLike.tags, creatorId = "u1")
        engine.recordFeedback(postId = "11", action = "dislike", tags = cDis.tags, creatorId = "u2")
        val tombEv = engine.recordFeedback(postId = "99", action = "tombstone", note = "bad")
        assertTrue(engine.isTombstoned("99"))
        engine.undoEvent(tombEv.eventId)
        assertFalse(engine.isTombstoned("99"))

        val model = engine.trainChannel("default", epochs = 120)
        assertTrue((model.tagWeights["landscape"] ?: 0.0) > (model.tagWeights["mecha"] ?: 0.0))

        val feed = engine.buildCuratedFeed("default", mode = SessionExploreMode.BALANCED, limit = 3)
        assertEquals("10", feed.first().postId)
        assertTrue(feed.first().reasons.isNotEmpty())

        val pairs = engine.selectCalibrationPairs("default", pairCount = 2)
        assertEquals(2, pairs.size)

        val zipBytes = TastePackCodec.encodeZipBytes(engine.exportTastePack())
        val decoded = TastePackCodec.decodeZipBytes(zipBytes)
        assertEquals(model.tagWeights, decoded.models["default"]?.tagWeights)
        assertTrue(engine.pendingOutboxEvents().isNotEmpty())
        engine.markOutboxSynced(engine.pendingOutboxEvents().map { it.eventId })
        assertTrue(engine.pendingOutboxEvents().isEmpty())
    }

    @Test
    fun localCrawlerSupportsRelatedBfsTimeSliceAndBackoff() = runTest {
        val pref = LocalPreferenceEngine()
        pref.recordFeedback(postId = "blocked", action = "tombstone")
        val sleeps = mutableListOf<Long>()
        val crawler = LocalCrawlerRepository(pref, sleeper = { sleeps.add(it) })
        var attempts = 0
        val rel = crawler.crawlRelatedGraph(
            seedIllustId = "1",
            strategy = "bfs",
            maxDepth = 1,
            maxNodes = 10,
            minIntervalMs = 0L,
            fetchRelated = { id ->
                attempts++
                if (attempts == 1) throw RuntimeException("HTTP 429 rate limit")
                if (id == "1") {
                    listOf(
                        ReservoirItem(postId = "2", tags = listOf("sky")),
                        ReservoirItem(postId = "blocked", tags = listOf("sky")),
                    )
                } else {
                    emptyList()
                }
            },
        )
        assertEquals(listOf("2"), rel.map { it.postId })
        assertTrue(sleeps.isNotEmpty())

        val sliced = crawler.crawlTagTimeSlices(
            initialEndDate = null,
            maxSlices = 2,
            minIntervalMs = 0L,
            fetchSlice = { ed ->
                if (ed == null) listOf(ReservoirItem(postId = "20")) to "2026-12-01"
                else listOf(ReservoirItem(postId = "19")) to null
            },
        )
        assertEquals(setOf("20", "19"), sliced.map { it.postId }.toSet())
    }

    @Test
    fun ledgerHandoffEnforcesMonotonicTokenAndExposurePolicyHidesUndoably() {
        val ledger = DownloadLedgerCoordinator()
        val s1 = ledger.upsert(
            illustId = 555L,
            pageIndex = 0,
            activeEngine = DownloadLedgerEntry.ENGINE_NATIVE,
            status = DownloadLedgerEntry.STATUS_RUNNING,
            byteOffset = 1024L,
            totalBytes = 4096L,
            crawlerCursor = "cursor-1",
        )
        assertEquals(1L, s1.attemptToken)
        val s2 = ledger.handoff(
            illustId = 555L,
            pageIndex = 0,
            targetEngine = DownloadLedgerEntry.ENGINE_REMOTE,
            flushedByteOffset = 2048L,
            expectedToken = 1L,
        )
        assertEquals(2L, s2.attemptToken)
        assertEquals(DownloadLedgerEntry.ENGINE_REMOTE, s2.activeEngine)
        assertEquals(DownloadLedgerEntry.STATUS_PAUSED, s2.status)
        assertEquals(2048L, s2.byteOffset)
        assertFalse(ledger.updateProgressForToken(555L, 0, attemptToken = 1L, byteOffset = 3000L))
        assertFailsWith<IllegalStateException> {
            ledger.handoff(555L, 0, DownloadLedgerEntry.ENGINE_LOCAL_CRAWLER, expectedToken = 1L)
        }
        assertTrue(ledger.updateProgressForToken(555L, 0, attemptToken = 2L, byteOffset = 3072L))

        val pref = LocalPreferenceEngine()
        pref.upsertReservoir(listOf(ReservoirItem(postId = "h1", tags = listOf("sky"))))
        assertNull(pref.recordExposureIfEnabled("h1", RuleDomain.HOME_RECOMMEND))
        pref.updateExposurePolicy(
            ExposurePolicyConfig(
                unmarkedAction = UnmarkedExposurePolicy.PERMANENT_HIDE,
                exemptActions = listOf("bookmark"),
                domains = listOf(RuleDomain.HOME_RECOMMEND),
            ),
        )
        assertNull(pref.recordExposureIfEnabled("h1", RuleDomain.HOME_RECOMMEND, listOf("bookmark")))
        val hideEv = assertNotNull(pref.recordExposureIfEnabled("h1", RuleDomain.HOME_RECOMMEND))
        assertTrue(pref.buildCuratedFeed("default").none { it.postId == "h1" })
        pref.undoEvent(hideEv.eventId)
        assertTrue(pref.buildCuratedFeed("default").any { it.postId == "h1" })
    }
}
