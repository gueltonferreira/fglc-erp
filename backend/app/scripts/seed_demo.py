"""Seed de demonstração — Empreendimento Vila Cumbula.

Cria um conjunto de dados coerente e realista para demonstrar o FGLC ERP
ponta-a-ponta. Todos os dados têm contexto (nada é aleatório):

- 1 empreendimento: Vila Cumbula (Matola, Maputo)
- 759 lotes: parcelamento em grelha (quadras), com geometria GIS por lote
- 5 clientes
- 5 leads (parte convertidos em clientes, parte em pipeline)
- 3 negócios (instâncias do workflow ``sale_lot``, com histórico de transições)
- 2 contratos (1 à vista quitado, 1 a prestações activo)
- 4 pagamentos (3 liquidados, 1 pendente)
- 2 reservas (1 ligada a negócio, 1 avulsa)

O dashboard é calculado dinamicamente a partir destes dados, pelo que fica
actualizado automaticamente após o seed.

Idempotente: se o empreendimento Vila Cumbula já existir, o script não faz nada.

Execução:
    python -m app.scripts.seed_demo
"""

import asyncio
import math
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.crm import Lead
from app.models.real_estate import (
    Client,
    Contract,
    Development,
    Lot,
    Payment,
    Reservation,
)
from app.models.user import User
from app.models.workflow import WorkflowInstance, WorkflowTransition
from app.modules.crm.constants import LeadOrigin, LeadStatus
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import (
    SALE_LOT_MAIN_PATH,
    SaleLotState,
)

DEV_CODE = "VC"
DEV_NAME = "Vila Cumbula"
LOTS_TOTAL = 759
LOTS_PER_BLOCK = 30
LOTS_PER_ROW = 6
BLOCK_COLS = 5
GAP = 4.0
ROAD = 12.0

# Perfis de lote por quadra (largura m, profundidade m, preço/m² MT).
# A área do lote corresponde exactamente ao polígono desenhado no mapa.
TIERS: list[tuple[float, float, Decimal]] = [
    (15.0, 25.0, Decimal("45000")),  # padrão   -> 375 m²
    (20.0, 30.0, Decimal("65000")),  # premium  -> 600 m²
    (12.0, 22.0, Decimal("38000")),  # compacto -> 264 m²
    (18.0, 28.0, Decimal("55000")),  # amplo    -> 504 m²
]

# Índices (0-based) de lotes com estado especial, escolhidos para os negócios.
IDX_SOLD = 34          # Negócio A (venda à vista, quitada)
IDX_IN_PAYMENT = 68    # Negócio B (a prestações, em pagamento)
IDX_RESERVED_DEAL = 102  # Negócio C (reserva formalizada)
IDX_RESERVED_SOLO = 145  # Reserva avulsa
IDX_BLOCKED = {210, 330, 455, 588, 700}  # áreas de infra-estrutura/verdes


def _now() -> datetime:
    return datetime.now(UTC)


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _round(value: float) -> float:
    return round(value, 2)


def _blocks_layout() -> list[int]:
    """Devolve o nº de lotes por quadra (últ. quadra com o remanescente)."""
    num_blocks = math.ceil(LOTS_TOTAL / LOTS_PER_BLOCK)
    counts = [LOTS_PER_BLOCK] * num_blocks
    counts[-1] = LOTS_TOTAL - LOTS_PER_BLOCK * (num_blocks - 1)
    return counts


def _build_lots(development_id) -> list[Lot]:
    """Gera 759 lotes numa grelha de quadras com geometria GIS por lote."""
    lots: list[Lot] = []
    global_index = 0
    cursor_x = 0.0
    cursor_y = 0.0
    row_max_height = 0.0

    for block_index, count in enumerate(_blocks_layout()):
        width, depth, price_per_m2 = TIERS[block_index % len(TIERS)]
        block_label = f"Q{block_index + 1:02d}"
        rows = math.ceil(count / LOTS_PER_ROW)
        area = Decimal(str(width * depth))
        price = _q2(area * price_per_m2)

        for i in range(count):
            col = i % LOTS_PER_ROW
            row = i // LOTS_PER_ROW
            x0 = cursor_x + col * (width + GAP)
            y0 = cursor_y + row * (depth + GAP)
            ring = [
                [_round(x0), _round(y0)],
                [_round(x0 + width), _round(y0)],
                [_round(x0 + width), _round(y0 + depth)],
                [_round(x0), _round(y0 + depth)],
                [_round(x0), _round(y0)],
            ]
            centroid = [_round(x0 + width / 2), _round(y0 + depth / 2)]
            lot_seq = i + 1
            code = f"VC-{block_label}-{lot_seq:03d}"

            status = "available"
            if global_index == IDX_SOLD:
                status = "sold"
            elif global_index == IDX_IN_PAYMENT:
                status = "in_payment"
            elif global_index in (IDX_RESERVED_DEAL, IDX_RESERVED_SOLO):
                status = "reserved"
            elif global_index in IDX_BLOCKED:
                status = "blocked"

            lots.append(
                Lot(
                    development_id=development_id,
                    lot_number=f"{lot_seq:03d}",
                    block=block_label,
                    lot_type="residential",
                    width=Decimal(str(width)),
                    length=Decimal(str(depth)),
                    area=area,
                    price=price,
                    status=status,
                    registry_number=code,
                    coordinates={
                        "geometry": {"type": "Polygon", "coordinates": [ring]},
                        "centroid": centroid,
                        "width": width,
                        "length": depth,
                    },
                    notes=None,
                )
            )
            global_index += 1

        block_width = LOTS_PER_ROW * (width + GAP)
        block_height = rows * (depth + GAP)
        cursor_x += block_width + ROAD
        row_max_height = max(row_max_height, block_height)
        if (block_index + 1) % BLOCK_COLS == 0:
            cursor_x = 0.0
            cursor_y += row_max_height + ROAD
            row_max_height = 0.0

    return lots


def _overall_bounds(lots: list[Lot]) -> dict[str, float]:
    xs: list[float] = []
    ys: list[float] = []
    for lot in lots:
        ring = lot.coordinates["geometry"]["coordinates"][0]
        xs.extend(p[0] for p in ring)
        ys.extend(p[1] for p in ring)
    return {"minX": min(xs), "minY": min(ys), "maxX": max(xs), "maxY": max(ys)}


async def _load_users(db: AsyncSession) -> dict[str, User]:
    result = await db.execute(select(User))
    users = {u.email: u for u in result.scalars().all()}
    return users


def _pick(users: dict[str, User], email: str) -> User | None:
    return users.get(email) or users.get("admin@fglc.com")


def _make_transitions(
    instance: WorkflowInstance,
    *,
    upto_state: str,
    start: datetime,
    step_days: int,
    seller_id,
    manager_id,
) -> list[WorkflowTransition]:
    """Cria o histórico de transições do lead até ao estado actual."""
    end = SALE_LOT_MAIN_PATH.index(upto_state)
    path = SALE_LOT_MAIN_PATH[: end + 1]
    transitions: list[WorkflowTransition] = []
    for step, (from_state, to_state) in enumerate(zip(path, path[1:]), start=1):
        when = start + timedelta(days=step_days * step)
        # Estados comerciais -> comercial; financeiros/entrega -> gerente.
        financial = SALE_LOT_MAIN_PATH.index(to_state) >= SALE_LOT_MAIN_PATH.index(
            SaleLotState.ENTRADA_RECEBIDA
        )
        transitions.append(
            WorkflowTransition(
                workflow_instance_id=instance.id,
                from_state=from_state,
                to_state=to_state,
                user_id=manager_id if financial else seller_id,
                transitioned_at=when,
                observations=f"Transição para «{to_state}».",
            )
        )
    return transitions


async def seed_demo() -> None:
    async with AsyncSessionLocal() as db:
        from sqlalchemy import or_

        existing = await db.execute(
            select(Development).where(
                Development.deleted_at.is_(None),
                or_(Development.code == DEV_CODE, Development.name.ilike(DEV_NAME)),
            )
        )
        if existing.scalar_one_or_none() is not None:
            print(
                f"Seed de demonstração ignorado — empreendimento de produção "
                f"({DEV_NAME}) já existe. Use apenas dados oficiais."
            )
            return

        users = await _load_users(db)
        seller = _pick(users, "comercial@fglc.com")
        manager = _pick(users, "gerente@fglc.com")
        seller_id = seller.id if seller else None
        manager_id = manager.id if manager else None

        now = _now()

        # 1) Empreendimento --------------------------------------------------
        from app.services.development_service import DevelopmentService

        await DevelopmentService.enable_system_create(db)
        development = Development(
            code=DEV_CODE,
            name=DEV_NAME,
            description=(
                "Loteamento residencial da Vila Cumbula com 759 lotes "
                "distribuídos por quadras, com infra-estruturas e áreas verdes."
            ),
            address="Estrada Nacional N4, Vila Cumbula",
            city="Matola",
            province="Maputo",
            country="Moçambique",
            total_area=Decimal("450000.00"),
            status="selling",
            start_date=date(2025, 1, 15),
            expected_end_date=date(2027, 12, 31),
            is_active=True,
        )
        db.add(development)
        await db.flush()

        # 2) Lotes -----------------------------------------------------------
        lots = _build_lots(development.id)
        development.gis_config = {
            "bounds": _overall_bounds(lots),
            "unit": "m",
            "grid": True,
            "crs": "EPSG:32737",
            "zone": 37,
            "southern": True,
            "origin_utm": [455335.496, 7116713.946],
            "anchor": {"lat": -25.969, "lng": 32.589},
        }
        from app.models.development_map import DevelopmentMap

        db.add(
            DevelopmentMap(
                development_id=development.id,
                name="Mapa Oficial — Vila Cumbula",
                source_type="seed",
                lot_match_field="registry_number",
                imported_at=datetime.now(UTC),
                notes="Parcelamento gerado a partir do layout oficial (demo).",
            )
        )
        db.add_all(lots)
        await db.flush()

        lot_sold = lots[IDX_SOLD]
        lot_in_payment = lots[IDX_IN_PAYMENT]
        lot_reserved_deal = lots[IDX_RESERVED_DEAL]
        lot_reserved_solo = lots[IDX_RESERVED_SOLO]

        # 3) Clientes --------------------------------------------------------
        clients = [
            Client(
                client_number="CLI-0001",
                full_name="João Baptista Nunes",
                document_type="BI",
                document_number="0045123780123",
                tax_number="1045123783",
                email="joao.nunes@gmail.com",
                phone="+258 84 311 8442",
                address="Avenida Julius Nyerere, 45",
                city="Maputo",
                province="Maputo",
                country="Moçambique",
                notes="Comprou lote à vista na Vila Cumbula.",
                is_active=True,
            ),
            Client(
                client_number="CLI-0002",
                full_name="Maria da Conceição Fernandes",
                document_type="BI",
                document_number="0067215540238",
                tax_number="1067215547",
                email="maria.fernandes@outlook.com",
                phone="+258 85 277 4903",
                address="Bairro Costa do Sol, Via S8",
                city="Maputo",
                province="Maputo",
                country="Moçambique",
                notes="Aquisição a prestações (24 meses).",
                is_active=True,
            ),
            Client(
                client_number="CLI-0003",
                full_name="Construções Metical, Lda.",
                document_type="NIF",
                document_number="5417036201",
                tax_number="5417036201",
                email="geral@construcoesmetical.co.mz",
                phone="+258 21 344 7810",
                address="Avenida 25 de Setembro, 112",
                city="Maputo",
                province="Maputo",
                country="Moçambique",
                notes="Empresa — reserva de lote para projecto habitacional.",
                is_active=True,
            ),
            Client(
                client_number="CLI-0004",
                full_name="Ana Paula dos Santos",
                document_type="BI",
                document_number="0092384710456",
                tax_number="1092384710",
                email="ana.santos@gmail.com",
                phone="+258 84 455 3217",
                address="Bairro Polana Caniço, Rua 12",
                city="Maputo",
                province="Maputo",
                country="Moçambique",
                notes="Reserva formalizada, aguarda pagamento de entrada.",
                is_active=True,
            ),
            Client(
                client_number="CLI-0005",
                full_name="Carlos Alberto Mendes",
                document_type="BI",
                document_number="0031198420333",
                tax_number="1031198425",
                email="carlos.mendes@gmail.com",
                phone="+258 86 320 9654",
                address="Bairro Sommerschield, Rua da Paz",
                city="Maputo",
                province="Maputo",
                country="Moçambique",
                notes="Cliente walk-in, em prospecção.",
                is_active=True,
            ),
        ]
        db.add_all(clients)
        await db.flush()
        c_joao, c_maria, c_metical, c_ana, _c_carlos = clients

        # 4) Leads -----------------------------------------------------------
        leads = [
            Lead(
                lead_number="LEAD-0001",
                full_name="João Baptista Nunes",
                email="joao.nunes@gmail.com",
                phone="+258 84 311 8442",
                origin=LeadOrigin.REFERRAL,
                interest="Lote residencial premium, pagamento à vista.",
                budget=Decimal("40000000.00"),
                status=LeadStatus.CONVERTED,
                development_id=development.id,
                owner_id=seller_id,
                client_id=c_joao.id,
                converted_at=now - timedelta(days=170),
                notes="Convertido — negócio concluído.",
            ),
            Lead(
                lead_number="LEAD-0002",
                full_name="Maria da Conceição Fernandes",
                email="maria.fernandes@outlook.com",
                phone="+258 85 277 4903",
                origin=LeadOrigin.WEBSITE,
                interest="Lote residencial, financiamento a prestações.",
                budget=Decimal("20000000.00"),
                status=LeadStatus.CONVERTED,
                development_id=development.id,
                owner_id=seller_id,
                client_id=c_maria.id,
                converted_at=now - timedelta(days=95),
                notes="Convertido — contrato a prestações activo.",
            ),
            Lead(
                lead_number="LEAD-0003",
                full_name="Ana Paula dos Santos",
                email="ana.santos@gmail.com",
                phone="+258 84 455 3217",
                origin=LeadOrigin.WALK_IN,
                interest="Lote residencial padrão.",
                budget=Decimal("18000000.00"),
                status=LeadStatus.RESERVATION,
                development_id=development.id,
                owner_id=seller_id,
                client_id=c_ana.id,
                converted_at=now - timedelta(days=20),
                notes="Reserva formalizada na Vila Cumbula.",
            ),
            Lead(
                lead_number="LEAD-0004",
                full_name="Pedro Miguel Sousa",
                email="pedro.sousa@gmail.com",
                phone="+258 87 566 2108",
                origin=LeadOrigin.SOCIAL_MEDIA,
                interest="Lote de esquina, ainda a avaliar orçamento.",
                budget=Decimal("30000000.00"),
                status=LeadStatus.NEGOTIATION,
                development_id=development.id,
                owner_id=seller_id,
                notes="Em negociação — visita realizada.",
            ),
            Lead(
                lead_number="LEAD-0005",
                full_name="Teresa Neto Cardoso",
                email="teresa.cardoso@gmail.com",
                phone="+258 82 743 1590",
                origin=LeadOrigin.PHONE,
                interest="Pedido de informação sobre lotes disponíveis.",
                budget=Decimal("15000000.00"),
                status=LeadStatus.NEW,
                development_id=development.id,
                owner_id=seller_id,
                notes="Novo lead — primeiro contacto por telefone.",
            ),
        ]
        db.add_all(leads)
        await db.flush()
        lead_joao, lead_maria, lead_ana, _lead_pedro, _lead_teresa = leads

        # 5) Negócios (workflow) + Contratos + Pagamentos --------------------
        transitions: list[WorkflowTransition] = []

        # --- Negócio A: venda à vista, quitada (lote vendido) ---
        deal_a = WorkflowInstance(
            reference_number="WF-2026-0001",
            workflow_type=SALE_LOT_DEFINITION.code,
            current_state=SaleLotState.COMPLETED,
            version=1,
            subject_type="lead",
            subject_id=lead_joao.id,
            lead_id=lead_joao.id,
            client_id=c_joao.id,
            lot_id=lot_sold.id,
            development_id=development.id,
            owner_id=manager_id,
            started_by_id=seller_id,
            completed_at=now - timedelta(days=30),
            context_json={"sale_modality": "cash"},
        )
        db.add(deal_a)
        await db.flush()

        contract_a = Contract(
            contract_number="CT-2026-0001",
            client_id=c_joao.id,
            lot_id=lot_sold.id,
            seller_id=seller_id,
            contract_date=(now - timedelta(days=150)).date(),
            total_amount=lot_sold.price,
            down_payment=lot_sold.price,
            installment_count=1,
            status="paid_off",
            sale_modality="cash",
            signed_at=now - timedelta(days=150),
            notes="Venda à vista — pagamento único por transferência bancária.",
            workflow_instance_id=deal_a.id,
        )
        db.add(contract_a)
        await db.flush()
        deal_a.contract_id = contract_a.id

        payment_a1 = Payment(
            contract_id=contract_a.id,
            payment_number="PG-2026-0001",
            installment_number=None,
            due_date=(now - timedelta(days=150)).date(),
            paid_at=now - timedelta(days=149),
            original_amount=lot_sold.price,
            amount_due=lot_sold.price,
            current_balance=Decimal("0.00"),
            amount_paid=lot_sold.price,
            payment_method="bank_transfer",
            bank_reference="BAI-2026-778451",
            status="paid",
            notes="Pagamento integral (venda à vista).",
        )
        db.add(payment_a1)

        transitions += _make_transitions(
            deal_a,
            upto_state=SaleLotState.COMPLETED,
            start=now - timedelta(days=210),
            step_days=18,
            seller_id=seller_id,
            manager_id=manager_id,
        )

        # --- Negócio B: a prestações, em pagamento ---
        deal_b = WorkflowInstance(
            reference_number="WF-2026-0002",
            workflow_type=SALE_LOT_DEFINITION.code,
            current_state=SaleLotState.IN_PAYMENT,
            version=1,
            subject_type="lead",
            subject_id=lead_maria.id,
            lead_id=lead_maria.id,
            client_id=c_maria.id,
            lot_id=lot_in_payment.id,
            development_id=development.id,
            owner_id=manager_id,
            started_by_id=seller_id,
            context_json={"sale_modality": "installment"},
        )
        db.add(deal_b)
        await db.flush()

        total_b = lot_in_payment.price
        down_b = _q2(total_b * Decimal("0.30"))
        monthly_b = _q2((total_b - down_b) / Decimal(24))

        contract_b = Contract(
            contract_number="CT-2026-0002",
            client_id=c_maria.id,
            lot_id=lot_in_payment.id,
            seller_id=seller_id,
            contract_date=(now - timedelta(days=80)).date(),
            total_amount=total_b,
            down_payment=down_b,
            installment_count=24,
            status="active",
            sale_modality="installment",
            signed_at=now - timedelta(days=80),
            notes="Contrato a 24 prestações mensais com entrada de 30%.",
            workflow_instance_id=deal_b.id,
        )
        db.add(contract_b)
        await db.flush()
        deal_b.contract_id = contract_b.id

        payment_b_entry = Payment(
            contract_id=contract_b.id,
            payment_number="PG-2026-0002",
            installment_number=None,
            due_date=(now - timedelta(days=80)).date(),
            paid_at=now - timedelta(days=79),
            original_amount=down_b,
            amount_due=down_b,
            current_balance=Decimal("0.00"),
            amount_paid=down_b,
            payment_method="bank_transfer",
            bank_reference="BFA-2026-114203",
            status="paid",
            notes="Entrada (30%).",
        )
        payment_b_i1 = Payment(
            contract_id=contract_b.id,
            payment_number="PG-2026-0003",
            installment_number=1,
            due_date=(now - timedelta(days=50)).date(),
            paid_at=now - timedelta(days=49),
            original_amount=monthly_b,
            amount_due=monthly_b,
            current_balance=Decimal("0.00"),
            amount_paid=monthly_b,
            payment_method="multicaixa",
            bank_reference="MCX-2026-330871",
            status="paid",
            notes="1.ª prestação.",
        )
        payment_b_i2 = Payment(
            contract_id=contract_b.id,
            payment_number="PG-2026-0004",
            installment_number=2,
            due_date=(now + timedelta(days=10)).date(),
            paid_at=None,
            original_amount=monthly_b,
            amount_due=monthly_b,
            current_balance=monthly_b,
            amount_paid=Decimal("0.00"),
            payment_method=None,
            bank_reference=None,
            status="pending",
            notes="2.ª prestação (a vencer).",
        )
        db.add_all([payment_b_entry, payment_b_i1, payment_b_i2])

        transitions += _make_transitions(
            deal_b,
            upto_state=SaleLotState.IN_PAYMENT,
            start=now - timedelta(days=120),
            step_days=15,
            seller_id=seller_id,
            manager_id=manager_id,
        )

        # --- Negócio C: reserva formalizada ---
        deal_c = WorkflowInstance(
            reference_number="WF-2026-0003",
            workflow_type=SALE_LOT_DEFINITION.code,
            current_state=SaleLotState.RESERVATION,
            version=1,
            subject_type="lead",
            subject_id=lead_ana.id,
            lead_id=lead_ana.id,
            client_id=c_ana.id,
            lot_id=lot_reserved_deal.id,
            development_id=development.id,
            owner_id=manager_id,
            started_by_id=seller_id,
            context_json={"stage": "reservation"},
        )
        db.add(deal_c)
        await db.flush()

        transitions += _make_transitions(
            deal_c,
            upto_state=SaleLotState.RESERVATION,
            start=now - timedelta(days=25),
            step_days=6,
            seller_id=seller_id,
            manager_id=manager_id,
        )

        db.add_all(transitions)

        # 6) Reservas --------------------------------------------------------
        reservations = [
            Reservation(
                reservation_number="RES-0001",
                client_id=c_ana.id,
                lot_id=lot_reserved_deal.id,
                lead_id=lead_ana.id,
                workflow_instance_id=deal_c.id,
                seller_id=seller_id,
                valid_until=(now + timedelta(days=15)).date(),
                status="active",
                notes="Reserva ligada ao negócio WF-2026-0003.",
            ),
            Reservation(
                reservation_number="RES-0002",
                client_id=c_metical.id,
                lot_id=lot_reserved_solo.id,
                lead_id=None,
                workflow_instance_id=None,
                seller_id=seller_id,
                valid_until=(now + timedelta(days=25)).date(),
                status="active",
                notes="Reserva avulsa — cliente empresarial.",
            ),
        ]
        db.add_all(reservations)

        await db.commit()

        print("Seed de demonstração concluído com sucesso:")
        print(f"  Empreendimento : {DEV_NAME} ({DEV_CODE})")
        print(f"  Lotes          : {len(lots)} (1 vendido, 1 em pagamento, 2 reservados, {len(IDX_BLOCKED)} bloqueados)")
        print(f"  Clientes       : {len(clients)}")
        print(f"  Leads          : {len(leads)}")
        print("  Negócios       : 3 (1 concluído, 1 em pagamento, 1 em reserva)")
        print("  Contratos      : 2 | Pagamentos: 4 (3 liquidados, 1 pendente) | Reservas: 2")


if __name__ == "__main__":
    asyncio.run(seed_demo())
