import pytest

from app.config import Settings


def test_allowed_origins_accepts_comma_separated_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "ALLOWED_ORIGINS",
        "https://2030.co.zw,https://www.2030.co.zw",
    )

    settings = Settings(_env_file=None)

    assert settings.ALLOWED_ORIGINS == [
        "https://2030.co.zw",
        "https://www.2030.co.zw",
    ]


def test_allowed_origins_accepts_json_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "ALLOWED_ORIGINS",
        '["https://2030.co.zw","https://www.2030.co.zw"]',
    )

    settings = Settings(_env_file=None)

    assert settings.ALLOWED_ORIGINS == [
        "https://2030.co.zw",
        "https://www.2030.co.zw",
    ]


def test_production_requires_firestore_credentials() -> None:
    with pytest.raises(ValueError, match="Firebase service-account credential"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET="a-strong-test-secret",
            FIREBASE_PROJECT_ID="famdrive-2030",
        )
