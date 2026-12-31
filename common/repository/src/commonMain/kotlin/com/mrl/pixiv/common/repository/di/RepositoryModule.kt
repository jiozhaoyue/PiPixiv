package com.mrl.pixiv.common.repository.di

import com.mrl.pixiv.common.mmkv.mmkvOwner
import com.mrl.pixiv.common.mmkv.mmkvString
import com.mrl.pixiv.common.repository.EngineRepository
import com.mrl.pixiv.common.repository.crawler.LocalCrawlerRepository
import com.mrl.pixiv.common.repository.preference.LocalPreferenceEngine
import org.koin.core.annotation.ComponentScan
import org.koin.core.annotation.Module
import org.koin.core.annotation.Single

private const val PREFERENCE_OWNER_ID = "pixiv.preference"
private const val TASTE_PACK_JSON_KEY = "taste_pack_json"

@Module
@ComponentScan("com.mrl.pixiv.common.repository")
object RepositoryModule {
    /** 注册 PixAll 引擎 HTTP 仓库单例，统一复用底层连接池。 */
    @Single
    fun engineRepository(): EngineRepository = EngineRepository()

    /**
     * 注册纯 Kotlin 端侧 L0/L1 偏好学习与离线 `sync_outbox` 引擎单例。
     * 持久化走跨端 MMKV；桌面便携模式下随 `PortablePaths` 自动落盘 `<portableRoot>/data/mmkv`。
     */
    @Single
    fun localPreferenceEngine(): LocalPreferenceEngine {
        val owner = mmkvOwner(PREFERENCE_OWNER_ID)
        val field = owner.mmkvString("")
        return LocalPreferenceEngine(
            loadPersistedJson = { field.read(owner, TASTE_PACK_JSON_KEY).ifEmpty { null } },
            savePersistedJson = { raw ->
                field.write(owner, TASTE_PACK_JSON_KEY, raw)
                owner.sync()
            },
        )
    }

    /** 注册纯 Kotlin 端侧视觉爬虫 Runner 单例（手机与桌面共用）。 */
    @Single
    fun localCrawlerRepository(preferenceEngine: LocalPreferenceEngine): LocalCrawlerRepository =
        LocalCrawlerRepository(preferenceEngine = preferenceEngine)
}
