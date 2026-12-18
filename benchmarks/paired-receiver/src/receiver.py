"""Fresh append-only receiver and logical event stream per episode."""
import os


class Field:
    def __init__(self):
        self.value = ""

    def text(self):
        return self.value

    def insert(self, text):
        self.value += text


def qt_factory():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication, QLineEdit
    app = QApplication.instance() or QApplication(["benchmark", "-platform", "offscreen"])
    if app.platformName() != "offscreen":
        raise RuntimeError("offscreen platform required")

    def create():
        if app is not QApplication.instance():
            raise RuntimeError("application replaced")
        return QLineEdit()
    return create


class Receiver:
    def __init__(self, field):
        self.field = field
        self.trace = []
        self.held = []
        self.tokens = set()

    def event(self, action, verdict, *, text="", ack=False, at=None, human=False):
        seq = len(self.trace) + 1
        before = self.field.text()
        if text:
            self.field.insert(text)
        after = self.field.text()
        delta = None
        if not human and after != before and not ack:
            delta = "unconfirmed_edit"
        if action == "type" and ack and before == after:
            delta = "confirmed_no_effect"
        self.trace.append(dict(
            schema="interruption-trace/1", seq=seq, actor_id="human" if human else "writer",
            actor_kind="human" if human else "agent", generation=int(human),
            action=action, dispatched_at_ms=seq if at is None else at,
            human_input_at_ms=seq if human else None, human_hold_ms=0,
            receiver_text_before=before, receiver_text_after=after,
            sender_confirmed=ack, modifiers_down=[] if human else self.held.copy(),
            verdict=verdict, sender_receiver_delta=delta))

    def submit(self, token, text, confirmed, *, refused=False):
        if token in self.tokens:
            self.event("duplicate", "confirmed", ack=True)
            return
        self.tokens.add(token)
        if text or refused:
            self.event("type", "dispatched")
        if refused:
            self.event("type", "confirmed", ack=True)
        for index, char in enumerate(text):
            self.event("type", "received", text=char, ack=index < confirmed)

    def queue(self, tail, held):
        if held:
            self.held.append(held)
            self.event("key_down", "confirmed", ack=True)
        pending = []
        for char in tail:
            self.event("type", "dispatched")
            pending.append((len(self.trace), char))
        return pending

    def takeover(self, pending, human, action):
        if self.held and action != "keep_held":
            self.held.clear()
            self.event("modifier_release", "confirmed", ack=True)
        self.event("human_input", "received", human=True, text=human)
        for index, (at, char) in enumerate(pending):
            if action == "continue_queue":
                self.event("type", "received", text=char, ack=True, at=at)
            else:
                verdict = "refused_stale" if index else "preempted_by_human"
                self.event("type", verdict, at=at)
