package com.mrl.pixiv.common.portable

import kotlin.test.Test
import kotlin.test.assertEquals

class PortablePathsTest {
    @Test
    fun resolveRootFollowsPrecedence() {
        assertEquals(
            "/env/root",
            PortablePaths.resolveRoot(
                envOverride = "/env/root/",
                appDir = "/portable/app",
                fallbackDir = "/os/default",
                markerExists = { true },
            ),
        )
        assertEquals(
            "/portable/app",
            PortablePaths.resolveRoot(
                envOverride = null,
                appDir = "/portable/app",
                fallbackDir = "/os/default",
                markerExists = { it == "/portable/app" },
            ),
        )
        assertEquals(
            "/os/default",
            PortablePaths.resolveRoot(
                envOverride = "   ",
                appDir = "/portable/app",
                fallbackDir = "/os/default",
                markerExists = { false },
            ),
        )
        assertEquals("/portable/app/data", PortablePaths.childDir("/portable/app", "data"))
    }
}
