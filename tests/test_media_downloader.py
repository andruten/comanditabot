from pathlib import Path

import pytest
import yt_dlp
from yt_dlp.networking.impersonate import ImpersonateTarget

from media_downloads.downloader import (
    DownloadError,
    MediaDownloader,
    MediaTooLargeError,
    NoMediaError,
    YtDlpExtractor,
)

MIB = 1024 * 1024


class FakeExtractor:
    def __init__(self, files):
        self.files = files
        self.urls = []

    def extract(self, url, output_directory):
        self.urls.append(url)
        output_paths = []
        for name, size in self.files:
            output_path = output_directory / name
            output_path.write_bytes(b"x" * size)
            output_paths.append(output_path)
        return output_paths


def test_download_preserves_extractor_file_order(tmp_path):
    extractor = FakeExtractor([("first.jpg", 1), ("second.mp4", 1)])
    downloader = MediaDownloader(extractor=extractor, max_file_size_bytes=45 * MIB)

    files = downloader.download("https://x.com/alice/status/1", tmp_path)

    assert extractor.urls == ["https://x.com/alice/status/1"]
    assert [file.path.name for file in files] == ["first.jpg", "second.mp4"]


def test_download_rejects_oversized_non_video_file(tmp_path):
    downloader = MediaDownloader(
        extractor=FakeExtractor([("image.jpg", 46 * MIB)]), max_file_size_bytes=45 * MIB
    )

    with pytest.raises(MediaTooLargeError):
        downloader.download("https://x.com/alice/status/1", tmp_path)


def test_download_allows_oversized_videos_for_compression(tmp_path):
    downloader = MediaDownloader(
        extractor=FakeExtractor([("clip.mp4", 46 * MIB)]), max_file_size_bytes=45 * MIB
    )

    files = downloader.download("https://x.com/alice/status/1", tmp_path)

    assert [file.path.name for file in files] == ["clip.mp4"]


def test_download_rejects_empty_output(tmp_path):
    downloader = MediaDownloader(
        extractor=FakeExtractor([]), max_file_size_bytes=45 * MIB
    )

    with pytest.raises(NoMediaError, match="no downloadable media"):
        downloader.download("https://x.com/alice/status/1", tmp_path)


def test_extractor_reports_text_only_posts_as_no_media(monkeypatch, tmp_path):
    class FailingYoutubeDL:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            raise yt_dlp.utils.DownloadError("There is no video in this post")

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FailingYoutubeDL)

    with pytest.raises(NoMediaError):
        YtDlpExtractor(
            youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB
        ).extract("https://x.com/alice/status/1", tmp_path)


def test_extractor_keeps_private_media_as_a_generic_download_error(
    monkeypatch, tmp_path
):
    class FailingYoutubeDL:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            raise yt_dlp.utils.DownloadError("Sign in to confirm you're not a bot")

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FailingYoutubeDL)

    with pytest.raises(DownloadError) as error:
        YtDlpExtractor(
            youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB
        ).extract("https://x.com/alice/status/1", tmp_path)

    assert not isinstance(error.value, NoMediaError)


def test_extractor_treats_duration_filtered_youtube_media_as_a_download_error(
    monkeypatch, tmp_path
):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            options["match_filter"](
                {"webpage_url": url, "duration": 601}, incomplete=False
            )

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    with pytest.raises(DownloadError) as error:
        YtDlpExtractor(
            youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB
        ).extract("https://youtube.com/watch?v=example", tmp_path)

    assert not isinstance(error.value, NoMediaError)
    assert "duration" in str(error.value)


def test_download_rejects_file_outside_temporary_directory(tmp_path):
    outside_file = tmp_path.parent / "outside.mp4"
    outside_file.write_bytes(b"x")

    class UnsafeExtractor:
        def extract(self, url: str, output_directory: Path):
            return [outside_file]

    downloader = MediaDownloader(
        extractor=UnsafeExtractor(), max_file_size_bytes=45 * MIB
    )

    with pytest.raises(DownloadError, match="temporary directory"):
        downloader.download("https://x.com/alice/status/1", tmp_path)


def test_extractor_keeps_all_items_when_a_url_has_multiple_media(monkeypatch, tmp_path):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        "https://instagram.com/p/example", tmp_path
    )

    assert options.get("noplaylist") is not True


def test_extractor_ignores_missing_formats_inside_instagram_carousels(
    monkeypatch, tmp_path
):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        "https://instagram.com/p/example", tmp_path
    )

    assert options["ignore_no_formats_error"] is True
    assert options["lazy_playlist"] is True


def test_extractor_does_not_expand_youtube_playlists(monkeypatch, tmp_path):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        "https://youtube.com/watch?v=example&list=playlist", tmp_path
    )

    assert options["noplaylist"] is True


def test_extractor_prefers_formats_that_already_fit_the_telegram_limit(
    monkeypatch, tmp_path
):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        "https://instagram.com/p/example", tmp_path
    )

    assert options["format"] == (
        "best[ext=mp4][vcodec!*=?vp9][acodec!=?none][filesize<45M]"
        "/best[ext=mp4][vcodec!*=?vp9][acodec!=?none][filesize_approx<45M]"
        "/best[ext=mp4][acodec!=?none][filesize<45M]"
        "/best[ext=mp4][acodec!=?none][filesize_approx<45M]"
        "/best[ext=mp4][vcodec!*=?vp9][acodec!=?none][height<=?720]"
        "/best[ext=mp4][acodec!=?none][height<=?720]"
        "/best[ext=mp4][vcodec!*=?vp9][acodec!=?none]"
        "/best[ext=mp4][acodec!=?none]"
        "/best"
    )


def test_extractor_rejects_youtube_videos_longer_than_ten_minutes(
    monkeypatch, tmp_path
):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        "https://youtube.com/watch?v=example", tmp_path
    )

    match_filter = options["match_filter"]
    assert (
        match_filter(
            {"webpage_url": "https://youtube.com/watch?v=example", "duration": 601},
            incomplete=False,
        )
        == "YouTube videos longer than 10 minutes are not supported"
    )
    assert (
        match_filter(
            {"webpage_url": "https://youtube.com/watch?v=example", "duration": 600},
            incomplete=False,
        )
        is None
    )
    assert (
        match_filter(
            {"webpage_url": "https://youtube.com/watch?v=example"}, incomplete=False
        )
        == "YouTube videos with an unknown duration are not supported"
    )
    assert (
        match_filter(
            {"webpage_url": "https://instagram.com/p/example"}, incomplete=False
        )
        is None
    )


def test_extractor_uses_the_internal_provider_for_youtube_only(monkeypatch, tmp_path):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    extractor = YtDlpExtractor(
        youtube_pot_provider_url="http://youtube-pot-provider:4416",
        max_file_size_bytes=45 * MIB,
    )
    extractor.extract("https://youtube.com/shorts/example", tmp_path)

    assert options["extractor_args"] == {
        "youtube": {"player_client": ["mweb"]},
        "youtubepot-bgutilhttp": {"base_url": ["http://youtube-pot-provider:4416"]},
    }
    assert options["js_runtimes"] == {"node": {}}


def test_extractor_does_not_configure_the_provider_for_other_platforms(
    monkeypatch, tmp_path
):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    extractor = YtDlpExtractor(
        youtube_pot_provider_url="http://youtube-pot-provider:4416",
        max_file_size_bytes=45 * MIB,
    )
    extractor.extract("https://instagram.com/p/example", tmp_path)

    assert "extractor_args" not in options


@pytest.mark.parametrize(
    ("url", "impersonate"),
    [
        ("https://x.com/alice/status/1", ImpersonateTarget.from_str("chrome")),
        ("https://twitter.com/alice/status/1", ImpersonateTarget.from_str("chrome")),
        ("https://instagram.com/p/example", None),
        ("https://youtube.com/shorts/example", None),
    ],
)
def test_extractor_uses_chrome_impersonation_only_for_x(
    monkeypatch, tmp_path, url, impersonate
):
    options = {}

    class FakeYoutubeDL:
        def __init__(self, settings):
            options.update(settings)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            return None

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        url, tmp_path
    )

    assert options.get("impersonate") == impersonate


def test_extractor_retries_instagram_share_links_with_the_canonical_url(
    monkeypatch, tmp_path
):
    requested_urls = []

    class FakeYoutubeDL:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            requested_urls.append(url)
            if url.endswith("/share/KfTad7tQC"):
                raise yt_dlp.utils.DownloadError("Unsupported URL")

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    YtDlpExtractor(youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB).extract(
        "https://www.instagram.com/share/KfTad7tQC", tmp_path
    )

    assert requested_urls == [
        "https://www.instagram.com/share/KfTad7tQC",
        "https://www.instagram.com/p/KfTad7tQC/",
    ]


def test_extractor_does_not_retry_instagram_share_links_without_media(
    monkeypatch, tmp_path
):
    requested_urls = []

    class FakeYoutubeDL:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            requested_urls.append(url)
            raise yt_dlp.utils.DownloadError("There is no video in this post")

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    with pytest.raises(NoMediaError):
        YtDlpExtractor(
            youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB
        ).extract("https://www.instagram.com/share/KfTad7tQC", tmp_path)

    assert requested_urls == ["https://www.instagram.com/share/KfTad7tQC"]


def test_extractor_does_not_retry_non_share_urls(monkeypatch, tmp_path):
    requested_urls = []

    class FakeYoutubeDL:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            requested_urls.append(url)
            raise yt_dlp.utils.DownloadError("Sign in to confirm you're not a bot")

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    with pytest.raises(DownloadError):
        YtDlpExtractor(
            youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB
        ).extract("https://instagram.com/p/example", tmp_path)

    assert requested_urls == ["https://instagram.com/p/example"]


def test_extractor_reports_failure_when_the_canonical_retry_also_fails(
    monkeypatch, tmp_path
):
    requested_urls = []

    class FakeYoutubeDL:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return None

        def extract_info(self, url, download):
            requested_urls.append(url)
            raise yt_dlp.utils.DownloadError("Unsupported URL")

    monkeypatch.setattr("media_downloads.downloader.yt_dlp.YoutubeDL", FakeYoutubeDL)

    with pytest.raises(DownloadError):
        YtDlpExtractor(
            youtube_pot_provider_url=None, max_file_size_bytes=45 * MIB
        ).extract("https://www.instagram.com/share/reel/example", tmp_path)

    assert requested_urls == [
        "https://www.instagram.com/share/reel/example",
        "https://www.instagram.com/reel/example/",
    ]
