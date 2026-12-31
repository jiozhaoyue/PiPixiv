package com.mrl.pixiv.common.repository.preference

import com.mrl.pixiv.common.data.preference.TastePackData
import kotlinx.serialization.json.Json

/** 跨三端互通的口味包 JSON / `.zip` 编解码契约。 */
object TastePackCodec {
    val json: Json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
        prettyPrint = true
    }

    fun encodeJson(pack: TastePackData): String =
        json.encodeToString(TastePackData.serializer(), pack)

    fun decodeJson(raw: String): TastePackData =
        json.decodeFromString(TastePackData.serializer(), raw)

    fun encodeZipBytes(pack: TastePackData): ByteArray =
        encodeTastePackZipPlatform(encodeJson(pack).encodeToByteArray(), pack.exportedAt)

    fun decodeZipBytes(bytes: ByteArray): TastePackData =
        decodeJson(decodeTastePackZipPlatform(bytes).decodeToString())
}

internal expect fun encodeTastePackZipPlatform(tasteJsonBytes: ByteArray, exportedAt: String): ByteArray

internal expect fun decodeTastePackZipPlatform(zipBytes: ByteArray): ByteArray
