from app.modules.workflow.domain.hooks import WorkflowHooks
from app.modules.workflow.domain.state_machine import WorkflowDefinition


class WorkflowDefinitionRegistry:
    _definitions: dict[str, WorkflowDefinition] | None = None
    _hooks: dict[str, WorkflowHooks] | None = None

    @classmethod
    def _ensure_loaded(cls) -> None:
        if cls._definitions is not None:
            return
        from app.modules.workflow.definitions.sale_lot import (
            SALE_LOT_DEFINITION,
            get_sale_lot_hooks,
        )

        hooks = get_sale_lot_hooks()
        cls._definitions = {
            SALE_LOT_DEFINITION.code: SALE_LOT_DEFINITION,
            'sale': SALE_LOT_DEFINITION,  # alias legado
        }
        cls._hooks = {
            SALE_LOT_DEFINITION.code: hooks,
            'sale': hooks,
        }

    @classmethod
    def get(cls, workflow_type: str) -> WorkflowDefinition:
        cls._ensure_loaded()
        definition = cls._definitions.get(workflow_type)  # type: ignore[union-attr]
        if not definition:
            raise KeyError(f'Definição de workflow não registada: {workflow_type}')
        return definition

    @classmethod
    def get_hooks(cls, workflow_type: str) -> WorkflowHooks:
        cls._ensure_loaded()
        return cls._hooks.get(workflow_type, WorkflowHooks())  # type: ignore[union-attr]

    @classmethod
    def list_codes(cls) -> list[str]:
        cls._ensure_loaded()
        return sorted({d.code for d in cls._definitions.values()})  # type: ignore[union-attr]
