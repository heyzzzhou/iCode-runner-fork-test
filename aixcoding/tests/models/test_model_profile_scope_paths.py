# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Model profile scope paths — behaviour anchors for the directory isolation.

Anchors (DEVELOPMENT.md §5): ``get_platform().config_dir`` is never mocked out;
every directory assertion goes through the real platform singleton redirected
with ``dataclasses.replace`` into a temp sandbox, so a change in how the
upstream resolves ``config_dir`` would make these tests fail.  Only the scope
env var is injected (monkeypatch), and only for the scope under test.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from chrys.foundation.platform import __name__ as _PLATFORM_MODULE_NAME
from chrys.foundation.platform import get_platform
from chrys.service.aixcoding.models import catalog as catalog_module
from chrys.service.aixcoding.models import paths as paths_module


@pytest.fixture
def pinned_config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the real platform singleton at a temp config dir, never mock it out."""
    import importlib

    platform_module = importlib.import_module(_PLATFORM_MODULE_NAME)
    pinned = tmp_path / "platform-config"
    fake = dataclasses.replace(get_platform(), config_dir=pinned)
    monkeypatch.setattr(platform_module, "detect_platform", lambda: fake)
    get_platform.cache_clear()
    monkeypatch.delenv(paths_module.SCOPE_ENV, raising=False)
    # Warning de-duplication is process-level state; reset it so each case is
    # independent and a prior case's warning cannot suppress the one under test.
    monkeypatch.setattr(paths_module, "_warned_scopes", set())
    try:
        yield pinned  # type: ignore[misc]
    finally:
        get_platform.cache_clear()


def _set_scope(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv(paths_module.SCOPE_ENV, raising=False)
    else:
        monkeypatch.setenv(paths_module.SCOPE_ENV, value)


# --- AC1 / AC2: the three scope values ---------------------------------------


def test_scope_desktop_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, "aixcodingDesktop")
    assert paths_module.model_profiles_dir() == pinned_config_dir / "aixcodingDesktopModels"


def test_scope_unset_defaults_to_models(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, None)
    assert paths_module.model_profiles_dir() == pinned_config_dir / "models"


def test_scope_icoding_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, "icoding")
    assert paths_module.model_profiles_dir() == pinned_config_dir / "models"


# --- AC3: unknown value warns and falls back, never fail-closed ---------------


def test_unknown_scope_warns_and_falls_back(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import logging

    _set_scope(monkeypatch, "aicode")
    with caplog.at_level(logging.DEBUG), caplog.at_level(5, logger="aixcoding.detail.models"):
        resolved = paths_module.model_profiles_dir()
        # Same bad value on repeated calls (read + write + sync in one request)
        # must not re-warn.
        assert paths_module.model_profiles_dir() == resolved
        assert paths_module.model_profiles_dir() == resolved
    assert resolved == pinned_config_dir / "models"
    main_messages = [r.message for r in caplog.records if r.name == "aixcoding.models"]
    detail_messages = [r.message for r in caplog.records if r.name == "aixcoding.detail.models"]
    assert any("aicode" in m and "未识别" in m for m in main_messages)
    # §9: user-actionable config errors double-write onto both volumes.
    assert any("aicode" in m and "未识别" in m for m in detail_messages)
    # T4: repeated calls in one request must not flood the log with the same warning.
    assert len([m for m in main_messages if "aicode" in m and "未识别" in m]) == 1


def test_unknown_scope_no_exception(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for bad in ("", "AICODINGDESKTOP", "aixcoding", " icoding "):
        _set_scope(monkeypatch, bad)
        assert paths_module.model_profiles_dir() == pinned_config_dir / "models"


# --- AC4: all consumers share one directory ----------------------------------


def test_all_consumers_share_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    _set_scope(monkeypatch, "aixcodingDesktop")
    expected = pinned_config_dir / "aixcodingDesktopModels"
    assert registry_module._default_user_dir() == expected
    assert serializer_module._user_profiles_dir() == expected
    assert catalog_module.catalog_directory() == expected


def test_catalog_state_inside_profile_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, "aixcodingDesktop")
    assert catalog_module.catalog_state_path().parent == paths_module.model_profiles_dir()


# --- AC5: upstream hooks fall back when the helper is unavailable -------------


def test_hook_falls_back_on_import_error(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both upstream hooks degrade to the stock directory if the custom
    package cannot be imported — the upstream main flow must never break."""
    import builtins

    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    real_import = builtins.__import__

    def blocking_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "chrys.service.aixcoding.models.paths":
            raise ImportError("simulated: custom package absent")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", blocking_import)
    fallback = pinned_config_dir / "models"
    assert registry_module._default_user_dir() == fallback
    assert serializer_module._user_profiles_dir() == fallback


def test_upstream_hook_falls_back_when_helper_fails(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Same degradation when the helper itself throws at call time — both hooks."""
    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    def boom() -> Path:
        raise RuntimeError("simulated helper failure")

    monkeypatch.setattr(paths_module, "model_profiles_dir", boom, raising=False)
    # The hooks import the function fresh each call from the module object,
    # so patching the module attribute is what both of them will pick up.
    assert registry_module._default_user_dir() == pinned_config_dir / "models"
    assert serializer_module._user_profiles_dir() == pinned_config_dir / "models"


# --- AC6: isolation — no other capability's directory moves -------------------


def test_other_capability_dirs_unchanged(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The blocker-level assertion: flipping the scope moves ONLY the three
    model consumers.  session / agent / skill / settings / trajectory / the
    config root itself must resolve byte-for-byte the same as unset."""
    from chrys.foundation.config import settings as settings_module
    from chrys.foundation.config import user_settings as user_settings_module
    from chrys.service.aixcoding import skill_paths as skill_paths_module
    from chrys.service.profiles.agents import registry as agent_registry_module
    from chrys.service.profiles.agents import serializer as agent_serializer_module

    def snapshot() -> dict[str, Path]:
        return {
            "session_root": settings_module.default_session_root_dir(),
            "sessions": settings_module.default_sessions_dir(),
            "agent_dir": agent_registry_module._default_user_dir(),
            "agent_write_dir": agent_serializer_module._user_profiles_dir(),
            "skill_root": skill_paths_module.user_aixcoding_dir(),
            "settings": user_settings_module.user_settings_path(),
            "config_dir": get_platform().config_dir,
        }

    _set_scope(monkeypatch, None)
    before = snapshot()
    _set_scope(monkeypatch, "aixcodingDesktop")
    after = snapshot()
    assert after == before
    # Sanity: the model directory really did move, so the assertion is not vacuous.
    assert paths_module.model_profiles_dir() == pinned_config_dir / "aixcodingDesktopModels"
