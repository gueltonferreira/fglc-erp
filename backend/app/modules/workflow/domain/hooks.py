from dataclasses import dataclass, field

from app.modules.workflow.domain.ports import TransitionEffectPort, TransitionGuardPort


@dataclass
class WorkflowHooks:
    """Coleção de guards e efeitos registados por definição de processo."""

    guards: list[TransitionGuardPort] = field(default_factory=list)
    effects: list[TransitionEffectPort] = field(default_factory=list)

    async def run_guards(self, db, instance, payload) -> None:
        for guard in self.guards:
            await guard.before_transition(db, instance, payload)

    async def run_effects(self, db, instance, payload, *, from_state: str) -> None:
        for effect in self.effects:
            await effect.after_transition(db, instance, payload, from_state=from_state)
