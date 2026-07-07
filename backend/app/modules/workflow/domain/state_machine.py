from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.modules.workflow.domain.exceptions import InvalidTransitionError


@dataclass(frozen=True, slots=True)
class StateDefinition:
    code: str
    label: str
    is_terminal: bool = False


TransitionHook = Callable[[Any], Any]


@dataclass(frozen=True, slots=True)
class WorkflowDefinition:
    """
    Definição declarativa de um processo de negócio.
    O motor é agnóstico ao domínio — apenas interpreta esta máquina de estados.
    """

    code: str
    name: str
    version: int
    initial_state: str
    states: Mapping[str, StateDefinition]
    transitions: Mapping[str, frozenset[str]]
    reference_prefix: str = 'WF'
    cancellable_states: frozenset[str] = field(default_factory=frozenset)

    def validate_transition(self, from_state: str, to_state: str) -> None:
        if from_state not in self.states:
            raise InvalidTransitionError(from_state, to_state, f'Estado origem desconhecido: {from_state}')
        if to_state not in self.states:
            raise InvalidTransitionError(from_state, to_state, f'Estado destino desconhecido: {to_state}')
        allowed = self.transitions.get(from_state, frozenset())
        if to_state not in allowed:
            raise InvalidTransitionError(
                from_state,
                to_state,
                f'Transição não permitida: {self.states[from_state].label} → {self.states[to_state].label}',
            )

    def is_terminal(self, state: str) -> bool:
        definition = self.states.get(state)
        return definition.is_terminal if definition else False

    def allowed_targets(self, from_state: str) -> list[str]:
        return sorted(self.transitions.get(from_state, frozenset()))

    def label_for(self, state: str) -> str:
        definition = self.states.get(state)
        return definition.label if definition else state


def build_linear_definition(
    *,
    code: str,
    name: str,
    state_codes: list[str],
    state_labels: dict[str, str],
    terminal_states: frozenset[str],
    cancellable: bool = True,
    reference_prefix: str = 'WF',
    version: int = 1,
) -> WorkflowDefinition:
    """Constrói máquina linear (apenas avanço + cancelamento opcional)."""
    states = {
        code_: StateDefinition(
            code=code_,
            label=state_labels.get(code_, code_),
            is_terminal=code_ in terminal_states,
        )
        for code_ in state_codes
    }
    transitions: dict[str, frozenset[str]] = {}
    for index, state in enumerate(state_codes):
        allowed: set[str] = set()
        if index + 1 < len(state_codes) and state_codes[index + 1] not in terminal_states:
            next_state = state_codes[index + 1]
            if not states[state].is_terminal:
                allowed.add(next_state)
        if cancellable and not states[state].is_terminal:
            if 'cancelled' in states:
                allowed.add('cancelled')
        transitions[state] = frozenset(allowed)

    return WorkflowDefinition(
        code=code,
        name=name,
        version=version,
        initial_state=state_codes[0],
        states=states,
        transitions=transitions,
        reference_prefix=reference_prefix,
        cancellable_states=frozenset(s for s in state_codes if not states[s].is_terminal),
    )
