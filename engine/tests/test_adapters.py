"""适配器测试：DTO 映射 + 来源分派 + FANBOX 全类型（MockTransport，fixture JSON）。"""

import asyncio
import json

import httpx

from pixall.adapters.pixiv.adapter import PixivAdapter
from pixall.adapters.pixiv.fanbox import FanboxAPI, post_to_dto
from pixall.adapters.pixiv.sources import illust_to_dto, novel_to_dto
from pixall.core.ports import SourceSpec

TEST_CFG = {
    "adapters": {
        "pixiv": {
            "app_api_base": "https://app-api.test",
            "oauth_base": "https://oauth.test",
            "client_id": "cid",
            "client_secret": "cs",
            "redirect_uri": "r",
            "user_agent": "UA",
            "search_target_default": "partial_match_for_tags",
            "sort_default": "date_desc",
        },
        "fanbox": {
            "api_base": "https://fanbox-api.test",
            "origin": "https://www.fanbox.cc",
            "session_cookie_env": "PIXALL_FANBOX_SESSID_TEST",
        },
    },
    "net": {"timeout_seconds": 5, "pximg": {"host": "i.pximg.net"}},
}

ILLUST = {
    "id": 1001,
    "title": "Test/Title: 1",
    "type": "illust",
    "page_count": 2,
    "tags": [{"name": "風景"}, {"name": "R-18"}],
    "user": {"id": 42},
    "image_urls": {"square_medium": "https://i.pximg.net/c/sq/1001.jpg"},
    "meta_pages": [
        {"images": {"original": "https://i.pximg.net/img-original/1001-p0.jpg"}},
        {"images": {"original": "https://i.pximg.net/img-original/1001-p1.jpg"}},
    ],
    "caption": "cap",
    "x_restrict": 1,
}

NOVEL = {
    "id": 2001,
    "title": "Novel",
    "tags": [{"name": "SF"}],
    "user": {"id": 42},
    "image_urls": {"square_medium": "t.jpg"},
    "text_length": 100,
}


def test_illust_to_dto_mapping():
    dto = illust_to_dto(ILLUST)
    assert dto.post_id == "1001" and dto.creator_id == "42"
    assert dto.post_type == "manga"  # page_count 2 → manga
    assert dto.page_count == 2
    assert dto.tags == ("風景", "R-18")
    assert dto.file_urls[0].endswith("1001-p0.jpg")
    assert dto.meta["is_r18"] is True


def test_illust_ugoira_type():
    dto = illust_to_dto({**ILLUST, "type": "ugoira", "page_count": 1})
    assert dto.post_type == "ugoira"


def test_novel_to_dto():
    dto = novel_to_dto(NOVEL)
    assert dto.post_type == "novel" and dto.file_urls == ()
    assert dto.meta["text_length"] == 100


def test_tag_search_discover_paginates():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(
                200,
                json={
                    "illusts": [ILLUST],
                    "next_url": "https://app-api.test/v1/search/illust?word=x&offset=30",
                },
            )
        return httpx.Response(200, json={"illusts": [], "next_url": None})

    api = PixivAdapter(
        TEST_CFG, refresh_token_value="rt", client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )
    api.app_api.access_token = "AT"
    spec = SourceSpec(platform="pixiv", source_type="tag_search", params={"word": "x"})
    dtos = asyncio.run(api.discover(spec))
    assert len(dtos) == 1 and calls["n"] == 2


def test_manual_ids_source():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/illust/detail"
        return httpx.Response(200, json={"illust": ILLUST})

    api = PixivAdapter(
        TEST_CFG, refresh_token_value="rt", client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )
    api.app_api.access_token = "AT"
    spec = SourceSpec(platform="pixiv", source_type="manual_ids", params={"post_ids": ["1001"]})
    dtos = asyncio.run(api.discover(spec))
    assert dtos[0].post_id == "1001"


def test_novel_series_discover():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"novel_series_detail": {"id": 9, "title": "S", "novels": [NOVEL]}})

    api = PixivAdapter(
        TEST_CFG, refresh_token_value="rt", client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )
    api.app_api.access_token = "AT"
    spec = SourceSpec(platform="pixiv", source_type="novel_series", params={"series_id": "9"})
    dtos = asyncio.run(api.discover(spec))
    assert dtos[0].post_type == "novel"


def _fanbox_post_full():
    return {
        "id": "5001",
        "title": "FB Post",
        "creatorId": "creatorX",
        "type": "file",
        "isRestrained": False,
        "feeRequired": 500,
        "coverImageUrl": "https://cdn.fanbox.cc/cover.jpg",
        "publishedDatetime": "2026-01-01",
        "body": {
            "images": [{"originalUrl": "https://fanbox.example/1.jpg"}],
            "files": [{"url": "https://fanbox.example/a.zip", "name": "a.zip"}],
            "video": {"videoUrl": "https://fanbox.example/v.mp4"},
        },
    }


def test_fanbox_post_to_dto_all_media():
    dto = post_to_dto(_fanbox_post_full())
    assert dto.platform == "fanbox" and dto.post_type == "file"
    urls = dto.file_urls
    assert len(urls) == 3  # 图片+附件+视频
    assert dto.meta["fee_required"] == 500


def test_fanbox_paid_locked_no_body():
    post = {
        "id": "5002",
        "title": "Paid",
        "creatorId": "c",
        "type": "image",
        "isRestrained": True,
        "feeRequired": 1980,
        "body": None,
    }
    dto = post_to_dto(post)
    assert dto.meta["paid_locked"] is True
    assert dto.file_urls == ()  # 未购内容绝不给 URL


def test_fanbox_discover_creator_list_and_detail():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Origin") == "https://www.fanbox.cc"
        if request.url.path == "/post.listCreator":
            return httpx.Response(
                200,
                json={
                    "body": {
                        "items": [{"id": "5001", "title": "FB Post", "creatorId": "creatorX", "type": "file"}]
                    }
                },
            )
        if request.url.path == "/post.get":
            return httpx.Response(200, json={"body": _fanbox_post_full()})
        return httpx.Response(404)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    api = FanboxAPI(TEST_CFG, session_id="sess123", client=client)
    spec = SourceSpec(platform="fanbox", source_type="fanbox_creator", params={"creator_id": "creatorX"})
    dtos = asyncio.run(_collect(api, spec))
    assert dtos[0].post_id == "5001"
    assert len(dtos[0].file_urls) == 3


async def _collect(api, spec):
    from pixall.adapters.pixiv.fanbox import discover_fanbox

    return [p async for p in discover_fanbox(api, spec)]


def test_fanbox_session_cookie_sent():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["cookie"] = request.headers.get("Cookie", "")
        return httpx.Response(200, json={"body": {"items": []}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    api = FanboxAPI(TEST_CFG, session_id="SESS", client=client)
    asyncio.run(_collect(api, SourceSpec(platform="fanbox", source_type="fanbox_following", params={})))
    assert captured["cookie"] == "FANBOXSESSID=SESS"


_ = json  # 保持导入
