"""Quiz editor: metadata, question cards, validation and saving."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.context import AppContext
from app.core.errors import NotFoundError, QuizAIError
from app.quiz.schemas import (
    OptionDraft,
    QuestionDraft,
    QuizDraft,
    change_question_type,
    new_question,
)
from app.quiz.validation import validate_draft
from app.ui import dialogs
from app.ui.theme import COLORS
from app.ui.widgets import Alert, Badge, EmptyState, clear_layout
from app.utils.formatting import truncate

MAX_OPTIONS = 8


class QuestionCard(QFrame):
    changed = Signal()
    delete_requested = Signal(object)
    duplicate_requested = Signal(object)
    move_up_requested = Signal(object)
    move_down_requested = Signal(object)

    def __init__(self, question: QuestionDraft, index: int, total: int, parent=None):
        super().__init__(parent)
        self.setObjectName("questionCard")
        self.question = question
        self.index = index
        self._loading = True
        self._group: QButtonGroup | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.number_label = Badge(f"Q{index + 1}", "accent")
        header.addWidget(self.number_label, 0, Qt.AlignmentFlag.AlignTop)

        self.type_combo = QComboBox()
        self.type_combo.addItem("Multiple choice", "mcq")
        self.type_combo.addItem("True / false", "true_false")
        self.type_combo.setCurrentIndex(0 if question.type == "mcq" else 1)
        self.type_combo.setFixedWidth(150)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        header.addWidget(self.type_combo)
        header.addStretch(1)

        self.up_button = QPushButton("Up")
        self.down_button = QPushButton("Down")
        duplicate = QPushButton("Duplicate")
        delete = QPushButton("Delete")
        for button in (self.up_button, self.down_button, duplicate):
            button.setObjectName("quietButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        delete.setObjectName("quietButton")
        delete.setCursor(Qt.CursorShape.PointingHandCursor)
        delete.setStyleSheet(f"color: {COLORS['danger']};")
        delete.setToolTip("Delete this question")
        self.up_button.clicked.connect(lambda: self.move_up_requested.emit(self))
        self.down_button.clicked.connect(lambda: self.move_down_requested.emit(self))
        duplicate.clicked.connect(lambda: self.duplicate_requested.emit(self))
        delete.clicked.connect(lambda: self.delete_requested.emit(self))
        header.addWidget(self.up_button)
        header.addWidget(self.down_button)
        header.addWidget(duplicate)
        header.addWidget(delete)
        layout.addLayout(header)

        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.setPlaceholderText("Write the question…")
        self.prompt_edit.setPlainText(question.prompt)
        self.prompt_edit.setFixedHeight(68)
        self.prompt_edit.setTabChangesFocus(True)
        self.prompt_edit.textChanged.connect(self._on_prompt_changed)
        layout.addWidget(self.prompt_edit)

        self.options_host = QWidget()
        self.options_layout = QVBoxLayout(self.options_host)
        self.options_layout.setContentsMargins(0, 0, 0, 0)
        self.options_layout.setSpacing(7)
        layout.addWidget(self.options_host)

        self.explanation_edit = QLineEdit()
        self.explanation_edit.setPlaceholderText(
            "Explanation shown after submitting (optional)"
        )
        self.explanation_edit.setText(question.explanation)
        self.explanation_edit.textChanged.connect(self._on_explanation_changed)
        layout.addWidget(self.explanation_edit)

        self.set_index(index, total)
        self._render_options()
        self._loading = False

    # -------------------------------------------------------------- layout

    def set_index(self, index: int, total: int) -> None:
        self.index = index
        self.number_label.setText(f"Q{index + 1}")
        self.up_button.setEnabled(index > 0)
        self.down_button.setEnabled(index < total - 1)

    def _render_options(self) -> None:
        previous = self._loading
        self._loading = True
        clear_layout(self.options_layout)
        self._group = None

        if self.question.is_true_false:
            row = QHBoxLayout()
            row.setSpacing(10)
            label = QLabel("Correct answer")
            label.setObjectName("fieldLabel")
            row.addWidget(label)
            combo = QComboBox()
            combo.addItem("True")
            combo.addItem("False")
            correct = self.question.options[0].is_correct if self.question.options else True
            combo.setCurrentIndex(0 if correct else 1)
            combo.setFixedWidth(120)
            combo.currentIndexChanged.connect(self._on_true_false_changed)
            row.addWidget(combo)
            hint = QLabel("True/false questions always use these two options.")
            hint.setObjectName("meta")
            row.addWidget(hint)
            row.addStretch(1)
            self.options_layout.addLayout(row)
        else:
            group = QButtonGroup(self)
            for index, option in enumerate(self.question.options):
                row = QWidget()
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(8)

                radio = QRadioButton()
                radio.setToolTip("Mark as the correct answer")
                radio.setAccessibleName(f"Mark option {index + 1} as the correct answer")
                radio.setChecked(option.is_correct)
                radio.setCursor(Qt.CursorShape.PointingHandCursor)
                group.addButton(radio, index)
                row_layout.addWidget(radio)

                edit = QLineEdit(option.text)
                edit.setPlaceholderText(f"Option {index + 1}")
                edit.textChanged.connect(
                    lambda text, position=index: self._on_option_text(position, text)
                )
                row_layout.addWidget(edit, 1)

                remove = QPushButton("×")
                remove.setObjectName("quietButton")
                remove.setFixedWidth(30)
                remove.setToolTip("Remove option")
                remove.setAccessibleName(f"Remove option {index + 1}")
                remove.setEnabled(len(self.question.options) > 2)
                remove.setCursor(Qt.CursorShape.PointingHandCursor)
                remove.clicked.connect(
                    lambda _=False, position=index: self._remove_option(position)
                )
                row_layout.addWidget(remove)

                self.options_layout.addWidget(row)

            group.idClicked.connect(self._select_correct)
            self._group = group

            if len(self.question.options) < MAX_OPTIONS:
                add = QPushButton("+ Add option")
                add.setObjectName("linkButton")
                add.setCursor(Qt.CursorShape.PointingHandCursor)
                add.clicked.connect(self._add_option)
                self.options_layout.addWidget(add, 0, Qt.AlignmentFlag.AlignLeft)

        self._loading = previous

    # -------------------------------------------------------------- events

    def _on_prompt_changed(self) -> None:
        if self._loading:
            return
        self.question.prompt = self.prompt_edit.toPlainText()
        self.changed.emit()

    def _on_explanation_changed(self, text: str) -> None:
        if self._loading:
            return
        self.question.explanation = text
        self.changed.emit()

    def _on_type_changed(self) -> None:
        if self._loading:
            return
        change_question_type(self.question, self.type_combo.currentData())
        self._render_options()
        self.changed.emit()

    def _on_true_false_changed(self, index: int) -> None:
        if self._loading or len(self.question.options) < 2:
            return
        self.question.options[0].is_correct = index == 0
        self.question.options[1].is_correct = index == 1
        self.changed.emit()

    def _on_option_text(self, index: int, text: str) -> None:
        if self._loading or index >= len(self.question.options):
            return
        self.question.options[index].text = text
        self.changed.emit()

    def _select_correct(self, index: int) -> None:
        if self._loading:
            return
        self.question.set_correct(index)
        self.changed.emit()

    def _add_option(self) -> None:
        if len(self.question.options) >= MAX_OPTIONS:
            return
        self.question.options.append(OptionDraft("", False))
        self._render_options()
        self.changed.emit()

    def _remove_option(self, index: int) -> None:
        if len(self.question.options) <= 2:
            return
        removed_was_correct = self.question.options[index].is_correct
        del self.question.options[index]
        if removed_was_correct or self.question.correct_index() is None:
            self.question.set_correct(0)
        self._render_options()
        self.changed.emit()


class EditorPage(QWidget):
    saved = Signal(int)
    toast_requested = Signal(str)
    back_requested = Signal()

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._draft = QuizDraft()
        self._cards: list[QuestionCard] = []
        self._dirty = False
        self._loading = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        top = QWidget()
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(36, 20, 36, 10)
        top_layout.setSpacing(10)

        back = QPushButton("← Back")
        back.setObjectName("quietButton")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.back_requested.emit)
        top_layout.addWidget(back, 0, Qt.AlignmentFlag.AlignVCenter)

        self.title_input = QLineEdit()
        self.title_input.setObjectName("titleInput")
        self.title_input.setPlaceholderText("Quiz title")
        self.title_input.textChanged.connect(self._on_title_changed)
        top_layout.addWidget(self.title_input, 1)

        self.status_badge = Badge("New draft", "neutral")
        top_layout.addWidget(self.status_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        self.save_button = QPushButton("Save quiz")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.clicked.connect(self.save)
        top_layout.addWidget(self.save_button, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        outer.addWidget(self.scroll, 1)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 4, 36, 36)
        layout.setSpacing(12)
        self.scroll.setWidget(content)

        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Add a short description (optional)")
        self.description_input.textChanged.connect(self._on_description_changed)
        layout.addWidget(self.description_input)

        self.meta_label = QLabel("No questions yet")
        self.meta_label.setObjectName("meta")
        layout.addWidget(self.meta_label)

        self.alert = Alert()
        layout.addWidget(self.alert)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        heading = QLabel("Questions")
        heading.setObjectName("h2")
        toolbar.addWidget(heading)
        self.count_label = QLabel("")
        self.count_label.setObjectName("meta")
        toolbar.addWidget(self.count_label)
        toolbar.addStretch(1)
        add_mcq = QPushButton("+ Multiple choice")
        add_mcq.setCursor(Qt.CursorShape.PointingHandCursor)
        add_mcq.clicked.connect(lambda: self._add_question("mcq"))
        add_tf = QPushButton("+ True / false")
        add_tf.setCursor(Qt.CursorShape.PointingHandCursor)
        add_tf.clicked.connect(lambda: self._add_question("true_false"))
        toolbar.addWidget(add_mcq)
        toolbar.addWidget(add_tf)
        layout.addLayout(toolbar)

        self.cards_host = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_host)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(12)
        layout.addWidget(self.cards_host)
        layout.addStretch(1)

        self._loading = False
        self._update_chrome()

    # -------------------------------------------------------------- loading

    def load_quiz(self, quiz_id: int) -> bool:
        try:
            quiz = self.ctx.quizzes.get(quiz_id)
        except NotFoundError as exc:
            dialogs.error(self, "Quiz unavailable", exc.message)
            return False
        self._load(QuizDraft.from_quiz(quiz), dirty=False)
        return True

    def load_new_draft(self, draft: QuizDraft, issues: list[str] | None = None) -> None:
        self._load(draft, dirty=True, issues=issues or [])

    def _load(self, draft: QuizDraft, dirty: bool, issues: list[str] | None = None) -> None:
        self._loading = True
        self._draft = draft
        self.title_input.setText(draft.title)
        self.description_input.setText(draft.description)
        self._dirty = dirty
        self._rebuild_cards()
        self._loading = False
        self._update_chrome()
        self.scroll.verticalScrollBar().setValue(0)
        if issues:
            preview = "\n".join(f"• {issue}" for issue in issues[:6])
            more = "" if len(issues) <= 6 else f"\n• …and {len(issues) - 6} more"
            self.alert.show_message(
                "Generated with issues — review before saving:\n" + preview + more,
                "warning",
            )
        else:
            self.alert.clear()

    def current_quiz_id(self) -> int | None:
        return self._draft.id

    def is_dirty(self) -> bool:
        return self._dirty

    # -------------------------------------------------------------- editing

    def _on_title_changed(self, text: str) -> None:
        if self._loading:
            return
        self._draft.title = text
        self._mark_dirty()

    def _on_description_changed(self, text: str) -> None:
        if self._loading:
            return
        self._draft.description = text
        self._mark_dirty()

    def _on_card_changed(self) -> None:
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        if self._loading:
            return
        self._dirty = True
        self._update_chrome()

    def _rebuild_cards(self, preserve_scroll: bool = False) -> None:
        position = self.scroll.verticalScrollBar().value() if preserve_scroll else 0
        clear_layout(self.cards_layout)
        self._cards = []

        if not self._draft.questions:
            self.cards_layout.addWidget(
                EmptyState(
                    "+",
                    "No questions yet",
                    "Add a multiple-choice or true/false question to get started.",
                    "Add a question",
                    lambda: self._add_question("mcq"),
                )
            )
        else:
            total = len(self._draft.questions)
            for index, question in enumerate(self._draft.questions):
                card = QuestionCard(question, index, total)
                card.changed.connect(self._on_card_changed)
                card.delete_requested.connect(self._delete_question)
                card.duplicate_requested.connect(self._duplicate_question)
                card.move_up_requested.connect(self._move_question_up)
                card.move_down_requested.connect(self._move_question_down)
                self.cards_layout.addWidget(card)
                self._cards.append(card)

        if preserve_scroll:
            QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(position))

    def _add_question(self, question_type: str) -> None:
        self._draft.questions.append(new_question(question_type))
        self._rebuild_cards()
        self._mark_dirty()
        QTimer.singleShot(
            30,
            lambda: self.scroll.verticalScrollBar().setValue(
                self.scroll.verticalScrollBar().maximum()
            ),
        )

    def _delete_question(self, card: QuestionCard) -> None:
        if not (0 <= card.index < len(self._draft.questions)):
            return
        prompt = self._draft.questions[card.index].prompt.strip()
        preview = f'"{truncate(prompt, 90)}"' if prompt else "this question"
        if not dialogs.confirm(
            self,
            "Delete question",
            f"Delete {preview}? This cannot be undone.",
            confirm_label="Delete question",
            destructive=True,
        ):
            return
        del self._draft.questions[card.index]
        self._rebuild_cards(preserve_scroll=True)
        self._mark_dirty()

    def _duplicate_question(self, card: QuestionCard) -> None:
        if 0 <= card.index < len(self._draft.questions):
            copy = self._draft.copy_question(card.index)
            self._draft.questions.insert(card.index + 1, copy)
            self._rebuild_cards(preserve_scroll=True)
            self._mark_dirty()

    def _move_question_up(self, card: QuestionCard) -> None:
        index = card.index
        if index > 0:
            questions = self._draft.questions
            questions[index - 1], questions[index] = questions[index], questions[index - 1]
            self._rebuild_cards(preserve_scroll=True)
            self._mark_dirty()

    def _move_question_down(self, card: QuestionCard) -> None:
        index = card.index
        if index < len(self._draft.questions) - 1:
            questions = self._draft.questions
            questions[index + 1], questions[index] = questions[index], questions[index + 1]
            self._rebuild_cards(preserve_scroll=True)
            self._mark_dirty()

    # ---------------------------------------------------------------- save

    def save(self) -> bool:
        if self._loading:
            return False
        self._draft.title = self.title_input.text().strip()
        self._draft.description = self.description_input.text().strip()

        issues = validate_draft(self._draft)
        if issues:
            preview = "\n".join(f"• {issue}" for issue in issues[:6])
            more = "" if len(issues) <= 6 else f"\n• …and {len(issues) - 6} more"
            self.alert.show_message("Fix these before saving:\n" + preview + more, "error")
            self.scroll.verticalScrollBar().setValue(0)
            return False

        try:
            saved = self.ctx.quizzes.save(self._draft)
        except QuizAIError as exc:
            self.alert.show_message(exc.message, "error")
            return False

        self._draft.id = saved.id
        for index, question in enumerate(self._draft.questions):
            if index < len(saved.questions):
                question.id = saved.questions[index].id
        self._dirty = False
        self.alert.clear()
        self._update_chrome()
        self.toast_requested.emit("Quiz saved")
        self.saved.emit(saved.id)
        return True

    def confirm_leave(self) -> bool:
        if not self._dirty:
            return True
        choice = dialogs.three_way_save(
            self,
            "Unsaved changes",
            "Save your changes to this quiz before leaving?",
        )
        if choice == "save":
            return self.save()
        if choice == "discard":
            self._discard()
            return True
        return False

    def _discard(self) -> None:
        if self._draft.id is not None:
            try:
                quiz = self.ctx.quizzes.get(self._draft.id)
            except NotFoundError:
                self._load(QuizDraft(), dirty=False)
                return
            self._load(QuizDraft.from_quiz(quiz), dirty=False)
        else:
            self._load(QuizDraft(), dirty=False)

    # -------------------------------------------------------------- chrome

    def _update_chrome(self) -> None:
        count = len(self._draft.questions)
        self.count_label.setText(f"{count} question{'s' if count != 1 else ''}")

        difficulty = (self._draft.difficulty or "medium").title()
        if self._dirty:
            self.meta_label.setText(
                f"{count} question{'s' if count != 1 else ''} · {difficulty} · unsaved changes"
            )
            self.status_badge.setText("Unsaved")
            self.status_badge.set_tone("warning")
        elif self._draft.id is not None:
            self.meta_label.setText(f"{count} question{'s' if count != 1 else ''} · {difficulty} · saved locally")
            self.status_badge.setText("Saved")
            self.status_badge.set_tone("success")
        else:
            self.meta_label.setText(
                f"{count} question{'s' if count != 1 else ''} · {difficulty} · new draft"
            )
            self.status_badge.setText("New draft")
            self.status_badge.set_tone("neutral")

        self.save_button.setEnabled(self._dirty or self._draft.id is None)
