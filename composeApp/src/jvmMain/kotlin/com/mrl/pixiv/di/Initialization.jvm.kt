package com.mrl.pixiv.di

import com.ctrip.flight.mmkv.MMKVCLibLoader
import com.ctrip.flight.mmkv.MMKVLogLevel
import com.ctrip.flight.mmkv.initialize
import com.mrl.pixiv.common.analytics.captureDesktopFatalException
import com.mrl.pixiv.common.analytics.flushDesktopAnalytics
import com.mrl.pixiv.common.logs.AppLogStore
import com.mrl.pixiv.common.portable.PortablePaths
import io.github.vinceglb.filekit.FileKit
import io.github.vinceglb.filekit.absolutePath
import io.github.vinceglb.filekit.div
import io.github.vinceglb.filekit.filesDir
import java.nio.file.Files
import java.nio.file.Path
import java.util.Locale
import kotlin.system.exitProcess

private const val MMKV_FATAL_MECHANISM_TYPE = "MMKVInitFatalError"
private const val MMKV_ANALYTICS_FLUSH_TIMEOUT_MILLIS = 2_000L

/**
 * 解析桌面端 MMKV 存储根目录：优先遵循 `PIPIXIV_DATA_DIR`，其次探测 `APPIMAGE` 同级或程序目录祖先（最多 4 层）是否存在 `portable.marker`，
 * 命中便携标记时写入 `<root>/data/mmkv`，否则回退系统标准目录。
 */
internal fun resolveDesktopMMKVRootDir(
    envOverride: String? = System.getenv(PortablePaths.ENV_DATA_DIR),
    appImagePath: String? = System.getenv("APPIMAGE"),
    appPath: String? = System.getProperty("jpackage.app-path"),
    fallbackDir: String = (FileKit.filesDir / "mmkv").absolutePath(),
    markerExists: (dirPath: String) -> Boolean = { dir ->
        Files.isRegularFile(Path.of(dir, PortablePaths.MARKER_FILENAME))
    },
): String {
    val startDir = when {
        !appImagePath.isNullOrBlank() -> Path.of(appImagePath).toAbsolutePath().parent
        !appPath.isNullOrBlank() -> Path.of(appPath).toAbsolutePath().parent
        else -> null
    }
    val candidatePortableDir = startDir?.let { start ->
        generateSequence(start) { it.parent }
            .take(5)
            .map { it.toString() }
            .firstOrNull { markerExists(it) }
    }
    val normalizedFallback = fallbackDir.replace('\\', '/').trimEnd('/').ifEmpty { "/" }
    val resolvedRoot = PortablePaths.resolveRoot(
        envOverride = envOverride,
        appDir = candidatePortableDir,
        fallbackDir = fallbackDir,
        markerExists = markerExists,
    )
    return if (resolvedRoot == normalizedFallback) {
        fallbackDir
    } else {
        PortablePaths.childDir(resolvedRoot, "${PortablePaths.DATA_SUBDIR}/mmkv")
    }
}

/** 桌面端 MMKV 初始化阶段可替换的运行时依赖集合，便于单元测试隔离外部副作用。 */
internal data class DesktopMMKVStartupRuntime(
    val rootDirProvider: () -> String = ::resolveDesktopMMKVRootDir,
    val libraryPathResolver: () -> Path = ::resolveMMKVNativeLibraryPath,
    val initializeNative: (rootDir: String, loader: MMKVCLibLoader, logLevel: MMKVLogLevel) -> Unit = ::initialize,
    val probeLoadFailure: (libraryPath: Path, error: Throwable) -> NativeLibraryLoadDiagnostic? =
        { path, error -> probeNativeLibraryLoadFailure(path, error) },
    val reportFatal: (
        error: Throwable,
        failureKind: MMKVStartupFailureKind,
        diagnostic: NativeLibraryLoadDiagnostic?,
    ) -> Unit = ::reportDesktopMMKVFatalError,
    val showErrorDialog: (title: String, message: String, osName: String, locale: Locale) -> Unit =
        ::showDesktopStartupErrorDialogIfInteractive,
    val exit: (Int) -> Unit = ::exitProcess,
    val localeProvider: () -> Locale = Locale::getDefault,
    val osName: String = System.getProperty("os.name").orEmpty(),
)

actual fun initializeMMKV(logLevel: MMKVLogLevel) {
    initializeDesktopMMKV(logLevel = logLevel)
}

internal fun initializeDesktopMMKV(
    logLevel: MMKVLogLevel,
    runtime: DesktopMMKVStartupRuntime = DesktopMMKVStartupRuntime(),
) {
    var resolvedLibraryPath: Path? = null
    val loader = MMKVCLibLoader {
        runtime.libraryPathResolver().also { resolvedLibraryPath = it }.toString()
    }

    try {
        runtime.initializeNative(runtime.rootDirProvider(), loader, logLevel)
    } catch (e: Throwable) {
        if (e is VirtualMachineError) throw e

        val diagnostic = resolvedLibraryPath?.let { path ->
            runCatching { runtime.probeLoadFailure(path, e) }.getOrNull()
        }

        // 若 Windows 宽字符加载探测成功（例如短暂的杀毒扫描锁已释放），仅重试一次以尝试无感恢复。
        val finalError = if (diagnostic?.wideLoadSucceeded == true) {
            try {
                runtime.initializeNative(runtime.rootDirProvider(), loader, logLevel)
                return
            } catch (retryError: Throwable) {
                if (retryError is VirtualMachineError) throw retryError
                retryError
            }
        } else {
            e
        }

        val failureKind = classifyMMKVStartupFailure(finalError, diagnostic)
        runtime.reportFatal(finalError, failureKind, diagnostic)

        val locale = runtime.localeProvider()
        val libraryName = diagnostic?.libraryName ?: expectedMMKVLibraryName(runtime.osName)
        val dialogContent = formatDesktopStorageStartupError(
            failureKind = failureKind,
            libraryName = libraryName,
            diagnostic = diagnostic,
            locale = locale,
        )
        runIgnoringFailure {
            runtime.showErrorDialog(dialogContent.title, dialogContent.message, runtime.osName, locale)
        }
        runtime.exit(-1)
    }
}

private fun reportDesktopMMKVFatalError(
    error: Throwable,
    failureKind: MMKVStartupFailureKind,
    diagnostic: NativeLibraryLoadDiagnostic?,
) {
    val diagnosticSummary = diagnostic?.toLogSummary(failureKind) ?: "failure_kind=${failureKind.tagValue}"
    // 启动阶段原生库加载失败时同步输出到 stderr，避免终端和 CI 中无日志静默退出。
    runIgnoringFailure {
        System.err.println(
            "Desktop MMKV storage initialization failed ($diagnosticSummary): ${error.message ?: error::class.simpleName}",
        )
        error.printStackTrace(System.err)
    }
    // 本地日志落盘、崩溃上报与队列刷新均独立容错，避免单步异常阻断后续步骤与退出流程。
    runIgnoringFailure {
        AppLogStore.recordCrash(
            throwable = error,
            tag = "MMKV",
            message = "Desktop storage initialization failed ($diagnosticSummary)",
        )
    }
    runIgnoringFailure {
        val tags = diagnostic?.toSentryTags(failureKind) ?: mapOf("mmkv.failure_kind" to failureKind.tagValue)
        val extra = diagnostic?.toSentryExtra(failureKind) ?: mapOf("failure_kind" to failureKind.tagValue)
        captureDesktopFatalException(
            error = error,
            mechanismType = MMKV_FATAL_MECHANISM_TYPE,
            tags = tags,
            extra = extra,
        )
    }
    runIgnoringFailure {
        // 在展示阻塞式原生弹窗和退出进程前主动刷新 Sentry，避免用户直接关闭或杀进程导致事件丢失。
        flushDesktopAnalytics(MMKV_ANALYTICS_FLUSH_TIMEOUT_MILLIS)
    }
}

private inline fun runIgnoringFailure(block: () -> Unit) {
    try {
        block()
    } catch (_: Throwable) {
        // 启动收尾中的单步失败不得阻断其余步骤或进程退出。
    }
}

private fun resolveMMKVNativeLibraryPath(): Path {
    val resourcesDirectory = requireNotNull(
        System.getProperty("compose.application.resources.dir"),
    ) {
        "Compose application resources directory is unavailable. " +
            "Run the desktop app through a Gradle run or packaging task."
    }
    val osName = System.getProperty("os.name")
    val libraryName = expectedMMKVLibraryName(osName.orEmpty()).takeIf { it != "mmkv" }
        ?: error("Unsupported desktop OS: $osName")
    // 安装包会在打包阶段内置该原生库文件，启动阶段只负责定位已安装文件。
    val libraryPath = Path.of(resourcesDirectory, "composeResources", "files", "mmkv", libraryName)
        .toAbsolutePath()
        .normalize()
    check(Files.isRegularFile(libraryPath)) {
        "MMKV native library is missing: $libraryName"
    }
    return libraryPath.toRealPath()
}
