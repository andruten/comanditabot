import pytest

from media_downloads.urls import (
    Platform,
    canonical_instagram_share_url,
    classify_url,
)


@pytest.mark.parametrize(
    ("url", "platform"),
    [
        ("https://www.instagram.com/p/example/", Platform.INSTAGRAM),
        ("https://instagram.com/reel/example", Platform.INSTAGRAM),
        ("https://instagram.com/stories/alice/123", Platform.INSTAGRAM),
        ("https://www.instagram.com/share/KfTad7tQC", Platform.INSTAGRAM),
        ("https://instagram.com/share/KfTad7tQC/", Platform.INSTAGRAM),
        ("https://www.instagram.com/share/p/example", Platform.INSTAGRAM),
        ("https://www.instagram.com/share/reel/example/", Platform.INSTAGRAM),
        ("https://x.com/alice/status/123", Platform.X),
        ("https://twitter.com/alice/status/123", Platform.X),
        ("https://www.facebook.com/alice/videos/123", Platform.FACEBOOK),
        ("https://fb.watch/example", Platform.FACEBOOK),
        ("https://www.tiktok.com/@alice/video/123", Platform.TIKTOK),
        ("https://vm.tiktok.com/ZN819gjqL", Platform.TIKTOK),
        ("https://www.youtube.com/shorts/example", Platform.YOUTUBE),
        ("https://m.youtube.com/watch?v=example", Platform.YOUTUBE),
        ("https://youtu.be/example", Platform.YOUTUBE),
    ],
)
def test_classify_url_accepts_supported_public_media(url, platform):
    assert classify_url(url) is platform


@pytest.mark.parametrize(
    "url",
    [
        "http://instagram.com/p/example",
        "https://instagram.com.evil.test/p/example",
        "https://instagram.com/alice",
        "https://instagram.com/share",
        "https://instagram.com/share/",
        "https://instagram.com/share/reels/audio/example",
        "https://x.com/alice",
        "https://facebook.com/groups/example",
        "https://tiktok.com/@alice",
        "https://youtube.com/channel/example",
        "https://youtube.com/watch",
        "https://example.com/video",
    ],
)
def test_classify_url_rejects_unsupported_urls(url):
    assert classify_url(url) is None


@pytest.mark.parametrize(
    ("url", "canonical"),
    [
        (
            "https://www.instagram.com/share/KfTad7tQC",
            "https://www.instagram.com/p/KfTad7tQC/",
        ),
        (
            "https://instagram.com/share/KfTad7tQC/",
            "https://www.instagram.com/p/KfTad7tQC/",
        ),
        (
            "https://www.instagram.com/share/p/example",
            "https://www.instagram.com/p/example/",
        ),
        (
            "https://www.instagram.com/share/reel/example/",
            "https://www.instagram.com/reel/example/",
        ),
        ("https://www.instagram.com/p/example/", None),
        ("https://x.com/alice/status/123", None),
        ("https://instagram.com.evil.test/share/p/example", None),
        ("https://instagram.com/share", None),
    ],
)
def test_canonical_instagram_share_url(url, canonical):
    assert canonical_instagram_share_url(url) == canonical
