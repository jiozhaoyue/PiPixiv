package com.mrl.pixiv.common.repository.preference

internal actual fun encodeTastePackZipPlatform(tasteJsonBytes: ByteArray, exportedAt: String): ByteArray =
    throw UnsupportedOperationException("ZIP taste pack export is supported on Android and Desktop.")

internal actual fun decodeTastePackZipPlatform(zipBytes: ByteArray): ByteArray =
    throw UnsupportedOperationException("ZIP taste pack import is supported on Android and Desktop.")
