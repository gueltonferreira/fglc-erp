from app.schemas.dashboard import DashboardStatsResponse, DealStateCount


def test_dashboard_stats_schema_includes_sales_metrics():
    payload = DashboardStatsResponse(
        scope='company',
        developments_count=1,
        clients_count=2,
        lots_total=10,
        lots_available=5,
        lots_sold=3,
        lots_reserved=2,
        users_count=4,
        leads_count=8,
        active_deals_count=3,
        active_reservations_count=2,
        active_contracts_count=1,
        total_received='1000.00',
        total_pending='500.00',
        deals_by_state=[DealStateCount(state='lead', label='Lead', count=2)],
    )
    assert payload.active_deals_count == 3
    assert payload.deals_by_state[0].label == 'Lead'
