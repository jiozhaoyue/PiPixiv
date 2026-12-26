package com.mrl.pixiv.common.data.setting

import kotlinx.serialization.Serializable

/**
 * PixAll 本地/远程引擎连接与委托设置。
 * 保持全默认值以兼容历史 `UserPreference` 持久化快照。
 */
@Serializable
data class EngineSettings(
    val enabled: Boolean = false,
    val baseUrl: String = DEFAULT_BASE_URL,
    val bearerToken: String = "",
    val delegateDownloads: Boolean = false,
    val syncMuteRules: Boolean = false,
) {
    /**
     * 规范化引擎基地址（去除首尾空白与末尾斜杠）。
     */
    fun normalizedBaseUrl(): String = baseUrl.trim().trimEnd('/')

    /**
     * 生成可选的 Bearer 鉴权请求头值；未配置令牌时返回 null。
     */
    fun authorizationHeaderOrNull(): String? =
        bearerToken.trim().takeIf { it.isNotEmpty() }?.let { "Bearer $it" }

    companion object {
        const val DEFAULT_BASE_URL = "http://127.0.0.1:8787"
    }
}
