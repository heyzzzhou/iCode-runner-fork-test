# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Model profile directory resolution by deployment scope.

AIxCoding desktop passes a scope hint through ``CHRYS_MODEL_PROFILES_SCOPE``
instead of an absolute path, so the path rules stay owned by iCode.  This
module is the single source of truth for that mapping; all three model
directory consumers (registry read, serializer write, catalog sync) delegate
here so profiles and the catalog state file always share one directory.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

SCOPE_ENV = "CHRYS_MODEL_PROFILES_SCOPE"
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


_warned_scopes: set[str] = set()
"""Invalid scope values already warned about this process — avoids log spam
when the helper is called on every profile read/write within one request."""


def _warn(message: str) -> None:
    _log.warning("%s", message)
    _detail_log.log(_DETAIL_LEVEL, "%s", message)


def model_profiles_dir() -> Path:
    """Return the model profiles directory for the current scope.

    ``CHRYS_MODEL_PROFILES_SCOPE`` carries a scope value (never a path): unset
    or ``icoding`` -> ``<config_dir>/models``; ``aixcodingDesktop`` ->
    ``<config_dir>/aixcodingDesktopModels``.  An unknown value warns and falls
    back to ``icoding`` — never fail-closed, so a desktop-side upgrade cannot
    turn into a startup failure on an iCode that does not know the value yet.
    """
    from chrys.foundation.platform import get_platform

    scope = os.environ.get(SCOPE_ENV)
    if scope is None:
        dirname = _FALLBACK_DIR
    else:
        dirname = _DIR_BY_SCOPE.get(scope)
        if dirname is None:
            if scope not in _warned_scopes:
                _warned_scopes.add(scope)
                _warn(
                    f"模型配置作用域 {scope!r} 未识别，已回退默认目录 "
                    f"{_FALLBACK_DIR}（合法值：{_DEFAULT_SCOPE} / {_DESKTOP_SCOPE}）。"
                )
            dirname = _FALLBACK_DIR
    return get_platform().config_dir / dirname
