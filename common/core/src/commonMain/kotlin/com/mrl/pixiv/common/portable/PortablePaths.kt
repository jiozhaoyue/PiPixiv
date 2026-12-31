package com.mrl.pixiv.common.portable

/**
 * 桌面与便携包统一根锚点解析规则（纯函数，便于跨端与单测验证）。
 * 优先级：环境变量显式覆盖 → 程序同级（AppImage 取包外同级目录）存在 `portable.marker` → 系统标准目录。
 */
object PortablePaths {
    const val MARKER_FILENAME: String = "portable.marker"
    const val ENV_DATA_DIR: String = "PIPIXIV_DATA_DIR"
    const val DATA_SUBDIR: String = "data"
    const val LIBRARY_SUBDIR: String = "library"
    const val CRAWLER_MODULE_SUBDIR: String = "modules/crawler"
    const val MODELS_MODULE_SUBDIR: String = "modules/models"

    /**
     * 按既定优先级解析应用数据根目录；[markerExists] 用于注入文件系统探测结果。
     */
    fun resolveRoot(
        envOverride: String?,
        appDir: String?,
        fallbackDir: String,
        markerExists: (dirPath: String) -> Boolean,
    ): String {
        val forced = envOverride?.trim()?.takeIf { it.isNotEmpty() }
        if (forced != null) return normalizeDir(forced)
        val candidate = appDir?.trim()?.takeIf { it.isNotEmpty() }
        if (candidate != null && markerExists(normalizeDir(candidate))) {
            return normalizeDir(candidate)
        }
        return normalizeDir(fallbackDir)
    }

    /** 基于解析后的根目录拼接子目录路径（统一使用 `/` 分隔符）。 */
    fun childDir(root: String, relativeSubdir: String): String {
        val base = normalizeDir(root)
        val sub = relativeSubdir.trim().trim('/')
        return if (sub.isEmpty()) base else "$base/$sub"
    }

    private fun normalizeDir(raw: String): String =
        raw.replace('\\', '/').trimEnd('/').ifEmpty { "/" }
}
