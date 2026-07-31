"""UPDATE statements for dress-rehearsal Apply (clone DB only).

Derives tenant_id from existing parent tenants. Never touches passwords/branding.
SAFE_EXCLUSION audit business_invariant rows are intentionally left NULL.
"""

from __future__ import annotations

from typing import Any

# Each entry: ordered UPDATE SQL (parameter :tid = FGLC tenant UUID).
# Only rows with tenant_id IS NULL are updated.

APPLY_STEPS: list[dict[str, Any]] = [
    {
        "table": "lots",
        "sql": """
            UPDATE lots l SET tenant_id = d.tenant_id
            FROM developments d
            WHERE d.id = l.development_id AND l.tenant_id IS NULL AND d.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "development_maps",
        "sql": """
            UPDATE development_maps m SET tenant_id = d.tenant_id
            FROM developments d
            WHERE d.id = m.development_id AND m.tenant_id IS NULL AND d.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "leads",
        "sql": """
            UPDATE leads ld SET tenant_id = COALESCE(d.tenant_id, cl.tenant_id, u.tenant_id)
            FROM leads x
            LEFT JOIN developments d ON d.id = x.development_id
            LEFT JOIN clients cl ON cl.id = x.client_id
            LEFT JOIN users u ON u.id = x.owner_id
            WHERE ld.id = x.id AND ld.tenant_id IS NULL
              AND COALESCE(d.tenant_id, cl.tenant_id, u.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "reservations",
        "sql": """
            UPDATE reservations t SET tenant_id = d.tenant_id
            FROM lots l
            JOIN developments d ON d.id = l.development_id
            WHERE l.id = t.lot_id AND t.tenant_id IS NULL AND d.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "contracts",
        "sql": """
            UPDATE contracts t SET tenant_id = d.tenant_id
            FROM lots l
            JOIN developments d ON d.id = l.development_id
            WHERE l.id = t.lot_id AND t.tenant_id IS NULL AND d.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "payments",
        "sql": """
            UPDATE payments p SET tenant_id = d.tenant_id
            FROM contracts c
            JOIN lots l ON l.id = c.lot_id
            JOIN developments d ON d.id = l.development_id
            WHERE c.id = p.contract_id AND p.tenant_id IS NULL AND d.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "receipts",
        "sql": """
            UPDATE receipts r SET tenant_id = d.tenant_id
            FROM payments p
            JOIN contracts c ON c.id = p.contract_id
            JOIN lots l ON l.id = c.lot_id
            JOIN developments d ON d.id = l.development_id
            WHERE p.id = r.payment_id AND r.tenant_id IS NULL AND d.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "payment_allocations",
        "sql": """
            UPDATE payment_allocations a SET tenant_id = COALESCE(p.tenant_id, d.tenant_id)
            FROM payments p
            LEFT JOIN contracts c ON c.id = p.contract_id
            LEFT JOIN lots l ON l.id = c.lot_id
            LEFT JOIN developments d ON d.id = l.development_id
            WHERE p.id = a.payment_id AND a.tenant_id IS NULL
              AND COALESCE(p.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "financial_events",
        "sql": """
            UPDATE financial_events e SET tenant_id = COALESCE(c.tenant_id, p.tenant_id, r.tenant_id, d.tenant_id)
            FROM financial_events x
            LEFT JOIN contracts c ON c.id = x.contract_id
            LEFT JOIN payments p ON p.id = x.payment_id
            LEFT JOIN receipts r ON r.id = x.receipt_id
            LEFT JOIN lots l ON l.id = c.lot_id
            LEFT JOIN developments d ON d.id = l.development_id
            WHERE e.id = x.id AND e.tenant_id IS NULL
              AND COALESCE(c.tenant_id, p.tenant_id, r.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "receivables",
        "sql": """
            UPDATE receivables r SET tenant_id = COALESCE(c.tenant_id, cl.tenant_id, d.tenant_id)
            FROM receivables x
            LEFT JOIN contracts c ON c.id = x.contract_id
            LEFT JOIN clients cl ON cl.id = x.client_id
            LEFT JOIN lots l ON l.id = c.lot_id
            LEFT JOIN developments d ON d.id = l.development_id
            WHERE r.id = x.id AND r.tenant_id IS NULL
              AND COALESCE(c.tenant_id, cl.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "documents",
        "sql": """
            UPDATE documents doc SET tenant_id = COALESCE(cl.tenant_id, c.tenant_id, l.tenant_id, d.tenant_id, u.tenant_id)
            FROM documents x
            LEFT JOIN clients cl ON cl.id = x.client_id
            LEFT JOIN contracts c ON c.id = x.contract_id
            LEFT JOIN lots l ON l.id = x.lot_id
            LEFT JOIN developments d ON d.id = l.development_id
            LEFT JOIN users u ON u.id = x.uploaded_by_id
            WHERE doc.id = x.id AND doc.tenant_id IS NULL
              AND COALESCE(cl.tenant_id, c.tenant_id, l.tenant_id, d.tenant_id, u.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "workflow_instances",
        "sql": """
            UPDATE workflow_instances w SET tenant_id = COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id, ou.tenant_id)
            FROM workflow_instances x
            LEFT JOIN developments d ON d.id = x.development_id
            LEFT JOIN lots l ON l.id = x.lot_id
            LEFT JOIN developments ld ON ld.id = l.development_id
            LEFT JOIN clients cl ON cl.id = x.client_id
            LEFT JOIN users ou ON ou.id = x.owner_id
            WHERE w.id = x.id AND w.tenant_id IS NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id, ou.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "workflow_transitions",
        "sql": """
            UPDATE workflow_transitions t SET tenant_id = w.tenant_id
            FROM workflow_instances w
            WHERE w.id = t.workflow_instance_id AND t.tenant_id IS NULL AND w.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "workflow_transition_documents",
        "sql": """
            UPDATE workflow_transition_documents d SET tenant_id = COALESCE(t.tenant_id, w.tenant_id)
            FROM workflow_transitions t
            JOIN workflow_instances w ON w.id = t.workflow_instance_id
            WHERE t.id = d.workflow_transition_id AND d.tenant_id IS NULL
              AND COALESCE(t.tenant_id, w.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "workflow_event_log",
        "sql": """
            UPDATE workflow_event_log e SET tenant_id = w.tenant_id
            FROM workflow_instances w
            WHERE e.aggregate_type = 'workflow_instance'
              AND w.id = e.aggregate_id
              AND e.tenant_id IS NULL
              AND w.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "commercial_contacts",
        "sql": """
            UPDATE commercial_contacts c SET tenant_id = COALESCE(ld.tenant_id, u.tenant_id)
            FROM commercial_contacts x
            LEFT JOIN leads ld ON ld.id = x.lead_id
            LEFT JOIN users u ON u.id = x.created_by_id
            WHERE c.id = x.id AND c.tenant_id IS NULL
              AND COALESCE(ld.tenant_id, u.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "commercial_follow_ups",
        "sql": """
            UPDATE commercial_follow_ups f SET tenant_id = COALESCE(ld.tenant_id, u.tenant_id)
            FROM commercial_follow_ups x
            LEFT JOIN leads ld ON ld.id = x.lead_id
            LEFT JOIN users u ON u.id = x.created_by_id
            WHERE f.id = x.id AND f.tenant_id IS NULL
              AND COALESCE(ld.tenant_id, u.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "commercial_agenda_events",
        "sql": """
            UPDATE commercial_agenda_events e SET tenant_id = COALESCE(a.tenant_id, ou.tenant_id, ld.tenant_id)
            FROM commercial_agenda_events x
            LEFT JOIN users a ON a.id = x.assigned_to_id
            LEFT JOIN leads ld ON ld.id = x.lead_id
            LEFT JOIN users ou ON ou.id = ld.owner_id
            WHERE e.id = x.id AND e.tenant_id IS NULL
              AND COALESCE(a.tenant_id, ou.tenant_id, ld.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "commercial_reminders",
        "sql": """
            UPDATE commercial_reminders r SET tenant_id = COALESCE(u.tenant_id, ld.tenant_id)
            FROM commercial_reminders x
            LEFT JOIN users u ON u.id = x.user_id
            LEFT JOIN leads ld ON ld.id = x.lead_id
            WHERE r.id = x.id AND r.tenant_id IS NULL
              AND COALESCE(u.tenant_id, ld.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "cash_sessions",
        "sql": """
            UPDATE cash_sessions s SET tenant_id = u.tenant_id
            FROM users u
            WHERE u.id = s.opened_by_id AND s.tenant_id IS NULL AND u.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "settlement_payments",
        "sql": """
            UPDATE settlement_payments p SET tenant_id = COALESCE(o.tenant_id, d.tenant_id)
            FROM settlement_obligations o
            LEFT JOIN developments d ON d.id = o.development_id
            WHERE o.id = p.settlement_id AND p.tenant_id IS NULL
              AND COALESCE(o.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "settlement_payment_attachments",
        "sql": """
            UPDATE settlement_payment_attachments a SET tenant_id = COALESCE(p.tenant_id, o.tenant_id)
            FROM settlement_payments p
            JOIN settlement_obligations o ON o.id = p.settlement_id
            WHERE p.id = a.payment_id AND a.tenant_id IS NULL
              AND COALESCE(p.tenant_id, o.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "development_obligation_payments",
        "sql": """
            UPDATE development_obligation_payments p SET tenant_id = COALESCE(o.tenant_id, d.tenant_id)
            FROM development_financial_obligations o
            LEFT JOIN developments d ON d.id = o.development_id
            WHERE o.id = p.obligation_id AND p.tenant_id IS NULL
              AND COALESCE(o.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "development_obligation_payment_attachments",
        "sql": """
            UPDATE development_obligation_payment_attachments a
            SET tenant_id = COALESCE(p.tenant_id, o.tenant_id)
            FROM development_obligation_payments p
            JOIN development_financial_obligations o ON o.id = p.obligation_id
            WHERE p.id = a.payment_id AND a.tenant_id IS NULL
              AND COALESCE(p.tenant_id, o.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "development_obligation_lot_events",
        "sql": """
            UPDATE development_obligation_lot_events e
            SET tenant_id = COALESCE(o.tenant_id, l.tenant_id, d.tenant_id)
            FROM development_obligation_lot_events x
            JOIN development_financial_obligations o ON o.id = x.obligation_id
            LEFT JOIN lots l ON l.id = x.lot_id
            LEFT JOIN developments d ON d.id = o.development_id
            WHERE e.id = x.id AND e.tenant_id IS NULL
              AND COALESCE(o.tenant_id, l.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "post_sale_services",
        "sql": """
            UPDATE post_sale_services s SET tenant_id = COALESCE(cl.tenant_id, l.tenant_id, d.tenant_id)
            FROM post_sale_services x
            LEFT JOIN clients cl ON cl.id = x.client_id
            LEFT JOIN lots l ON l.id = x.lot_id
            LEFT JOIN developments d ON d.id = l.development_id
            WHERE s.id = x.id AND s.tenant_id IS NULL
              AND COALESCE(cl.tenant_id, l.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "post_sale_charges",
        "sql": """
            UPDATE post_sale_charges c SET tenant_id = COALESCE(s.tenant_id, cl.tenant_id)
            FROM post_sale_services s
            LEFT JOIN clients cl ON cl.id = s.client_id
            WHERE s.id = c.service_id AND c.tenant_id IS NULL
              AND COALESCE(s.tenant_id, cl.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "post_sale_receipts",
        "sql": """
            UPDATE post_sale_receipts r SET tenant_id = COALESCE(c.tenant_id, s.tenant_id)
            FROM post_sale_charges c
            JOIN post_sale_services s ON s.id = c.service_id
            WHERE c.id = r.charge_id AND r.tenant_id IS NULL
              AND COALESCE(c.tenant_id, s.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "sale_documentation_items",
        "sql": """
            UPDATE sale_documentation_items i SET tenant_id = COALESCE(w.tenant_id, c.tenant_id, d.tenant_id)
            FROM sale_documentation_items x
            LEFT JOIN workflow_instances w ON w.id = x.workflow_instance_id
            LEFT JOIN contracts c ON c.id = x.contract_id
            LEFT JOIN lots l ON l.id = c.lot_id
            LEFT JOIN developments d ON d.id = l.development_id
            WHERE i.id = x.id AND i.tenant_id IS NULL
              AND COALESCE(w.tenant_id, c.tenant_id, d.tenant_id) IS NOT NULL
        """,
    },
    {
        "table": "sale_documentation_attachments",
        "sql": """
            UPDATE sale_documentation_attachments a SET tenant_id = i.tenant_id
            FROM sale_documentation_items i
            WHERE i.id = a.documentation_item_id AND a.tenant_id IS NULL AND i.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "sale_documentation_events",
        "sql": """
            UPDATE sale_documentation_events e SET tenant_id = i.tenant_id
            FROM sale_documentation_items i
            WHERE i.id = e.documentation_item_id AND e.tenant_id IS NULL AND i.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "approval_requests",
        "sql": """
            UPDATE approval_requests r SET tenant_id = u.tenant_id
            FROM users u
            WHERE u.id = r.requested_by_id AND r.tenant_id IS NULL AND u.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "approval_request_steps",
        "sql": """
            UPDATE approval_request_steps s SET tenant_id = r.tenant_id
            FROM approval_requests r
            WHERE r.id = s.request_id AND s.tenant_id IS NULL AND r.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "approval_decisions",
        "sql": """
            UPDATE approval_decisions d SET tenant_id = derived.tid
            FROM (
              SELECT d2.id, COALESCE(r.tenant_id, u.tenant_id) AS tid
              FROM approval_decisions d2
              JOIN approval_requests r ON r.id = d2.request_id
              LEFT JOIN users u ON u.id = d2.actor_id
              WHERE d2.tenant_id IS NULL
            ) derived
            WHERE d.id = derived.id AND derived.tid IS NOT NULL AND d.tenant_id IS NULL
        """,
    },
    {
        "table": "approval_executions",
        "sql": """
            UPDATE approval_executions e SET tenant_id = r.tenant_id
            FROM approval_requests r
            WHERE r.id = e.request_id AND e.tenant_id IS NULL AND r.tenant_id IS NOT NULL
        """,
    },
    {
        "table": "audit_logs",
        "sql": """
            UPDATE audit_logs a SET tenant_id = COALESCE(
                u.tenant_id,
                CASE
                  WHEN a.entity_name = 'lead' THEN (SELECT tenant_id FROM leads WHERE id = a.entity_id)
                  WHEN a.entity_name = 'lot' THEN (SELECT tenant_id FROM lots WHERE id = a.entity_id)
                  WHEN a.entity_name = 'contract' THEN (SELECT tenant_id FROM contracts WHERE id = a.entity_id)
                  WHEN a.entity_name = 'client' THEN (SELECT tenant_id FROM clients WHERE id = a.entity_id)
                  WHEN a.entity_name = 'payment' THEN (SELECT tenant_id FROM payments WHERE id = a.entity_id)
                  WHEN a.entity_name = 'receipt' THEN (SELECT tenant_id FROM receipts WHERE id = a.entity_id)
                  WHEN a.entity_name = 'workflow_instance' THEN (
                    SELECT tenant_id FROM workflow_instances WHERE id = a.entity_id
                  )
                  WHEN a.entity_name = 'reservation' THEN (
                    SELECT tenant_id FROM reservations WHERE id = a.entity_id
                  )
                  ELSE NULL
                END
            )
            WHERE a.tenant_id IS NULL
              AND COALESCE(a.entity_name, '') <> 'business_invariant'
              AND (
                u.tenant_id IS NOT NULL OR a.entity_name IN (
                  'lead','lot','contract','client','payment','receipt','workflow_instance','reservation'
                )
              )
            FROM users u
            WHERE u.id = a.user_id
        """,
    },
]

# Fix audit_logs SQL - the FROM/WHERE order is wrong. Rewrite as proper UPDATE.
APPLY_STEPS = [s for s in APPLY_STEPS if s["table"] != "audit_logs"] + [
    {
        "table": "audit_logs",
        "sql": """
            UPDATE audit_logs a SET tenant_id = derived.tid
            FROM (
              SELECT a2.id,
                     COALESCE(
                       u.tenant_id,
                       CASE
                         WHEN a2.entity_name = 'lead' THEN (SELECT tenant_id FROM leads WHERE id = a2.entity_id)
                         WHEN a2.entity_name = 'lot' THEN (SELECT tenant_id FROM lots WHERE id = a2.entity_id)
                         WHEN a2.entity_name = 'contract' THEN (SELECT tenant_id FROM contracts WHERE id = a2.entity_id)
                         WHEN a2.entity_name = 'client' THEN (SELECT tenant_id FROM clients WHERE id = a2.entity_id)
                         WHEN a2.entity_name = 'payment' THEN (SELECT tenant_id FROM payments WHERE id = a2.entity_id)
                         WHEN a2.entity_name = 'receipt' THEN (SELECT tenant_id FROM receipts WHERE id = a2.entity_id)
                         WHEN a2.entity_name = 'workflow_instance' THEN (
                           SELECT tenant_id FROM workflow_instances WHERE id = a2.entity_id
                         )
                         WHEN a2.entity_name = 'reservation' THEN (
                           SELECT tenant_id FROM reservations WHERE id = a2.entity_id
                         )
                         ELSE NULL
                       END
                     ) AS tid
              FROM audit_logs a2
              LEFT JOIN users u ON u.id = a2.user_id
              WHERE a2.tenant_id IS NULL
                AND COALESCE(a2.entity_name, '') <> 'business_invariant'
            ) derived
            WHERE a.id = derived.id AND derived.tid IS NOT NULL AND a.tenant_id IS NULL
        """,
    }
]

ROLLBACK_TABLES: tuple[str, ...] = tuple(s["table"] for s in APPLY_STEPS)
