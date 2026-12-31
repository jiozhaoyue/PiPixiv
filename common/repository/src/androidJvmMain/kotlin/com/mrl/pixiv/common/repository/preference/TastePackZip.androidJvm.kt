package com.mrl.pixiv.common.repository.preference

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

private fun sha256Hex(bytes: ByteArray): String =
    MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

internal actual fun encodeTastePackZipPlatform(tasteJsonBytes: ByteArray, exportedAt: String): ByteArray {
    val sha = sha256Hex(tasteJsonBytes)
    val manifest = """
        {
          "schema_version": 1,
          "format": "pixall-taste-pack",
          "exported_at": "$exportedAt",
          "files": {
            "taste.json": {
              "size_bytes": ${tasteJsonBytes.size},
              "sha256": "$sha"
            }
          }
        }
    """.trimIndent().encodeToByteArray()

    val out = ByteArrayOutputStream()
    ZipOutputStream(out).use { zos ->
        zos.putNextEntry(ZipEntry("taste.json"))
        zos.write(tasteJsonBytes)
        zos.closeEntry()
        zos.putNextEntry(ZipEntry("manifest.json"))
        zos.write(manifest)
        zos.closeEntry()
    }
    return out.toByteArray()
}

internal actual fun decodeTastePackZipPlatform(zipBytes: ByteArray): ByteArray {
    var tasteBytes: ByteArray? = null
    var manifestText: String? = null
    ZipInputStream(ByteArrayInputStream(zipBytes)).use { zis ->
        var entry = zis.nextEntry
        while (entry != null) {
            when (entry.name) {
                "taste.json" -> tasteBytes = zis.readBytes()
                "manifest.json" -> manifestText = zis.readBytes().decodeToString()
            }
            zis.closeEntry()
            entry = zis.nextEntry
        }
    }
    val payload = requireNotNull(tasteBytes) { "taste pack missing taste.json" }
    val manifest = manifestText
    if (manifest != null) {
        val expected = runCatching {
            Json.parseToJsonElement(manifest).jsonObject["files"]
                ?.jsonObject?.get("taste.json")
                ?.jsonObject?.get("sha256")
                ?.jsonPrimitive?.content
        }.getOrNull()
        if (!expected.isNullOrEmpty() && sha256Hex(payload) != expected.lowercase()) {
            throw IllegalArgumentException("taste.json sha256 mismatch")
        }
    }
    return payload
}
