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
import json
from pathlib import Path

import pytest

from chrys.foundation.platform import __name__ as _PLATFORM_MODULE_NAME
from chrys.foundation.platform import get_platform
from chrys.kernel.aixcoding import model_paths as paths_module
from chrys.kernel.aixcoding import model_scope as scope_module
from chrys.service.aixcoding.models import catalog as catalog_module
from chrys.service.profiles.models.schema import ModelProfile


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


def _dir_snapshot(directory: Path) -> dict[str, bytes]:
    if not directory.is_dir():
        return {}
    return {path.name: path.read_bytes() for path in sorted(directory.iterdir()) if path.is_file()}


def _profile(profile_id: str) -> ModelProfile:
    return ModelProfile(id=profile_id, name=profile_id, provider="openai", model_id=f"{profile_id}-m")


# --- AC1 / AC2: the three scope values ---------------------------------------


def test_scope_env_name() -> None:
    assert paths_module.SCOPE_ENV == "AIXCODING_MODEL_PROFILES_SCOPE"
    assert scope_module.SCOPE_ENV == paths_module.SCOPE_ENV


def test_default_fallback_dir_only_for_default_scope(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fallback = pinned_config_dir / "models"
    for scope in (None, "icoding"):
        _set_scope(monkeypatch, scope)
        assert scope_module.default_fallback_dir() == fallback
    for scope in ("aixcodingDesktop", "aicode"):
        _set_scope(monkeypatch, scope)
        assert scope_module.default_fallback_dir() is None


def test_scope_desktop_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, "aixcodingDesktop")
    expected = pinned_config_dir / "aixcodingDesktopModels"
    assert paths_module.read_model_profiles_dir() == expected
    assert paths_module.write_model_profiles_dir() == expected


def test_scope_unset_defaults_to_models(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, None)
    expected = pinned_config_dir / "models"
    assert paths_module.read_model_profiles_dir() == expected
    assert paths_module.write_model_profiles_dir() == expected


def test_scope_icoding_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, "icoding")
    expected = pinned_config_dir / "models"
    assert paths_module.read_model_profiles_dir() == expected
    assert paths_module.write_model_profiles_dir() == expected


# --- AC3: unknown value warns; reads fall back, writes are refused ------------


def test_unknown_scope_warns_and_falls_back_on_read(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import logging

    _set_scope(monkeypatch, "aicode")
    with caplog.at_level(logging.DEBUG), caplog.at_level(5, logger="aixcoding.detail.models"):
        resolved = paths_module.read_model_profiles_dir()
        # Same bad value on repeated calls (read + write + sync in one request)
        # must not re-warn.
        assert paths_module.read_model_profiles_dir() == resolved
        assert paths_module.read_model_profiles_dir() == resolved
    assert resolved == pinned_config_dir / "models"
    main_messages = [r.message for r in caplog.records if r.name == "aixcoding.models"]
    detail_messages = [r.message for r in caplog.records if r.name == "aixcoding.detail.models"]
    assert any("aicode" in m and "未识别" in m for m in main_messages)
    # §9: user-actionable config errors double-write onto both volumes.
    assert any("aicode" in m and "未识别" in m for m in detail_messages)
    # T4: repeated calls in one request must not flood the log with the same warning.
    assert len([m for m in main_messages if "aicode" in m and "未识别" in m]) == 1


def test_unknown_scope_no_exception_on_read(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for bad in ("", "AICODINGDESKTOP", "aixcoding", " icoding "):
        _set_scope(monkeypatch, bad)
        assert paths_module.read_model_profiles_dir() == pinned_config_dir / "models"
        with pytest.raises(paths_module.ModelProfileScopeError):
            paths_module.write_model_profiles_dir()


def test_unknown_scope_write_refused_and_shared_dir_untouched(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fault-injection contract: unknown scope must never create, overwrite
    or delete anything in the shared ``models`` directory."""
    from chrys.service.profiles.models import serializer as serializer_module

    shared = pinned_config_dir / "models"
    shared.mkdir(parents=True)
    (shared / "existing.yaml").write_text("user-profile: keep", encoding="utf-8")
    before = _dir_snapshot(shared)

    _set_scope(monkeypatch, "aicode")
    with pytest.raises(paths_module.ModelProfileScopeError):
        serializer_module._user_profiles_dir()
    with pytest.raises(paths_module.ModelProfileScopeError):
        serializer_module.save_profile(_profile("new-id"))
    with pytest.raises(paths_module.ModelProfileScopeError):
        serializer_module.delete_profile("existing")
    with pytest.raises(catalog_module.ModelCatalogError):
        catalog_module.catalog_write_directory()
    with pytest.raises(catalog_module.ModelCatalogError):
        catalog_module.apply_catalog(catalog_module.ModelCatalog(items=(_profile("server-1"),), version="v1"))
    with pytest.raises(catalog_module.ModelCatalogError):
        catalog_module.write_catalog_state(
            catalog_module.CatalogState(version="v1", source="remote", profile_ids=("server-1",))
        )

    assert _dir_snapshot(shared) == before
    assert not (shared / "new-id.yaml").exists()
    assert not (shared / "server-1.yaml").exists()
    assert not (shared / catalog_module.STATE_FILENAME).exists()


# --- AC4: all consumers share one directory ----------------------------------


def test_all_consumers_share_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    _set_scope(monkeypatch, "aixcodingDesktop")
    expected = pinned_config_dir / "aixcodingDesktopModels"
    assert registry_module._default_user_dir() == expected
    assert serializer_module._user_profiles_dir() == expected
    assert catalog_module.catalog_directory() == expected
    assert catalog_module.catalog_write_directory() == expected


def test_catalog_state_inside_profile_dir(pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_scope(monkeypatch, "aixcodingDesktop")
    expected = pinned_config_dir / "aixcodingDesktopModels"
    assert catalog_module.catalog_state_path().parent == expected
    catalog_module.write_catalog_state(
        catalog_module.CatalogState(version="v1", source="remote", profile_ids=("server-1",))
    )
    assert (expected / catalog_module.STATE_FILENAME).is_file()
    assert not (pinned_config_dir / "models").exists()


# --- AC5: upstream hooks degrade only for the default scope -------------------


def test_hook_falls_back_on_import_error_for_default_scope(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both upstream hooks degrade to the stock directory for the default scope
    when the custom package cannot be imported."""
    import builtins

    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    real_import = builtins.__import__

    def blocking_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "chrys.kernel.aixcoding.model_paths":
            raise ImportError("simulated: custom package absent")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", blocking_import)
    fallback = pinned_config_dir / "models"
    for scope in (None, "icoding"):
        _set_scope(monkeypatch, scope)
        assert registry_module._default_user_dir() == fallback
        assert serializer_module._user_profiles_dir() == fallback


def test_hook_does_not_fall_back_on_import_error_for_desktop_scope(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An explicit non-default scope must fail instead of silently using the
    shared ``models`` directory when the helper is unavailable."""
    import builtins

    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    shared = pinned_config_dir / "models"
    shared.mkdir(parents=True)
    (shared / "existing.yaml").write_text("user-profile: keep", encoding="utf-8")
    before = _dir_snapshot(shared)

    real_import = builtins.__import__

    def blocking_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "chrys.kernel.aixcoding.model_paths":
            raise ImportError("simulated: custom package absent")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", blocking_import)
    _set_scope(monkeypatch, "aixcodingDesktop")
    with pytest.raises(ImportError):
        registry_module._default_user_dir()
    with pytest.raises(ImportError):
        serializer_module._user_profiles_dir()
    with pytest.raises(ImportError):
        serializer_module.save_profile(_profile("new-id"))
    assert _dir_snapshot(shared) == before


def test_upstream_hook_falls_back_when_helper_fails_for_default_scope(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Same degradation when the helper itself throws — default scope only."""
    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    def boom(*_args: object) -> Path:
        raise RuntimeError("simulated helper failure")

    monkeypatch.setattr(paths_module, "read_model_profiles_dir", boom)
    monkeypatch.setattr(paths_module, "write_model_profiles_dir", boom)
    _set_scope(monkeypatch, None)
    assert registry_module._default_user_dir() == pinned_config_dir / "models"
    assert serializer_module._user_profiles_dir() == pinned_config_dir / "models"


def test_upstream_hook_raises_when_helper_fails_for_desktop_scope(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from chrys.service.profiles.models import registry as registry_module
    from chrys.service.profiles.models import serializer as serializer_module

    def boom(*_args: object) -> Path:
        raise RuntimeError("simulated helper failure")

    monkeypatch.setattr(paths_module, "read_model_profiles_dir", boom)
    monkeypatch.setattr(paths_module, "write_model_profiles_dir", boom)
    _set_scope(monkeypatch, "aixcodingDesktop")
    with pytest.raises(RuntimeError):
        registry_module._default_user_dir()
    with pytest.raises(RuntimeError):
        serializer_module._user_profiles_dir()
    with pytest.raises(RuntimeError):
        serializer_module.save_profile(_profile("new-id"))
    assert not (pinned_config_dir / "models").exists()


def test_catalog_consumer_fallback_matches_upstream_hooks(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Problem E: catalog read/write consumers use the same fallback boundary as
    the two upstream hooks (default scope degrades, explicit desktop fails)."""

    def boom(*_args: object) -> Path:
        raise RuntimeError("simulated helper failure")

    monkeypatch.setattr(paths_module, "read_model_profiles_dir", boom)
    monkeypatch.setattr(paths_module, "write_model_profiles_dir", boom)
    fallback = pinned_config_dir / "models"
    _set_scope(monkeypatch, None)
    assert catalog_module.catalog_directory() == fallback
    assert catalog_module.catalog_write_directory() == fallback
    _set_scope(monkeypatch, "aixcodingDesktop")
    with pytest.raises(RuntimeError):
        catalog_module.catalog_directory()
    with pytest.raises(catalog_module.ModelCatalogError):
        catalog_module.catalog_write_directory()


def test_apply_catalog_import_failure_degrades_only_for_default_scope(
    pinned_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real apply_catalog entry must fall back for the default scope when the
    helper module cannot be imported, and fail closed (ModelCatalogError) for an
    explicit non-default / unknown scope without touching the shared models dir."""
    import builtins

    real_import = builtins.__import__

    def blocking_import(name: str, *args: object, **kwargs: object) -> object:
        fromlist = args[2] if len(args) > 2 else kwargs.get("fromlist", ())
        if name == "chrys.kernel.aixcoding.model_paths" or (
            name == "chrys.kernel.aixcoding" and "model_paths" in (fromlist or ())
        ):
            raise ImportError("simulated: helper missing")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", blocking_import)
    fallback = pinned_config_dir / "models"
    _set_scope(monkeypatch, None)
    result = catalog_module.apply_catalog(catalog_module.ModelCatalog(items=(_profile("server-1"),), version="v1"))
    assert result.profile_ids == ("server-1",)
    assert (fallback / "server-1.yaml").is_file()
    assert (fallback / catalog_module.STATE_FILENAME).is_file()

    before = _dir_snapshot(fallback)
    for scope in ("aixcodingDesktop", "aicode"):
        _set_scope(monkeypatch, scope)
        with pytest.raises(catalog_module.ModelCatalogError):
            catalog_module.apply_catalog(catalog_module.ModelCatalog(items=(_profile("server-2"),), version="v2"))
        assert _dir_snapshot(fallback) == before
        assert not (pinned_config_dir / "aixcodingDesktopModels").exists()


def test_apply_catalog_reads_previous_state_from_write_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """apply_catalog must resolve previous state against its write-side directory,
    never against a divergent read-side directory."""
    read_dir = tmp_path / "read-models"
    write_dir = tmp_path / "write-models"
    read_dir.mkdir()
    write_dir.mkdir()
    (read_dir / catalog_module.STATE_FILENAME).write_text(
        json.dumps({"version": "old", "source": "remote", "profile_ids": ["read-old"], "default_profile_id": ""}),
        encoding="utf-8",
    )
    (write_dir / catalog_module.STATE_FILENAME).write_text(
        json.dumps({"version": "old", "source": "remote", "profile_ids": ["write-old"], "default_profile_id": ""}),
        encoding="utf-8",
    )
    monkeypatch.setattr(catalog_module, "catalog_directory", lambda: read_dir)
    monkeypatch.setattr(catalog_module, "catalog_write_directory", lambda: write_dir)

    result = catalog_module.apply_catalog(catalog_module.ModelCatalog(items=(_profile("new-1"),), version="v1"))

    assert result.previous_profile_ids == ("write-old",)
    write_state = json.loads((write_dir / catalog_module.STATE_FILENAME).read_text(encoding="utf-8"))
    assert write_state["profile_ids"] == ["new-1"]
    read_state = json.loads((read_dir / catalog_module.STATE_FILENAME).read_text(encoding="utf-8"))
    assert read_state["profile_ids"] == ["read-old"]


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
    assert paths_module.read_model_profiles_dir() == pinned_config_dir / "aixcodingDesktopModels"
