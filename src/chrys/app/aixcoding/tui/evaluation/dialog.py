# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The user-evaluation dialog (design §弹窗).

Layout follows the web design mockup, compacted for a terminal: two 1-10 score
rows with the selected score's hint on the same line, the time allocation as two
percentage inputs (执行操作类 and 审查判断类, each the other's complement), an
optional comment capped at 500 characters, a 不再提醒 checkbox and a submit
button. A 关闭 button and Escape stand in for the mockup's corner cross. The
required fields are validated when 提交评价 is pressed; a form that fails shows
its problems below the comment box. The whole dialog fits an 80x24 terminal.

The dialog knows nothing about the endpoint: the submit callable is injected
and returns one of the three :class:`SubmitOutcome` verdicts. Every dismissal
delivers exactly one :class:`DialogResult` to ``on_closed``.

Text follows the aixcoding TUI house style (``login.py``): plain Chinese
constants, no i18n pipeline.

Design: aixcoding/docs/batches/user-evaluation/design.md
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from textual import on
from textual.binding import Binding
from textual.containers import HorizontalGroup, VerticalGroup
from textual.message import Message
from textual.widgets import Button, Input, Static, TextArea

from chrys.app.tui.screens.dialogs.base import BaseDialog
from chrys.app.tui.widgets import Checkbox, EnhancedTextArea
from chrys.service.aixcoding.evaluation.client import (
    COMMENT_MAX_LENGTH,
    EvaluationAnswers,
    SubmitOutcome,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from textual.app import ComposeResult

_TITLE = "用户评价"
_INTRO = "您的反馈对我们非常重要，感谢您的支持与建议！"
_SATISFACTION_LABEL = "满意度评价"
_EFFICIENCY_LABEL = "效率提升评价"
_ENGAGEMENT_LABEL = "使用AI后，工作时间分配更倾向于哪一类"
_COMMENT_LABEL = "评价补充（可选，最多 {limit} 字）"
_DONT_REMIND = "不再提醒"
_SUBMIT = "提交评价"
_SUBMITTING = "提交中…"
_CLOSE = "关闭"
_REQUIRED = "* "

_EXECUTING = "执行操作类"
_REVIEWING = "审查判断类"
_PERCENT = "%"
#: How the time-allocation field is named in the "still to fill" hint.
_ENGAGEMENT_SHORT = "工作时间分配"
_MISSING_REQUIRED = "必填项未填写：{missing}"
_SHARE_OUT_OF_RANGE = "工作时间分配需为 0–100 的整数"
_MISSING_SEPARATOR = "、"
_PROBLEM_SEPARATOR = "；"
_SHARE_MAX = 100

_SUCCESS_TEXT = "提交成功，感谢您的反馈！"
_FAILURE_TEXT = "提交失败，请稍后重试"
_SUCCESS_CLOSE_SECONDS = 1.2

#: The hint shown next to a selected score (requirements 2.1).
_SATISFACTION_HINTS = {
    1: "很不满意",
    2: "不满意",
    3: "不太满意",
    4: "不太满意",
    5: "感觉一般",
    6: "感觉一般",
    7: "比较满意",
    8: "比较满意",
    9: "非常满意",
    10: "非常满意",
}
_EFFICIENCY_HINTS = {
    1: "提升极小",
    2: "提升很小",
    3: "略有提升",
    4: "略有提升",
    5: "一般提升",
    6: "一般提升",
    7: "明显提升",
    8: "明显提升",
    9: "较大提升",
    10: "显著提升",
}
_SCORES = tuple(range(1, 11))


def _share_value(text: str) -> int | None:
    """The percentage a share input holds; None when it is empty or not a percentage."""
    stripped = text.strip()
    if not stripped.isdigit():
        return None
    value = int(stripped)
    return value if value <= _SHARE_MAX else None


@dataclass(frozen=True, slots=True)
class DialogResult:
    """What the dialog's dismissal tells the flow."""

    dont_remind: bool
    submitted: bool
    unauthorized: bool


def _highlight(button: Button, selected: bool) -> None:
    """Give a selected score button the primary look (inline styles win over app CSS)."""
    variables = button.app.get_css_variables()
    background = variables.get("tui-button-primary-background", "")
    ink = variables.get("tui-button-primary-foreground", "")
    if not selected or not background:
        button.styles.background = None
        button.styles.color = None
        return
    button.styles.background = background
    if ink:
        button.styles.color = ink


class _ScoreRow(HorizontalGroup):
    """Ten score buttons plus the selected score's hint; one selection at a time."""

    class Changed(Message):
        def __init__(self, row: _ScoreRow, value: int) -> None:
            super().__init__()
            self.row = row
            self.value = value

    def __init__(self, prefix: str, *, hints: dict[int, str], id: str | None = None) -> None:
        super().__init__(id=id)
        self._prefix = prefix
        self._hints = hints
        self.value: int | None = None

    def compose(self) -> ComposeResult:
        for score in _SCORES:
            # Not flat: the app's flat-default foreground comes from the theme and is
            # black on the dark surface in the bundled "chrys" themes, which made the
            # scores unreadable. A regular button picks its ink from its background.
            yield Button(str(score), id=f"{self._prefix}-{score}", classes="eval-score")
        yield Static("", id=f"{self._prefix}-hint", classes="eval-hint", markup=False)

    def select(self, score: int) -> None:
        """Mark ``score`` as the selected one and report the change."""
        for candidate in self.query(Button):
            _highlight(candidate, candidate.id == f"{self._prefix}-{score}")
        self.value = score
        self.query_one(f"#{self._prefix}-hint", Static).update(self._hints[score])
        self.post_message(self.Changed(self, score))


class EvaluationDialog(BaseDialog[DialogResult]):
    """Ask for the evaluation; the submit callable decides the outcome."""

    DEFAULT_CSS = """
    EvaluationDialog {
        align: center middle;
    }
    #eval-container {
        width: 84;
        max-width: 94%;
        height: auto;
        border: round $primary;
        border-title-color: $primary;
        border-title-style: bold;
        background: $surface;
        padding: 0 2;
    }
    #eval-intro {
        color: $text-secondary;
    }
    /* One blank row above every group after the first (the engagement and
     * comment groups included), so no two groups touch. */
    .eval-label {
        margin-top: 0;
        margin-bottom: 1;
        width: auto;
    }
    #eval-efficiency-label,
    #eval-engagement-label,
    #eval-comment-label {
        margin-top: 1;
        margin-bottom: 1;
    }
    /* Regular (non-flat) buttons, one cell high: the digit's own row, so a
     * selected score is a single filled cell with the digit centred in it. No
     * border in any state (a 1-high bordered button shows its border only and
     * the digit disappears). Textual pads a button label by one cell on each
     * side: a one-digit score needs 3 cells (width 5) and "10" needs 4 (width 6).
     * The :hover / :focus / pressed selectors are spelled out because Textual's
     * own rules for those states bring the border back, and the app's focus
     * style reverses the label, which draws a dark cell around the dark ink of
     * a selected score. */
    _ScoreRow {
        height: 1;
        width: auto;
    }
    EvaluationDialog _ScoreRow > Button.eval-score,
    EvaluationDialog _ScoreRow > Button.eval-score:hover,
    EvaluationDialog _ScoreRow > Button.eval-score:focus,
    EvaluationDialog _ScoreRow > Button.eval-score.-active {
        width: 5;
        min-width: 5;
        height: 1;
        padding: 0;
        margin: 0;
        border: none;
    }
    EvaluationDialog _ScoreRow > Button.eval-score:hover {
        background: $surface-lighten-1;
    }
    EvaluationDialog _ScoreRow > Button.eval-score:focus,
    EvaluationDialog _ScoreRow > Button.eval-score:focus:hover {
        text-style: bold;
        text-opacity: 100%;
    }
    _ScoreRow > Button#sat-10,
    _ScoreRow > Button#eff-10 {
        width: 6;
        min-width: 6;
    }
    .eval-hint {
        margin-left: 2;
        width: auto;
        color: $text-secondary;
    }
    /* Two percentage inputs on one row: 执行操作类 [60] %  审查判断类 [40] %.
     * Borderless so the row (and the whole dialog) stays within its height. */
    #eval-engagement-row {
        height: 1;
        width: auto;
    }
    #eval-engagement-row > Static {
        width: auto;
        height: 1;
    }
    #eval-reviewing-group {
        width: auto;
        height: 1;
        margin-left: 3;
    }
    #eval-reviewing-group > Static {
        width: auto;
        height: 1;
    }
    EvaluationDialog Input.eval-share,
    EvaluationDialog Input.eval-share:focus {
        width: 4;
        min-width: 4;
        height: 1;
        margin: 0 1;
        padding: 0;
        border: none;
        background: $surface-lighten-1;
    }
    #eval-comment-label {
        height: 1;
        width: 100%;
        margin-top: 1;
        margin-bottom: 1;
    }
    #eval-comment-label > Static:first-child {
        width: 1fr;
    }
    #eval-counter {
        width: auto;
        height: 1;
        text-align: right;
        color: $text-secondary;
    }
    #eval-comment {
        height: 3;
        margin-top: 1;
    }
    /* Always one row: the problems a submit press found in the form, and a blank
     * row between the comment and the footer the rest of the time (so the dialog
     * keeps its height). */
    #eval-required-hint {
        height: 1;
        width: 100%;
        color: $text-warning;
    }
    #eval-footer {
        height: 3;
        width: 100%;
        align-horizontal: right;
    }
    #eval-status {
        width: auto;
        margin-right: 2;
    }
    #eval-status.success {
        color: $success;
    }
    #eval-status.failure {
        color: $error;
    }
    #eval-footer > Checkbox {
        margin-right: 2;
    }
    """

    BINDINGS: ClassVar[list] = [
        # Escape closes, except while a submission is in flight.
        Binding("escape", "request_close", show=False, priority=True),
    ]

    def __init__(
        self,
        submit: Callable[[EvaluationAnswers], Awaitable[SubmitOutcome]],
        on_closed: Callable[[DialogResult], None],
    ) -> None:
        super().__init__(dismiss_on_backdrop=False)
        self._submit_answers = submit
        self._on_closed = on_closed
        self._satisfaction: int | None = None
        self._efficiency: int | None = None
        #: The share of 执行操作类 in percent; the complement is 审查判断类.
        self._engagement: int | None = None
        #: A share input holds text that is not a percentage (over 100).
        self._share_out_of_range = False
        #: Whether a submit press already went through validation. The list of
        #: problems is shown only from then on, never before the user asks to submit.
        self._problems_shown = False
        self._syncing_shares = False
        self._submitting = False
        self._submitted = False
        self._unauthorized = False
        self._delivered = False
        self._submit_task: asyncio.Task[None] | None = None

    def compose(self) -> ComposeResult:
        with VerticalGroup(id="eval-container") as container:
            container.border_title = _TITLE
            yield Static(_INTRO, id="eval-intro", markup=False)
            yield Static(f"{_REQUIRED}{_SATISFACTION_LABEL}", classes="eval-label", markup=False)
            yield _ScoreRow("sat", hints=_SATISFACTION_HINTS, id="eval-satisfaction")
            yield Static(
                f"{_REQUIRED}{_EFFICIENCY_LABEL}", id="eval-efficiency-label", classes="eval-label", markup=False
            )
            yield _ScoreRow("eff", hints=_EFFICIENCY_HINTS, id="eval-efficiency")
            yield Static(
                f"{_REQUIRED}{_ENGAGEMENT_LABEL}", id="eval-engagement-label", classes="eval-label", markup=False
            )
            with HorizontalGroup(id="eval-engagement-row"):
                yield Static(f"{_EXECUTING} ", markup=False)
                yield Input(id="eval-executing-input", type="integer", classes="eval-share")
                yield Static(_PERCENT, markup=False)
                with HorizontalGroup(id="eval-reviewing-group"):
                    yield Static(f"{_REVIEWING} ", markup=False)
                    yield Input(id="eval-reviewing-input", type="integer", classes="eval-share")
                    yield Static(_PERCENT, markup=False)
            with HorizontalGroup(id="eval-comment-label"):
                yield Static(_COMMENT_LABEL.format(limit=COMMENT_MAX_LENGTH), markup=False)
                yield Static(f"0/{COMMENT_MAX_LENGTH}", id="eval-counter", markup=False)
            yield EnhancedTextArea(id="eval-comment")
            yield Static("", id="eval-required-hint", markup=False)
            with HorizontalGroup(id="eval-footer"):
                yield Static("", id="eval-status", markup=False)
                yield Checkbox(_DONT_REMIND, value=False, id="eval-dont-remind")
                yield Button(_SUBMIT, id="eval-submit", variant="primary")
                yield Button(_CLOSE, id="eval-close", variant="default")

    # -- state -----------------------------------------------------------------

    @property
    def ready(self) -> bool:
        """Whether every required field holds a valid value."""
        return not self._share_out_of_range and None not in (self._satisfaction, self._efficiency, self._engagement)

    def _refresh_form_state(self) -> None:
        """Bring the list of problems up to date; empty once the form is complete.

        Nothing is shown before a submit press has validated the form.
        """
        if not self._problems_shown:
            return
        problems: list[str] = []
        missing = [
            name
            for name, value in ((_SATISFACTION_LABEL, self._satisfaction), (_EFFICIENCY_LABEL, self._efficiency))
            if value is None
        ]
        if self._engagement is None and not self._share_out_of_range:
            missing.append(_ENGAGEMENT_SHORT)
        if missing:
            problems.append(_MISSING_REQUIRED.format(missing=_MISSING_SEPARATOR.join(missing)))
        if self._share_out_of_range:
            problems.append(_SHARE_OUT_OF_RANGE)
        self.query_one("#eval-required-hint", Static).update(_PROBLEM_SEPARATOR.join(problems))

    @on(_ScoreRow.Changed)
    def _score_changed(self, event: _ScoreRow.Changed) -> None:
        event.stop()
        if event.row.id == "eval-satisfaction":
            self._satisfaction = event.value
        elif event.row.id == "eval-efficiency":
            self._efficiency = event.value
        self._refresh_form_state()

    @on(Input.Changed, ".eval-share")
    def _share_changed(self, event: Input.Changed) -> None:
        """A valid share typed in one input fills the other with its complement (both add up to 100).

        An empty input contributes nothing, so the other input's share stands on
        its own. Text over 100 is kept as typed and reported by the validation.
        """
        if self._syncing_shares:
            return
        event.stop()
        executing = self.query_one("#eval-executing-input", Input)
        reviewing = self.query_one("#eval-reviewing-input", Input)
        edited_is_executing = event.input is executing
        edited, other = (executing, reviewing) if edited_is_executing else (reviewing, executing)
        value = _share_value(edited.value)
        other_value = _share_value(other.value)
        if value is not None:
            self._engagement = value if edited_is_executing else _SHARE_MAX - value
            self._syncing_shares = True
            try:
                other.value = str(_SHARE_MAX - value)
            finally:
                self._syncing_shares = False
        elif other_value is not None:
            self._engagement = other_value if other is executing else _SHARE_MAX - other_value
        else:
            self._engagement = None
        self._share_out_of_range = (value is None and bool(edited.value.strip())) or (
            other_value is None and bool(other.value.strip())
        )
        self._refresh_form_state()

    @on(Button.Pressed, ".eval-score")
    def _score_pressed(self, event: Button.Pressed) -> None:
        """Route a score button press to its row (the button id is ``<prefix>-<score>``)."""
        event.stop()
        prefix, _, score = (event.button.id or "").rpartition("-")
        if prefix and score.isdigit():
            row = event.button.parent
            if isinstance(row, _ScoreRow):
                row.select(int(score))

    @on(TextArea.Changed, "#eval-comment")
    def _comment_changed(self, event: TextArea.Changed) -> None:
        text = event.text_area.text
        if len(text) > COMMENT_MAX_LENGTH:
            # Refuse the overflow: restore the truncated text (raises a second
            # Changed that is within the limit).
            event.text_area.text = text[:COMMENT_MAX_LENGTH]
            return
        self.query_one("#eval-counter", Static).update(f"{len(text)}/{COMMENT_MAX_LENGTH}")

    # -- submit / close ---------------------------------------------------------

    def _set_busy(self, busy: bool) -> None:
        for selector in ("#eval-satisfaction", "#eval-efficiency", "#eval-comment", "#eval-dont-remind"):
            self.query_one(selector).disabled = busy
        for widget in self.query(".eval-share"):
            widget.disabled = busy
        submit_button = self.query_one("#eval-submit", Button)
        submit_button.label = _SUBMITTING if busy else _SUBMIT
        submit_button.disabled = busy
        self.query_one("#eval-close", Button).disabled = busy

    def _show_status(self, text: str, kind: str) -> None:
        status = self.query_one("#eval-status", Static)
        status.set_classes(kind)
        status.update(text)

    @on(Button.Pressed, "#eval-submit")
    def _submit(self) -> None:
        """Start the submission; the request itself runs in a task of its own.

        Awaiting the request inside this handler would hold the dialog's
        message queue for the whole round trip (no resize, no repaint of its
        own state); a second press is refused by the ``_submitting`` guard.

        The required fields are validated here, when the user asks to submit: a
        form that fails shows its problems below the comment box and is not sent.
        """
        if self._submitting:
            return
        self._problems_shown = True
        self._refresh_form_state()
        if not self.ready:
            return
        self._submitting = True
        self._set_busy(True)
        self._show_status("", "")
        answers = EvaluationAnswers(
            satisfaction_score=self._satisfaction or 0,
            efficiency_score=self._efficiency or 0,
            hv_engagement=self._engagement or 0,
            comment=self.query_one("#eval-comment", TextArea).text,
        )
        self._submit_task = asyncio.create_task(self._run_submit(answers))

    async def _run_submit(self, answers: EvaluationAnswers) -> None:
        try:
            outcome = await self._submit_answers(answers)
        except Exception:
            outcome = SubmitOutcome.FAILED
        if outcome is SubmitOutcome.SUCCESS:
            self._submitted = True
            # The request is over: the success message belongs on screen now, but
            # the button must stop claiming the submission is still in flight.
            # Keep the controls disabled until the dialog closes on its timer.
            self.query_one("#eval-submit", Button).label = _SUBMIT
            self._show_status(_SUCCESS_TEXT, "success")
            self.set_interval(_SUCCESS_CLOSE_SECONDS, self._close)
            return
        if outcome is SubmitOutcome.UNAUTHORIZED:
            self._unauthorized = True
            self._close()
            return
        # FAILED: keep every answer, let the user retry.
        self._submitting = False
        self._set_busy(False)
        self._show_status(_FAILURE_TEXT, "failure")

    @on(Button.Pressed, "#eval-close")
    def _close_pressed(self) -> None:
        if not self._submitting:
            self._close()

    def action_request_close(self) -> None:
        if not self._submitting:
            self._close()

    def _close(self) -> None:
        self.dismiss_when_topmost(
            DialogResult(
                dont_remind=bool(self.query_one("#eval-dont-remind", Checkbox).value),
                submitted=self._submitted,
                unauthorized=self._unauthorized,
            )
        )

    def _before_dismiss(self, _result: object | None = None) -> None:
        """Deliver the result exactly once, on every dismissal path."""
        if self._delivered:
            return
        self._delivered = True
        final = (
            _result
            if isinstance(_result, DialogResult)
            else DialogResult(dont_remind=False, submitted=False, unauthorized=False)
        )
        self._on_closed(final)
