# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Model-profile scope contract shared by the resolver and upstream fallback hooks.

Kept stdlib-only so the two upstream hooks can still decide the safe default
fallback when ``model_paths`` itself fails to import: the default scope
(``AIXCODING_MODEL_PROFILES_SCOPE`` unset or ``icoding``) degrades to
``<config_dir>/models``; an explicit non-default scope returns ``None`` and
must fail closed.  The scope-to-directory mapping lives here as the single
source of truth consumed by :mod:`chrys.kernel.aixcoding.model_paths`.
"""

from __future__ import annotations

import os
from pathlib import Path

SCOPE_ENV = "AIXCODING_MODEL_PROFILES_SCOPE"
"""Scope-hint variable.  Distinct from ``CHRYS_MODEL_PROFILE`` (selected profile id)."""

DEFAULT_SCOPE = "icoding"
DESKTOP_SCOPE = "aixcodingDesktop"

DIR_BY_SCOPE = {
    DEFAULT_SCOPE: "models",
    DESKTOP_SCOPE: "aixcodingDesktopModels",
}
"""Scope value -> directory name under ``config_dir`` — cross-repo contract with desktop."""

FALLBACK_DIR = DIR_BY_SCOPE[DEFAULT_SCOPE]


def default_fallback_dir() -> Path | None:
    """Return the safe degraded directory for the default scope, else ``None``.

    The two upstream hooks and the catalog consumer call this when the
    resolver fails: default scope degrades to ``<config_dir>/models`` (the
    directory it would use anyway), while an explicit non-default scope gets
    ``None`` and raises instead of silently touching shared storage.
    """
    if os.environ.get(SCOPE_ENV) not in (None, DEFAULT_SCOPE):
        return None
    from chrys.foundation.platform import get_platform

    return get_platform().config_dir / FALLBACK_DIR
