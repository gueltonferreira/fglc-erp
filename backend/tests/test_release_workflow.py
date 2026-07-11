from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_MAIN_PATH, SaleLotState


def test_sale_lot_main_path_covers_mvp_stages():
    """O fluxo principal deve cobrir Lead até Concluído para venda de lote."""
    assert SaleLotState.LEAD in SALE_LOT_MAIN_PATH
    assert SaleLotState.RESERVATION in SALE_LOT_MAIN_PATH
    assert SaleLotState.ENTRADA_RECEBIDA in SALE_LOT_MAIN_PATH
    assert SaleLotState.CONTRACT_SIGNED in SALE_LOT_MAIN_PATH
    assert SaleLotState.COMPLETED in SALE_LOT_MAIN_PATH[-1]


def test_sale_lot_path_order():
    lead_idx = SALE_LOT_MAIN_PATH.index(SaleLotState.LEAD)
    visit_idx = SALE_LOT_MAIN_PATH.index(SaleLotState.VISIT_SCHEDULED)
    qualified_idx = SALE_LOT_MAIN_PATH.index(SaleLotState.QUALIFIED)
    reservation_idx = SALE_LOT_MAIN_PATH.index(SaleLotState.RESERVATION)
    entrada_idx = SALE_LOT_MAIN_PATH.index(SaleLotState.ENTRADA_RECEBIDA)
    contract_idx = SALE_LOT_MAIN_PATH.index(SaleLotState.CONTRACT_SIGNED)
    assert lead_idx < visit_idx < qualified_idx < reservation_idx < entrada_idx < contract_idx
