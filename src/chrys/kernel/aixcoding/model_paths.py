# ruff: noqa: RUF001
# (Chinese log messages keep full-width punctuation by design,
#  aixcoding/docs/batches/model-profile-scope-dir/design.md)
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Model profile directory resolution by deployment scope.

AIxCoding desktop passes a scope hint through ``AIXCODING_MODEL_PROFILES_SCOPE``
instead of an absolute path, so the path rules stay owned by iCode.  This
module is the single source of truth for that mapping; all model directory
consumers (registry read, serializer write, catalog read/sync) delegate here so
profiles and the catalog state file always share one directory.

Reads and writes are resolved separately:

* :func:`read_model_profiles_dir` — unset / ``icoding`` -> ``models``;
  ``aixcodingDesktop`` -> ``aixcodingDesktopModels``; an unknown scope warns
  and falls back to ``models`` (read-only, so old data stays visible).
* :func:`write_model_profiles_dir` — same mapping for known scopes; an unknown
  scope warns and raises :class:`ModelProfileScopeError` instead of writing
  into the shared ``models`` directory.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

SCOPE_ENV = "AIXCODING_MODEL_PROFILES_SCOPE"
"""Scope-hint variable.  Distinct from ``CHRYS_MODEL_PROFILE`` (selected profile id)."""

_DEFAULT_SCOPE = "icoding"
_DESKTOP_SCOPE = "aixcodingDesktop"

_DIR_BY_SCOPE = {
    _DEFAULT_SCOPE: "models",
    _DESKTOP_SCOPE: "aixcodingDesktopModels",
}
"""Scope value -> directory name under ``config_dir`` — cross-repo contract with desktop."""

_FALLBACK_DIR = _DIR_BY_SCOPE[_DEFAULT_SCOPE]

# AIxCoding logging (batches/model-profile-scope-dir): a bad scope value is
# user-actionable, so the Chinese message double-writes onto the aixcoding tree
# — main volume for the user, detail volume for developers (§9 / ADR-0017).
# No explicit stderr print: stdlib logging's lastResort handler already emits
# WARNINGs before the sinks are wired, avoiding a new R13 print exemption.
_log = logging.getLogger("aixcoding.models")
_detail_log = logging.getLogger("aixcoding.detail.models")
_DETAIL_LEVEL = 5  # mirrors config/loader.py and diagnostics.logging_support


class ModelProfileScopeError(RuntimeError):
    """An explicit non-default scope cannot be used for a write or catalog sync."""


_warned_scopes: set[str] = set()
"""Invalid scope values already warned about this process — avoids log spam
when the helper is called on every profile read/write within one request."""


def _warn(message: str) -> None:
    _log.warning("%s", message)
    _detail_log.log(_DETAIL_LEVEL, "%s", message)


def _scope_dirname() -> str | None:
    """Return the directory name for the current scope, or ``None`` if unknown.

    Unknown scopes warn once per process; callers decide whether that means a
    read-only fallback (reads) or a refusal (writes / catalog sync).
    """
    scope = os.environ.get(SCOPE_ENV)
    if scope is None:
        return _FALLBACK_DIR
    dirname = _DIR_BY_SCOPE.get(scope)
    if dirname is not None:
        return dirname
    if scope not in _warned_scopes:
        _warned_scopes.add(scope)
        _warn(
            f"模型配置作用域 {scope!r} 未识别，已回退默认目录 "
            f"{_FALLBACK_DIR}（合法值：{_DEFAULT_SCOPE} / {_DESKTOP_SCOPE}）。"
        )
    return None


def read_model_profiles_dir() -> Path:
    """Return the model profiles directory used for reads.

    Unknown scopes fall back to ``<config_dir>/models`` so old profiles stay
    visible; writes never go through this function.
    """
    from chrys.foundation.platform import get_platform

    dirname = _scope_dirname() or _FALLBACK_DIR
    return get_platform().config_dir / dirname


def write_model_profiles_dir() -> Path:
    """Return the model profiles directory used for writes, deletes and sync.

    Raises:
        ModelProfileScopeError: when the configured scope value is unknown;
            callers must not fall back to the shared ``models`` directory.
    """
    from chrys.foundation.platform import get_platform

    dirname = _scope_dirname()
    if dirname is None:
        scope = os.environ.get(SCOPE_ENV)
        raise ModelProfileScopeError(
            f"模型配置作用域 {scope!r} 未识别，已拒绝写入或同步模型目录，避免污染共享 "
            f"{_FALLBACK_DIR} 目录（合法值：{_DEFAULT_SCOPE} / {_DESKTOP_SCOPE}）。"
        )
    return get_platform().config_dir / dirname
