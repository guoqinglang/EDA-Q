import sys
from PyQt5.QtWidgets import QApplication, QPlainTextEdit, QCompleter, QListView
from PyQt5.QtCore import Qt, QEvent, QStringListModel, pyqtSignal
from PyQt5.QtGui import QTextCursor, QFont, QSyntaxHighlighter, QTextCharFormat, QColor
from PyQt5.QtCore import QRegularExpression, QRect
import io
import contextlib
from collections import deque
import builtins
from code import InteractiveInterpreter


class PythonHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.highlighting_rules = []

        # add keyword format
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor(0, 0, 255))  # blue
        keyword_format.setFontWeight(QFont.Bold)
        keywords = [
            'for', 'and', 'as', 'assert', 'break', 'class', 'continue', 'def', 'del',
            'elif', 'else', 'except', 'finally', 'for', 'from', 'global', 'if',
            'import', 'in', 'is', 'lambda', 'nonlocal', 'not', 'or', 'pass',
            'raise', 'return', 'try', 'while', 'with', 'yield', 'None', 'True', 'False'
        ]
        for word in keywords:
            pattern = r'\b' + word + r'\b'
            self.highlighting_rules.append(
                (QRegularExpression(pattern), keyword_format))

        # add string format
        string_format = QTextCharFormat()
        string_format.setForeground(QColor(163, 21, 21))  # bronzing
        self.highlighting_rules.append(
            (QRegularExpression(r'\".*\"'), string_format))
        self.highlighting_rules.append(
            (QRegularExpression(r'\'.*\''), string_format))

        # add number format
        number_format = QTextCharFormat()
        number_format.setForeground(QColor(0, 128, 0))  # green
        self.highlighting_rules.append(
            (QRegularExpression(r'\b[0-9]+\b'), number_format))

        # add comment format
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor(128, 128, 128))  # grey
        comment_format.setFontItalic(True)
        self.highlighting_rules.append(
            (QRegularExpression(r'#[^\n]*'), comment_format))

        # add function format
        function_format = QTextCharFormat()
        function_format.setForeground(QColor(42, 0, 255))  # deep bule
        function_format.setFontWeight(QFont.Bold)
        self.highlighting_rules.append(
            (QRegularExpression(r'\bdef\s+(\w+)'), function_format))

        # add class format
        class_format = QTextCharFormat()
        class_format.setForeground(QColor(88, 24, 69))  # violet
        class_format.setFontWeight(QFont.Bold)
        self.highlighting_rules.append(
            (QRegularExpression(r'\bclass\s+(\w+)'), class_format))

        # triple quotes
        triple_format = QTextCharFormat()
        triple_format.setForeground(QColor(163, 21, 21))
        self.highlighting_rules.append(
            (QRegularExpression(r'"""[^"]*"""'), triple_format))
        self.highlighting_rules.append(
            (QRegularExpression(r"'''[^']*'''"), triple_format))

    def highlightBlock(self, text: str):
        # only highlight for code zone
        if not text.startswith(">>> ") and not text.startswith("... "):
            return
        for pattern, fmt in self.highlighting_rules:
            match_iterator = pattern.globalMatch(text)
            while match_iterator.hasNext():
                match = match_iterator.next()
                self.setFormat(match.capturedStart(),
                               match.capturedLength(), fmt)

        self.setCurrentBlockState(0)


class CompleterPop(QListView):
    """Export protected event function in QListView to public"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.Sheet)

    def event(self, e):
        return super().event(e)


class PythonCompleter(QCompleter):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setCaseSensitivity(Qt.CaseSensitive)
        self.setCompletionMode(QCompleter.PopupCompletion)

        self.completion_model = QStringListModel()
        self.setModel(self.completion_model)
        self.local_context = set()
        self.dot_expression = None
        self.update_completion_context(dir(builtins))

        self.installEventFilter(self)

        self.pop_wg = CompleterPop()
        self.setPopup(self.pop_wg)

    def update_completion_context(self, context):
        self.local_context.update(context)
        self.completion_model.setStringList(list(self.local_context))

    def eventFilter(self, obj, event):
        if obj == self and event.type() == QEvent.KeyPress:
            if self.popup() and self.popup().isVisible():
                pressed_key = event.key()
                if pressed_key == Qt.Key_Escape:
                    self.popup().hide()
                    return True
                elif pressed_key == Qt.Key_Tab:
                    complete_str = self.popup().model().data(self.popup().currentIndex())
                    if complete_str:
                        self.activated.emit(complete_str)
                    self.popup().hide()
                    return True
                elif pressed_key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End, Qt.Key_PageUp, Qt.Key_PageDown):
                    self.popup().event(event)
                    return True
        return super().eventFilter(obj, event)

    def triggerCompletion(self, word: str, rect: QRect, locals: dict):
        # processing dot expression
        if '.' in word:
            parts = word.rsplit('.', 1)
            base = parts[0]
            try:
                if self.dot_expression != base:
                    obj = eval(base, None, locals)
                    self.dot_expression = base
                    self.completion_model.setStringList(dir(obj))
                self.setCompletionPrefix(parts[-1])
            except:
                pass
        else:
            if self.dot_expression:
                self.completion_model.setStringList(list(self.local_context))
                self.dot_expression = None
            self.setCompletionPrefix(word)
        # set popup rect width by max completion string length
        model = self.popup().model()
        width = 100
        for row in range(0, model.rowCount()):
            complete_str = model.data(model.index(row, 0))
            width = max(len(complete_str)*15, width)
        rect.setWidth(width)
        # highlight firt complete item
        self.popup().setCurrentIndex(self.popup().model().index(0, 0))
        self.complete(rect)


class PythonInterpreter(QPlainTextEdit, InteractiveInterpreter):
    """
    Python interpreter widget
    """
    prompt = ">>> "
    continue_prompt = "... "
    prompt_len = len(prompt)

    triggerComplete = pyqtSignal(str, QRect, dict)

    def __init__(self, parent=None):
        QPlainTextEdit.__init__(self, parent)
        InteractiveInterpreter.__init__(self)

        self._resetbuffer()
        self.history = deque(maxlen=1000)
        self.history_index = None
        self.buffer = []  # buffer for unfinished cmd
        self.prompt_pos = -1
        self.more = False  # tag for need more cmd

        self.highlighter = PythonHighlighter(self.document())
        self.completer = PythonCompleter(self)
        self.completer.setWidget(self)

        self.initUI()

        # ready and print welcome message
        self.write_output(
            f"Python {sys.version} on {sys.platform}\nWelcome to GJ-QEDA\n")
        self.write_prompt()

    def initUI(self):
        # set self
        self.setCursorWidth(12)
        self.setFont(QFont('Courier New', 12))
        self.setReadOnly(False)
        self.installEventFilter(self)

        self.cursorPositionChanged.connect(self.handleCursorPositionChanged)
        self.textChanged.connect(self.handleTextChanged)
        self.triggerComplete.connect(self.completer.triggerCompletion)
        self.completer.activated.connect(self.handleInsertCompletion)

    def handleCursorPositionChanged(self):
        """Handle cursor position always after prompt."""
        cursor = self.textCursor()
        cursor_pos = cursor.position()
        if cursor_pos < self.prompt_pos and self.prompt_pos < self.document().characterCount():
            cursor.setPosition(self.prompt_pos, QTextCursor.KeepAnchor if cursor.hasSelection(
            ) else QTextCursor.MoveAnchor)
            self.setTextCursor(cursor)

        self.ensureCursorVisible()
        self.completer.popup().hide()

    def handleTextChanged(self):
        """Handle text changed. get last word and trigger completion."""
        cursor = self.textCursor()
        doc = self.document()
        cursor.movePosition(QTextCursor.MoveOperation.WordLeft,
                            QTextCursor.MoveMode.KeepAnchor)
        if doc.characterAt(cursor.position()) == ".":
            cursor.movePosition(QTextCursor.MoveOperation.WordLeft,
                                QTextCursor.MoveMode.KeepAnchor)
        while doc.characterAt(cursor.position()-1) == ".":
            cursor.movePosition(QTextCursor.MoveOperation.WordLeft,
                                QTextCursor.MoveMode.KeepAnchor)
            cursor.movePosition(QTextCursor.MoveOperation.WordLeft,
                                QTextCursor.MoveMode.KeepAnchor)
        last_word = cursor.selectedText()
        if last_word:
            cursor_rect = self.cursorRect()
            self.triggerComplete.emit(last_word, cursor_rect, self.locals)
        else:
            self.completer.popup().hide()

    def handleInsertCompletion(self, completion):
        """Insert completion."""
        cursor = self.textCursor()
        doc = self.document()
        if doc.characterAt(cursor.position()-1) == ".":
            pass
        else:
            cursor.movePosition(
                QTextCursor.MoveOperation.WordLeft, QTextCursor.KeepAnchor)
            cursor.removeSelectedText()
        cursor.insertText(completion, self.textCursor().charFormat())

    def eventFilter(self, obj, event):
        """Process keyboard events"""
        if obj == self:
            cursor = self.textCursor()
            cursor_pos = cursor.position()
            prompt_pos = self.prompt_pos
            if event.type() == QEvent.KeyPress:
                press_key = event.key()

                # in complete mode
                if self.completer.popup().isVisible() and press_key in (Qt.Key_Escape, Qt.Key_Tab, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End, Qt.Key_PageUp, Qt.Key_PageDown):
                    self.completer.eventFilter(self.completer, event)
                    return True

                    # only last line can be edited
                if cursor.hasSelection() or cursor_pos < prompt_pos:
                    return True

                # don't allow backspace before prompt
                if press_key == Qt.Key_Backspace and cursor_pos <= prompt_pos:
                    return True

                # enter is pressed
                if press_key == Qt.Key_Return or press_key == Qt.Key_Enter:
                    self.execute_command()
                    return True

                # up arrow is pressed, get history command
                elif press_key == Qt.Key_Up:
                    self.navigate_history(Qt.Key_Up)
                    return True

                # down arrow is pressed, get history command
                elif press_key == Qt.Key_Down:
                    self.navigate_history(Qt.Key_Down)
                    return True

                # swap tab with 4 spaces
                elif press_key == Qt.Key_Tab:
                    cursor.insertText("    ")
                    return True
            elif event.type() in (QEvent.Move, QEvent.Resize, QEvent.FocusOut):
                self.completer.popup().hide()
        return super().eventFilter(obj, event)

    def _resetbuffer(self):
        """Reset the input buffer."""
        self.buffer = []

    def push(self, line):
        """Push a line to the interpreter and run"""
        self.buffer.append(line)
        source = "\n".join(self.buffer)
        more = self.runsource(source, "<console>")
        if not more:
            self._resetbuffer()
        return more

    def clear_output(self):
        # clear terminal current line, and reset more statue
        # recover prompt to ">>> "
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine,
                            QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
        self.more = False
        self.write_prompt()

    def write_output(self, text):
        self.moveCursor(QTextCursor.End)
        self.insertPlainText(text)
        self.moveCursor(QTextCursor.End)

    def write_prompt(self):
        if self.more:
            self.write_output(self.continue_prompt)
        else:
            self.write_output(self.prompt)
        self.get_prompt_position()

    def get_prompt_position(self):
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        end_pos = cursor.position()
        cursor.movePosition(QTextCursor.StartOfLine)
        self.prompt_pos = cursor.position() + self.prompt_len
        if self.prompt_pos > end_pos:
            self.prompt_pos = end_pos
        return self.prompt_pos

    def get_current_command(self):
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.setPosition(self.prompt_pos, QTextCursor.KeepAnchor)
        full_line = cursor.selectedText()
        return full_line

    def set_current_command(self, cmd):
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.setPosition(self.prompt_pos, QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertText(cmd, self.textCursor().charFormat())
        self.moveCursor(QTextCursor.End)

    def navigate_history(self, direction):
        if not self.history:
            return

        # self.history_index is the reverse index of self.history
        if direction == Qt.Key_Up:  # up is pressed
            if abs(self.history_index) >= len(self.history):
                self.history_index = -len(self.history)
            else:
                self.history_index -= 1
        else:  # down is pressed
            self.history_index += 1
            if self.history_index >= 0:
                self.history_index = 0
                self.set_current_command("")
                return

        self.set_current_command(self.history[self.history_index])

    def execute_command(self):
        cmd = self.get_current_command()

        # append cmd to history
        if cmd.strip() and (not self.history or self.history[-1] != cmd):
            self.history.append(cmd)
        self.history_index = 0

        # redirect stdout to output
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.more = self.push(cmd)
        self.write_output("\n")
        result = output.getvalue()
        if result:
            self.write_output(result)
        self.write_prompt()
        self.completer.update_completion_context(self.locals)

    def write(self, text):
        """override InteractiveInterpreter.write"""
        self.write_output('\n'+text)

    def addLocalsVar(self, local_var: dict):
        self.locals.update(local_var)
        self.completer.update_completion_context(self.locals)
        self.clear_output()
        if local_var:
            # write the last variable to the output
            self.write_output(list(local_var.keys())[-1])
        self.setFocus()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    interpreter = PythonInterpreter()
    interpreter.setFixedSize(1200, 900)
    interpreter.show()
    sys.exit(app.exec_())
