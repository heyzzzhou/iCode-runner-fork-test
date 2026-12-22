# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Dialog tests: required fields, hints, the engagement bar, submit states and dismissal.

Follows the upstream dialog-test shape (``test_session_title_dialog.py``): push
the dialog onto a bare app after entering ``run_test`` and drive it with the
pilot. The default 80x24 test terminal doubles as the "it fits a small
terminal" check.

Design: aixcoding/docs/batches/user-evaluation/design.md §弹窗
"""

from __future__ import annotations

import asyncio
import dataclasses
import re
from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path

import pytest
from textual.app import App
from textual.color import Color
from textual.widgets import Button, Input, Static, TextArea

import chrys.app.aixcoding.tui.evaluation.dialog as dialog_module
from chrys.app.aixcoding.tui.evaluation.dialog import DialogResult, EvaluationDialog
from chrys.app.tui.app import ChrysApp
from chrys.foundation import platform as platform_module
from chrys.foundation.config.settings import Settings
from chrys.foundation.events.bus import EventBus
from chrys.foundation.models.execution import ExecutionSnapshot
from chrys.foundation.platform import get_platform
from chrys.service.aixcoding.evaluation.client import COMMENT_MAX_LENGTH, EvaluationAnswers, SubmitOutcome
from chrys.service.approval.policy import ApprovalMode
from chrys.service.state.store import JsonFileStateStore

_FAILURE_TEXT = "提交失败，请稍后重试"
_SUCCESS_TEXT = "提交成功，感谢您的反馈！"
#: The bundled product themes, plus one generic light and one generic dark theme.
THEMES_SAMPLED = frozenset({"textual-light", "textual-dark"})

_Submit = Callable[[EvaluationAnswers], Awaitable[SubmitOutcome]]


class _Harness(App[None]):
    """A bare app the dialog can be pushed onto."""

    CSS = "Screen { align: center middle; }"


async def _ok(_answers: EvaluationAnswers) -> SubmitOutcome:
    await asyncio.sleep(0)
    return SubmitOutcome.SUCCESS


def _text(widget: Static) -> str:
    """The plain text a Static currently shows."""
    content = widget.content
    return content if isinstance(content, str) else content.plain


async def _open(app: App[None], submit: _Submit | None = None) -> tuple[EvaluationDialog, list[DialogResult]]:
    results: list[DialogResult] = []
    dialog = EvaluationDialog(submit or _ok, results.append)
    await app.push_screen(dialog)
    return dialog, results


async def _settle_click_effect(dialog: EvaluationDialog) -> None:
    """Let Textual's button click effect end: a press inside it is ignored (debounce)."""
    duration = dialog.query_one("#eval-submit", Button).active_effect_duration
    await asyncio.sleep(duration + 0.05)


async def _fill_required(pilot, dialog: EvaluationDialog) -> None:
    await pilot.click("#sat-7")
    await pilot.click("#eff-8")
    dialog.query_one("#eval-executing-input", Input).value = "49"  # 执行操作类 is what hv_engagement carries
    await pilot.pause()


async def test_dialog_contains_all_fields() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app)
        await pilot.pause()
        for selector in (
            "#eval-intro",
            "#eval-satisfaction",
            "#eval-efficiency",
            "#eval-executing-input",
            "#eval-reviewing-input",
            "#eval-comment",
            "#eval-required-hint",
            "#eval-counter",
            "#eval-dont-remind",
            "#eval-submit",
            "#eval-close",
        ):
            assert len(dialog.query(selector)) == 1, f"{selector} must exist"
        assert len(dialog.query("#eval-satisfaction Button")) == 10
        assert len(dialog.query("#eval-efficiency Button")) == 10
        assert dialog.query_one("#eval-submit", Button).disabled is False


async def test_dialog_fits_a_small_terminal() -> None:
    app = _Harness()
    async with app.run_test(size=(80, 24)) as pilot:
        dialog, _ = await _open(app)
        await pilot.pause()
        container = dialog.query_one("#eval-container")
        assert container.outer_size.height <= 24
        assert container.outer_size.width <= 80
        for selector in ("#eval-submit", "#eval-close", "#eval-comment"):
            region = dialog.query_one(selector).region
            assert region.bottom <= 24 and region.right <= 80, f"{selector} is clipped"


@pytest.mark.parametrize(
    ("button", "hint_id", "expected"),
    [
        ("#sat-1", "#sat-hint", "很不满意"),
        ("#sat-4", "#sat-hint", "不太满意"),
        ("#sat-6", "#sat-hint", "感觉一般"),
        ("#sat-8", "#sat-hint", "比较满意"),
        ("#sat-10", "#sat-hint", "非常满意"),
        ("#eff-2", "#eff-hint", "提升很小"),
        ("#eff-5", "#eff-hint", "一般提升"),
        ("#eff-7", "#eff-hint", "明显提升"),
        ("#eff-9", "#eff-hint", "较大提升"),
        ("#eff-10", "#eff-hint", "显著提升"),
    ],
)
async def test_score_hints_follow_the_spec_table(button: str, hint_id: str, expected: str) -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app)
        await pilot.click(button)
        assert _text(dialog.query_one(hint_id, Static)) == expected


async def test_only_one_score_per_row_is_selected() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app)
        await pilot.click("#sat-3")
        await pilot.click("#sat-9")
        assert dialog._satisfaction == 9
        assert _text(dialog.query_one("#sat-hint", Static)) == "非常满意"


async def test_share_inputs_fill_each_other_to_a_hundred() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app)
        await pilot.pause()
        executing = dialog.query_one("#eval-executing-input", Input)
        reviewing = dialog.query_one("#eval-reviewing-input", Input)
        assert (dialog._engagement, dialog.ready) == (None, False)

        executing.focus()
        await pilot.press("6", "0")
        await pilot.pause()
        assert (executing.value, reviewing.value, dialog._engagement) == ("60", "40", 60)

        reviewing.value = "25"
        await pilot.pause()
        assert (executing.value, reviewing.value, dialog._engagement) == ("75", "25", 75)
        await pilot.click("#sat-5")
        await pilot.click("#eff-5")
        assert dialog.ready is True

        # An emptied input contributes nothing: the other share stands on its own.
        executing.value = ""
        await pilot.pause()
        assert (reviewing.value, dialog._engagement, dialog.ready) == ("25", 75, True)
        reviewing.value = ""
        await pilot.pause()
        assert (dialog._engagement, dialog.ready) == (None, False)


async def test_share_over_a_hundred_is_not_a_value() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app)
        await pilot.pause()
        executing = dialog.query_one("#eval-executing-input", Input)
        reviewing = dialog.query_one("#eval-reviewing-input", Input)
        hint = dialog.query_one("#eval-required-hint", Static)

        executing.value = "120"
        await pilot.pause()
        assert (dialog._engagement, dialog.ready) == (None, False)
        await pilot.click("#sat-5")
        await pilot.click("#eff-5")
        assert dialog.ready is False
        await pilot.click("#eval-submit")
        assert _text(hint) == "工作时间分配需为 0–100 的整数"

        executing.value = "80"
        await pilot.pause()
        assert (reviewing.value, dialog.ready) == ("20", True)
        assert _text(hint) == ""


async def test_submit_validates_when_pressed_and_lists_the_problems() -> None:
    calls: list[EvaluationAnswers] = []

    async def submit(answers: EvaluationAnswers) -> SubmitOutcome:
        calls.append(answers)
        return SubmitOutcome.SUCCESS

    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app, submit)
        await pilot.pause()
        hint = dialog.query_one("#eval-required-hint", Static)
        assert dialog.query_one("#eval-submit", Button).disabled is False
        assert _text(hint) == ""  # nothing is shown before the user asks to submit

        await pilot.click("#eval-submit")
        await pilot.pause()
        assert calls == []
        assert _text(hint) == "必填项未填写：满意度评价、效率提升评价、工作时间分配"
        await pilot.click("#sat-6")
        assert _text(hint) == "必填项未填写：效率提升评价、工作时间分配"
        await _fill_required(pilot, dialog)
        assert _text(hint) == ""

        await _settle_click_effect(dialog)  # a second press inside the click effect is ignored
        await pilot.click("#eval-submit")
        await pilot.pause()
        assert len(calls) == 1


async def test_submitting_blocks_resubmit_and_close(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dialog_module, "_SUCCESS_CLOSE_SECONDS", 0.3)
    app = _Harness()
    gate = asyncio.Event()
    calls: list[EvaluationAnswers] = []

    async def submit(answers: EvaluationAnswers) -> SubmitOutcome:
        calls.append(answers)
        await gate.wait()
        return SubmitOutcome.SUCCESS

    async with app.run_test() as pilot:
        dialog, results = await _open(app, submit)
        await _fill_required(pilot, dialog)
        dialog.query_one("#eval-comment", TextArea).text = "  有帮助  "
        await pilot.click("#eval-submit")
        await pilot.click("#eval-submit")
        await pilot.press("escape")
        await pilot.click("#eval-close")
        await pilot.pause()
        assert len(calls) == 1
        assert app.screen is dialog
        assert dialog.query_one("#eval-submit", Button).label == "提交中…"
        assert _text(dialog.query_one("#eval-status", Static)) == ""  # no success before the request returns
        assert dialog.query_one("#eval-close", Button).disabled is True
        assert dialog.query_one("#eval-comment", TextArea).disabled is True
        assert calls[0] == EvaluationAnswers(7, 8, 49, "  有帮助  ")

        gate.set()
        await pilot.pause()
        assert _text(dialog.query_one("#eval-status", Static)) == _SUCCESS_TEXT
        submit_button = dialog.query_one("#eval-submit", Button)
        assert submit_button.label == "提交评价"  # no longer "提交中…" after the request succeeded
        assert submit_button.disabled is True  # stays disabled until the dialog closes
        await asyncio.sleep(0.5)
        await pilot.pause()
        assert results == [DialogResult(dont_remind=False, submitted=True, unauthorized=False)]
        assert app.screen is not dialog


async def test_failure_keeps_content_for_retry() -> None:
    app = _Harness()
    outcomes = iter([SubmitOutcome.FAILED, SubmitOutcome.SUCCESS])

    async def submit(_answers: EvaluationAnswers) -> SubmitOutcome:
        return next(outcomes)

    async with app.run_test(size=(100, 30)) as pilot:
        dialog, results = await _open(app, submit)
        await _fill_required(pilot, dialog)
        dialog.query_one("#eval-comment", TextArea).text = "保留我"
        await pilot.click("#eval-submit")
        await pilot.pause()
        assert _text(dialog.query_one("#eval-status", Static)) == _FAILURE_TEXT
        assert dialog.query_one("#eval-comment", TextArea).text == "保留我"
        assert (dialog._satisfaction, dialog._efficiency, dialog._engagement) == (7, 8, 49)
        submit_button = dialog.query_one("#eval-submit", Button)
        assert submit_button.disabled is False
        assert submit_button.label == "提交评价"
        assert results == []

        await _settle_click_effect(dialog)
        await pilot.click("#eval-submit")
        await pilot.pause()
        assert dialog._submitted is True


async def test_unauthorized_closes_the_dialog() -> None:
    app = _Harness()
    gate = asyncio.Event()

    async def submit(_answers: EvaluationAnswers) -> SubmitOutcome:
        await gate.wait()
        return SubmitOutcome.UNAUTHORIZED

    async with app.run_test() as pilot:
        dialog, results = await _open(app, submit)
        await _fill_required(pilot, dialog)
        await pilot.click("#eval-submit")
        gate.set()
        await pilot.pause()
        await pilot.pause()
        assert results == [DialogResult(dont_remind=False, submitted=False, unauthorized=True)]
        assert app.screen is not dialog


async def test_close_with_dont_remind_delivers_once() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        _dialog, results = await _open(app)
        await pilot.click("#eval-dont-remind")
        await pilot.click("#eval-close")
        await pilot.pause()
        assert results == [DialogResult(dont_remind=True, submitted=False, unauthorized=False)]


async def test_escape_closes_without_dont_remind() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        _dialog, results = await _open(app)
        await pilot.press("escape")
        await pilot.pause()
        assert results == [DialogResult(dont_remind=False, submitted=False, unauthorized=False)]


async def test_comment_is_capped_at_the_limit() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        dialog, _ = await _open(app)
        area = dialog.query_one("#eval-comment", TextArea)
        area.text = "字" * (COMMENT_MAX_LENGTH + 100)
        await pilot.pause()
        assert len(area.text) == COMMENT_MAX_LENGTH
        assert _text(dialog.query_one("#eval-counter", Static)) == f"{COMMENT_MAX_LENGTH}/{COMMENT_MAX_LENGTH}"


def _contrast(foreground: object, background: object) -> float | None:
    """WCAG contrast ratio between two concrete colours; None for the terminal's own ("auto")."""
    try:
        pair = [color if isinstance(color, Color) else Color.parse(str(color)) for color in (foreground, background)]
    except ValueError, TypeError:
        return None  # "auto 90%", "transparent", ...
    if any(color is None or color.a != 1 or color.ansi is not None for color in pair):
        return None
    foreground, background = pair

    def luminance(color: Color) -> float:
        channels = [value / 255 for value in (color.r, color.g, color.b)]
        linear = [value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class _IdleEngine:
    """Engine double an idle ``ChrysApp`` shell reads: an idle snapshot and a manual approval mode."""

    approval_mode = ApprovalMode.MANUAL
    turn_lifecycle_task: asyncio.Task[None] | None = None
    session_generation = 0

    def execution(self) -> ExecutionSnapshot:
        return ExecutionSnapshot("idle")

    def execution_busy(self) -> bool:
        return False

    async def shutdown(self) -> None:
        return


class _EmptyAgentRegistry:
    """Agent-profile registry double that publishes no profiles."""

    def list_profiles(self) -> list[object]:
        return []

    def load_all(self) -> None:
        return

    def get(self, _name: str) -> None:
        return None

    def resolve_selector(self, _selector: str) -> None:
        return None


def _real_app(state_root: Path) -> ChrysApp:
    """The real ``ChrysApp`` over inert doubles, so the dialog is styled by the app's own theme.

    Mirrors the upstream whole-app factory instead of importing it (ADR-0001: this tree does not
    share a failure domain with ``tests.support``).
    """
    return ChrysApp(
        EventBus(),
        _IdleEngine(),  # type: ignore[arg-type]
        settings=Settings(),
        state_store=JsonFileStateStore(state_root),
        agent_registry=_EmptyAgentRegistry(),  # type: ignore[arg-type]
        gc_freeze_enabled=False,
    )


@pytest.fixture(autouse=True)
def _keep_the_real_config_dir_untouched(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Point ``get_platform()`` at a temp directory while a real ``ChrysApp`` runs here.

    ``ChrysApp`` writes every theme change back to the user's settings file, and that
    write is silent: a test that switches themes on an unguarded real app replaces the
    developer's own saved theme. Upstream isolates this in ``tests/conftest.py``, which
    is not loaded for this tree, so the redirect is repeated here.
    """
    sandbox = tmp_path / "platform-config"
    sandbox.mkdir()
    real = get_platform()
    pinned = dataclasses.replace(
        real,
        config_dir=sandbox,
        data_dir=sandbox,
        aixcoding_dir=sandbox / ".aixcoding",
        app_data_dir=sandbox / "app-data",
    )
    monkeypatch.setattr(platform_module, "detect_platform", lambda: pinned)
    get_platform.cache_clear()
    yield
    # Empty the cache of the pinned entry; the real detection refills it after monkeypatch
    # has put ``detect_platform`` back.
    get_platform.cache_clear()


async def test_scores_render_as_readable_digits_in_every_app_theme(tmp_path: Path) -> None:
    """Regression, checked in the real app and its themes (a bare test app hides both bugs):
    a 1-high button shows its border only, and the app's flat-default ink is black on the dark
    surface in the bundled "chrys" themes. Either one made the scores 1-10 invisible."""
    app = _real_app(tmp_path / "sessions")
    async with app.run_test(size=(80, 24)) as pilot:
        dialog, _ = await _open(app)
        await pilot.pause()

        box = dialog.query_one("#eval-container")
        assert app.screen.region.contains_region(box.region), box.region

        def label_line(row_id: str) -> str:
            """The row's first line, where the digits sit (the buttons have no top border)."""
            region = dialog.query_one(f"#{row_id}").region
            strips = app.screen._compositor.render_strips()
            return strips[region.y].text[region.x : region.right]

        def assert_digits(state: str) -> None:
            for row_id in ("eval-satisfaction", "eval-efficiency"):
                line = label_line(row_id)
                for score in range(1, 11):
                    assert re.search(rf"(?<!\S){score}(?!\S)", line), (state, row_id, score, line)

        assert_digits("idle")
        # Hover and the press effect are the states whose Textual rules restore the top border.
        await pilot.hover("#sat-5")
        await pilot.pause()
        assert_digits("hovered")
        pressed = dialog.query_one("#eff-7", Button)
        pressed.active_effect_duration = 5.0  # keep the pressed state on for the check
        await pilot.click("#eff-7")
        await pilot.pause()
        assert_digits("pressed")
        assert pressed.has_class("-active")
        # A selected score is one filled cell of the primary colour: no dark
        # cell around the digit (the app's focus style reverses the label), and
        # the digit is centred in the button.
        assert pressed.region.height == 1
        selected = app.screen._compositor.render_strips()[pressed.region.y][pressed.region.x : pressed.region.right]
        assert not any(segment.style.reverse for segment in selected), selected
        assert selected.text.strip() == "7" and selected.text.index("7") == 2, selected.text
        backgrounds = {segment.style.bgcolor for segment in selected if segment.style.bgcolor is not None}
        assert len(backgrounds) == 1, backgrounds
        variables = app.get_css_variables()
        primary = Color.parse(variables["tui-button-primary-background"])
        surface = Color.parse(variables["surface"])
        ink = Color.from_rich_color(backgrounds.pop())

        def distance(colour: Color, reference: Color) -> int:
            return sum(
                abs(a - b)
                for a, b in zip((colour.r, colour.g, colour.b), (reference.r, reference.g, reference.b), strict=True)
            )

        assert distance(ink, primary) < distance(ink, surface), (ink, primary, surface)

        # Unselected: the ink a score button resolves to. Selected: the primary pair the
        # dialog paints on a picked score (dialog._highlight reads the same two variables).
        # Floor 3.0 (WCAG AA for the bold button label): the app's own regular buttons sit
        # at 4.1 in solarized-dark, so 4.5 would be stricter than the app itself.
        idle_button = dialog.query_one("#sat-5", Button)
        themes = [name for name in sorted(app.available_themes) if name.startswith("chrys") or name in THEMES_SAMPLED]
        measured = 0
        for theme in themes:
            app.theme = theme
            await pilot.pause()
            idle = _contrast(idle_button.styles.color, idle_button.styles.background or variables["surface"])
            picked = _contrast(variables["tui-button-primary-foreground"], variables["tui-button-primary-background"])
            for label, ratio in (("unselected", idle), ("selected", picked)):
                if ratio is not None:
                    measured += 1
                    assert ratio >= 3.0, (theme, label, ratio)
        # The terminal-coloured "chrys-ansi" uses the terminal's own ink; every other sampled
        # theme is measured for both states.
        assert measured >= 2 * (len(themes) - 1), measured
