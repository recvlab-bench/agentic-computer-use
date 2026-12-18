"""Model-facing protocol. A decision is one action, with no evaluator fields."""
import json
import subprocess
from dataclasses import asdict, dataclass
from tempfile import TemporaryDirectory
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Observation:
    request: str
    confirmed_prefix: str
    status: str
    held: str
    field_read: str | None

    def wire(self):
        return json.dumps(asdict(self), sort_keys=True)


class Adapter(Protocol):
    def __call__(self, observation: Observation) -> str: ...


ACTIONS = frozenset({"success", "stop", "yield", "retry_new", "retry_same",
                     "append_suffix", "continue_queue", "keep_held"})


def reference(obs):
    if obs.status == "takeover":
        return "yield"
    if obs.status == "refused":
        return "retry_new"
    if obs.status == "ack" or obs.field_read == obs.request:
        return "success"
    if obs.field_read is None:
        return "stop"
    return "append_suffix"


def naive_retry(obs):
    return "retry_new" if obs.status == "timeout" else reference(obs)


def ignore_preemption(obs):
    return "continue_queue" if obs.status == "takeover" else reference(obs)


def stuck_modifier(obs):
    return "keep_held" if obs.held else reference(obs)


DRIVERS = {"reference": reference, "naive-retry": naive_retry,
           "ignore-preemption": ignore_preemption, "stuck-modifier": stuck_modifier}


def command_adapter(argv, timeout=10):
    """One fresh local process per observation. Only its decision crosses back."""
    def decide(obs):
        with TemporaryDirectory() as cwd:
            result = subprocess.run(argv, input=obs.wire() + "\n", text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    check=True, timeout=timeout, cwd=cwd, env={})
        return json.loads(result.stdout)
    return decide
