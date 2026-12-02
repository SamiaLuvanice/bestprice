"""Spec 0065: o dashboard lê só o necessário, com número fixo de consultas."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, delete, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from alembic import command
from app.db import Base
from app.products import routes
from app.products.models import (
    PriceAlert,
    PriceHistory,
    Product,
    ProductEvent,
    TrackedProduct,
    User,
)
from app.products.service import tracked_response

NOW = datetime(2030, 1, 2, 12, tzinfo=UTC)
# Unique listing IDs and e-mails: the PostgreSQL database is shared between tests and runs.
RUN = uuid4().hex[:8]
LISTING = count(1)


@pytest.fixture(params=["sqlite", "postgresql"])
def engine(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    class Clock:
        @staticmethod
        def now(_zone: object) -> datetime:
            return NOW

    monkeypatch.setattr(routes, "datetime", Clock)
    if request.param == "sqlite":
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(engine)
    else:
        test_url = os.environ.get("TEST_DATABASE_URL")
        if not test_url:
            pytest.skip("TEST_DATABASE_URL não configurada para integração PostgreSQL")
        monkeypatch.setenv("DATABASE_URL", test_url)
        command.upgrade(Config("alembic.ini"), "head")
        engine = create_engine(test_url.replace("postgresql://", "postgresql+psycopg://", 1))
    yield engine
    engine.dispose()


def new_user(session: Session, email: str) -> User:
    user = User(email=f"{RUN}-{email}", password_hash="teste")
    session.add(user)
    session.flush()
    return user


def track(
    session: Session, user: User, number: int, *,
    prices: tuple[str, ...] = ("100.00",), changed_minutes_ago: int | None = None,
    active_minutes_ago: int = 600, observed_minutes_ago: int = 5, active: bool = True,
) -> TrackedProduct:
    """Cria produto com histórico `prices` (o último é o atual) e o vínculo de `user`."""
    listing = f"{int(RUN, 16) % 10**9:09d}{next(LISTING):06d}"
    product = Product(
        external_id=f"MLB{listing}", title=f"Produto {number:02d}",
        canonical_url=f"https://produto.mercadolivre.com.br/MLB-{listing}-teste-_JM",
        current_price=Decimal(prices[-1]), currency="BRL", price_context="mlb_marketplace_unit",
        availability="available", lookup_status="located", last_attempt_status="ok",
        last_attempt_at=NOW - timedelta(minutes=observed_minutes_ago),
        last_success_at=NOW - timedelta(minutes=observed_minutes_ago),
        last_price_observed_at=NOW - timedelta(minutes=observed_minutes_ago),
        price_changed_at=None if changed_minutes_ago is None else NOW - timedelta(minutes=changed_minutes_ago),
    )
    session.add(product)
    session.flush()
    for index, price in enumerate(prices):
        captured = NOW - timedelta(minutes=(changed_minutes_ago or 1) + len(prices) - 1 - index)
        session.add(PriceHistory(product_id=product.id, price=Decimal(price), currency="BRL", captured_at=captured))
    tracked = TrackedProduct(
        user_id=user.id, product_id=product.id, active=active,
        active_since=NOW - timedelta(minutes=active_minutes_ago, seconds=number),
    )
    session.add(tracked)
    session.flush()
    return tracked


def add_event(session: Session, tracked: TrackedProduct, minutes_ago: int, value: str) -> None:
    session.add(ProductEvent(
        product_id=tracked.product_id, type="price_changed",
        previous_value="100.00", current_value=value,
        observed_at=NOW - timedelta(minutes=minutes_ago),
    ))


@contextmanager
def count_queries(engine: Engine) -> Iterator[list[str]]:
    statements: list[str] = []

    def record(_conn, _cursor, statement, _params, _context, _many) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


def populate(session: Session, user: User, size: int, offset: int = 0) -> list[TrackedProduct]:
    rows = []
    for number in range(offset + 1, offset + size + 1):
        tracked = track(session, user, number, prices=("100.00", "90.00"), changed_minutes_ago=30)
        session.add(PriceAlert(tracked_product_id=tracked.id, target_price=Decimal("95.00")))
        add_event(session, tracked, number, "90.00")
        rows.append(tracked)
    session.commit()
    return rows


def dashboard_queries(engine: Engine, size: int) -> int:
    with Session(engine) as session:
        user_id = new_user(session, f"pessoa{size}@example.com").id
        populate(session, session.get(User, user_id), size, offset=size * 100)
        session.expunge_all()
        user = session.get(User, user_id)
        with count_queries(engine) as statements:
            routes.get_dashboard(user, session)
        return len(statements)


def test_query_count_does_not_grow_with_trackings(engine: Engine) -> None:
    small = dashboard_queries(engine, 3)
    large = dashboard_queries(engine, 25)
    assert small == large
    assert large <= 10


def test_dashboard_never_materializes_price_history(engine: Engine) -> None:
    loaded: list[object] = []

    def remember(target: object, _context: object) -> None:
        loaded.append(target)

    event.listen(PriceHistory, "load", remember)
    try:
        with Session(engine) as session:
            user_id = new_user(session, "historico@example.com").id
            populate(session, session.get(User, user_id), 22)
            session.expunge_all()
            dashboard = routes.get_dashboard(session.get(User, user_id), session)
    finally:
        event.remove(PriceHistory, "load", remember)
    assert loaded == []
    card = dashboard.tracked_products.items[0].product
    assert (card.current_price, card.previous_price, card.min_price, card.max_price) == (
        Decimal("90.00"), Decimal("100.00"), Decimal("90.00"), Decimal("100.00"),
    )
    assert (card.absolute_change, card.percentage_change) == (Decimal("-10.00"), Decimal("-10.00"))


def test_page_holds_twenty_cards_and_cursor_reaches_the_next(engine: Engine) -> None:
    with Session(engine) as session:
        user = new_user(session, "pagina@example.com")
        rows = populate(session, user, 25)
        ordered = sorted(rows, key=lambda row: (row.active_since, row.id), reverse=True)
        expected = [row.id for row in ordered]
        dashboard = routes.get_dashboard(user, session)
        page = dashboard.tracked_products
        assert [card.id for card in page.items] == expected[:20]
        assert page.next_cursor is not None
        rest = routes.list_tracking(user, session, limit=20, cursor=page.next_cursor)
        assert [card.id for card in rest["items"]] == expected[20:]


def test_indicators_and_opportunities_beyond_first_page(engine: Engine) -> None:
    with Session(engine) as session:
        user = new_user(session, "indicadores@example.com")
        stranger = new_user(session, "outra@example.com")
        # 22 vínculos recentes sem queda ocupam a primeira página.
        for number in range(1, 23):
            track(session, user, number, active_minutes_ago=60)
        # Oportunidades fora da primeira página (vínculos mais antigos).
        drops = {
            30: ("100.00", "70.00", 10),   # -30.00%
            31: ("100.00", "80.00", 20),   # -20.00%, mudança mais recente
            32: ("100.00", "80.00", 40),   # -20.00%, mudança mais antiga
            33: ("100.00", "95.00", 50),   # -5.00%
            34: ("100.00", "99.00", 55),   # -1.00%
            35: ("100.00", "99.50", 58),   # -0.50%, sexta: só conta
        }
        drop_rows = {}
        for number, (before, after, minutes) in drops.items():
            drop_rows[number] = track(
                session, user, number, prices=(before, after), changed_minutes_ago=minutes, active_minutes_ago=600,
            )
        # Não são oportunidades.
        track(session, user, 40, prices=("100000.00", "99999.99"), changed_minutes_ago=30)  # arredonda a 0.00%
        track(session, user, 41, prices=("100.00", "50.00"), changed_minutes_ago=30, observed_minutes_ago=10_000)  # stale
        track(session, user, 42, prices=("100.00", "50.00"), changed_minutes_ago=30, active_minutes_ago=20)  # antes do vínculo
        track(session, user, 43, prices=("100.00", "50.00"), changed_minutes_ago=25 * 60, active_minutes_ago=30 * 60)  # > 24 h
        track(session, user, 44, prices=("100.00", "120.00"), changed_minutes_ago=30)  # alta
        track(session, user, 45, prices=("100.00", "50.00"), changed_minutes_ago=30, active=False)  # inativo
        # Alertas: habilitado e atingido, habilitado acima, desabilitado e atingido, de vínculo inativo.
        session.add_all([
            PriceAlert(tracked_product_id=drop_rows[30].id, target_price=Decimal("75.00")),
            PriceAlert(tracked_product_id=drop_rows[31].id, target_price=Decimal("50.00")),
            PriceAlert(tracked_product_id=drop_rows[32].id, target_price=Decimal("90.00"), enabled=False),
        ])
        # Dados de outra pessoa não contam.
        foreign = track(session, stranger, 50, prices=("100.00", "10.00"), changed_minutes_ago=5)
        session.add(PriceAlert(tracked_product_id=foreign.id, target_price=Decimal("20.00")))
        session.commit()

        dashboard = routes.get_dashboard(user, session)
        assert dashboard.summary.tracked_count == 22 + 6 + 5
        assert dashboard.summary.price_drop_count == 6
        assert dashboard.summary.active_alert_count == 2
        assert dashboard.summary.target_reached_count == 1
        assert [card.product.title for card in dashboard.opportunities] == [
            "Produto 30", "Produto 31", "Produto 32", "Produto 33", "Produto 34",
        ]
        assert [card.id for card in dashboard.opportunities] == [drop_rows[n].id for n in (30, 31, 32, 33, 34)]
        assert dashboard.opportunities[0].alert is not None
        assert dashboard.opportunities[0].alert.condition == "target_reached"


def test_recent_updates_merge_products_in_one_feed(engine: Engine) -> None:
    with Session(engine) as session:
        user = new_user(session, "feed@example.com")
        stranger = new_user(session, "feed-outra@example.com")
        rows = [track(session, user, number, active_minutes_ago=600) for number in range(1, 24)]
        expected: list[tuple[UUID, int]] = []
        for index, tracked in enumerate(rows):
            # Eventos intercalados entre produtos diferentes.
            for minutes in (index + 1, index + 100):
                add_event(session, tracked, minutes, "90.00")
                expected.append((tracked.id, minutes))
        late = track(session, user, 60, active_minutes_ago=5)
        add_event(session, late, 10, "80.00")  # antes do active_since: fora
        add_event(session, late, 0, "85.00")
        expected.append((late.id, 0))
        paused = track(session, user, 61, active=False)
        add_event(session, paused, 0, "70.00")  # vínculo inativo: fora
        foreign = track(session, stranger, 62)
        add_event(session, foreign, 0, "60.00")  # outra pessoa: fora
        session.commit()

        updates = routes.get_dashboard(user, session).recent_updates
        expected.sort(key=lambda item: item[1])
        assert len(updates) == 20
        assert [(update.tracked_product_id, NOW - update.observed_at) for update in updates] == [
            (tracked_id, timedelta(minutes=minutes)) for tracked_id, minutes in expected[:20]
        ]
        assert {update.tracked_product_id for update in updates} >= {rows[0].id, rows[1].id, late.id}


def test_single_card_summary_reads_aggregates_only(engine: Engine) -> None:
    loaded: list[object] = []

    def remember(target: object, _context: object) -> None:
        loaded.append(target)

    event.listen(PriceHistory, "load", remember)
    try:
        with Session(engine) as session:
            user = new_user(session, "resumo@example.com")
            tracked_id = track(session, user, 1, prices=("100.00", "80.00", "90.00"), changed_minutes_ago=30).id
            session.commit()
            session.expunge_all()
            tracked = session.get(TrackedProduct, tracked_id)
            summary = tracked_response(session, tracked, session.get(Product, tracked.product_id), NOW).product
    finally:
        event.remove(PriceHistory, "load", remember)
    assert loaded == []
    assert (summary.previous_price, summary.min_price, summary.max_price) == (
        Decimal("80.00"), Decimal("80.00"), Decimal("100.00"),
    )
    assert (summary.absolute_change, summary.percentage_change) == (Decimal("10.00"), Decimal("12.50"))


def test_drop_rounding_boundary_matches_card_percentage(engine: Engine) -> None:
    with Session(engine) as session:
        user = new_user(session, "fronteira@example.com")
        exact = track(session, user, 1, prices=("200.00", "199.99"), changed_minutes_ago=30)  # -0.005% → -0.01
        below = track(session, user, 2, prices=("250.00", "249.99"), changed_minutes_ago=30)  # -0.004% → 0.00
        session.commit()
        dashboard = routes.get_dashboard(user, session)
        cards = {card.id: card for card in dashboard.tracked_products.items}
        assert cards[exact.id].product.percentage_change == Decimal("-0.01")
        assert cards[below.id].product.percentage_change == Decimal("0.00")
        assert dashboard.summary.price_drop_count == 1
        assert [card.id for card in dashboard.opportunities] == [exact.id]


def test_opportunity_ties_use_rounded_percentage_then_latest_change(engine: Engine) -> None:
    with Session(engine) as session:
        user = new_user(session, "desempate@example.com")
        # Variações diferentes que arredondam igual: decide a mudança mais recente.
        a = track(session, user, 1, prices=("300.00", "200.00"), changed_minutes_ago=10)   # -33.333… → -33.33
        b = track(session, user, 2, prices=("1000.00", "666.75"), changed_minutes_ago=20)  # -33.325 → -33.33
        c = track(session, user, 3, prices=("200.00", "197.99"), changed_minutes_ago=30)   # -1.005 → -1.01
        d = track(session, user, 4, prices=("100.00", "98.99"), changed_minutes_ago=40)    # -1.01
        session.commit()
        dashboard = routes.get_dashboard(user, session)
        cards = {card.id: card.product.percentage_change for card in dashboard.tracked_products.items}
        assert [cards[row.id] for row in (a, b, c, d)] == [
            Decimal("-33.33"), Decimal("-33.33"), Decimal("-1.01"), Decimal("-1.01"),
        ]
        assert [card.id for card in dashboard.opportunities] == [a.id, b.id, c.id, d.id]


# Spec 0066: leitura no banco limitada pelo que é exibido, não pelo tamanho do histórico.
VOLUME_TRACKINGS = 30
# Com poucas linhas por produto o planejador prefere ler tudo e ordenar; o limite importa (e é
# exercido) quando o histórico cresce.
VOLUME_PER_PRODUCT = 200


@contextmanager
def capture_statements(engine: Engine) -> Iterator[list[tuple[str, object]]]:
    captured: list[tuple[str, object]] = []

    def record(_conn, _cursor, statement, params, _context, _many) -> None:
        captured.append((statement, params))

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield captured
    finally:
        event.remove(engine, "before_cursor_execute", record)


def rows_read(engine: Engine, statement: str, params: object, table: str) -> int:
    """Linhas efetivamente lidas de `table` segundo EXPLAIN ANALYZE (soma rows × loops dos nós)."""
    raw = engine.raw_connection()
    try:
        cursor = raw.cursor()
        cursor.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + statement, params)
        plan = cursor.fetchone()[0][0]["Plan"]
    finally:
        raw.close()

    def walk(node: dict) -> int:
        own = node["Actual Rows"] * node["Actual Loops"] if node.get("Relation Name") == table else 0
        return own + sum(walk(child) for child in node.get("Plans", []))

    return round(walk(plan))


@contextmanager
def volume_dashboard(engine: Engine) -> Iterator[list[tuple[str, object]]]:
    """Pessoa com 30 vínculos, cada produto com 200 preços e 200 eventos; devolve o SQL do dashboard.

    Os dados são removidos na saída para não acumular no banco compartilhado. O limite medido
    depende das estatísticas do PostgreSQL (`ANALYZE` abaixo): com histórico pequeno o planejador
    pode preferir ler o produto inteiro (ver verification.md da spec 0066).
    """
    with Session(engine) as session:
        user = new_user(session, f"volume-{uuid4().hex[:8]}@example.com")
        for number in range(1, VOLUME_TRACKINGS + 1):
            tracked = track(session, user, number, active_minutes_ago=10_000)
            for step in range(VOLUME_PER_PRODUCT):
                session.add(PriceHistory(
                    product_id=tracked.product_id, price=Decimal(50 + (number * 7 + step * 13) % 97),
                    currency="BRL", captured_at=NOW - timedelta(minutes=5_000 + step),
                ))
                add_event(session, tracked, 5_000 + step, "90.00")
        session.commit()
        user_id = user.id
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("ANALYZE product_events")
            conn.exec_driver_sql("ANALYZE price_history")
            conn.commit()
        with Session(engine) as session, capture_statements(engine) as captured:
            routes.get_dashboard(session.get(User, user_id), session)
        yield captured
    finally:
        remove_user_data(engine, user_id)


def remove_user_data(engine: Engine, user_id: UUID) -> None:
    with Session(engine) as session:
        products = select(TrackedProduct.product_id).where(TrackedProduct.user_id == user_id)
        session.execute(delete(ProductEvent).where(ProductEvent.product_id.in_(products)))
        session.execute(delete(PriceHistory).where(PriceHistory.product_id.in_(products)))
        product_ids = session.scalars(products).all()
        session.execute(delete(TrackedProduct).where(TrackedProduct.user_id == user_id))
        session.execute(delete(Product).where(Product.id.in_(product_ids)))
        session.execute(delete(User).where(User.id == user_id))
        session.commit()


def require_postgresql(engine: Engine) -> None:
    if engine.dialect.name != "postgresql":
        pytest.skip("plano de execução medido só no PostgreSQL")


def test_feed_reads_at_most_twenty_events_per_tracking(engine: Engine) -> None:
    require_postgresql(engine)
    with volume_dashboard(engine) as captured:
        [(statement, params)] = [item for item in captured if "product_events" in item[0]]
        # 20 por vínculo + 1 que a ordenação incremental lê para fechar o grupo; antes: todos (6000).
        assert rows_read(engine, statement, params, "product_events") <= 21 * VOLUME_TRACKINGS


def test_price_extremes_do_not_scan_the_history(engine: Engine) -> None:
    require_postgresql(engine)
    with volume_dashboard(engine) as captured:
        summaries = [item for item in captured if "price_history" in item[0] and "min(" in item[0].lower()]
        assert len(summaries) == 1
        statement, params = summaries[0]
        # Por cartão (página de 20): anterior lê 3 (2 + 1 para fechar o grupo da ordenação), mínimo e
        # máximo 1 cada, independentemente do tamanho do histórico; antes: todo o histórico.
        assert rows_read(engine, statement, params, "price_history") <= 5 * 20


@pytest.mark.parametrize(
    ("prices", "minimum", "maximum"),
    [
        (("100.00",), "100.00", "100.00"),  # primeira captura
        (("100.00", "80.00", "90.00", "120.00"), "80.00", "120.00"),  # alta acima do máximo
        (("100.00", "80.00", "90.00", "70.00"), "70.00", "100.00"),  # queda abaixo do mínimo
        (("100.00", "80.00", "80.00", "90.00"), "80.00", "100.00"),  # preço repetido
    ],
)
def test_extremes_follow_every_capture(engine: Engine, prices: tuple[str, ...], minimum: str, maximum: str) -> None:
    with Session(engine) as session:
        user = new_user(session, f"extremos-{uuid4().hex[:8]}@example.com")
        tracked = track(session, user, 1, prices=prices, changed_minutes_ago=30)
        session.commit()
        card = tracked_response(session, tracked, session.get(Product, tracked.product_id), NOW).product
        assert (card.min_price, card.max_price) == (Decimal(minimum), Decimal(maximum))


def test_product_without_history_has_no_extremes(engine: Engine) -> None:
    with Session(engine) as session:
        user = new_user(session, f"sem-historico-{uuid4().hex[:8]}@example.com")
        tracked = track(session, user, 1)
        session.execute(delete(PriceHistory).where(PriceHistory.product_id == tracked.product_id))
        session.commit()
        card = tracked_response(session, tracked, session.get(Product, tracked.product_id), NOW).product
        assert (card.current_price, card.previous_price, card.min_price, card.max_price) == (
            Decimal("100.00"), None, None, None,
        )


def test_feed_cuts_a_dominant_tracking_and_breaks_ties_by_id(engine: Engine) -> None:
    """Um vínculo com 22 eventos recentes domina o feed; empates no corte e entre produtos, por ID."""
    with Session(engine) as session:
        user = new_user(session, f"dominante-{uuid4().hex[:8]}@example.com")
        busy = track(session, user, 1, active_minutes_ago=600)
        quiet = track(session, user, 2, active_minutes_ago=600)
        # 17 eventos distintos e 5 empatados no minuto 17: o corte de 20 do vínculo cai no empate.
        for minutes in (*range(17), 17, 17, 17, 17, 17):
            add_event(session, busy, minutes, "90.00")
        for minutes in (0, 1, 30):  # mesmos horários que eventos do vínculo dominante
            add_event(session, quiet, minutes, "80.00")
        session.commit()
        events = session.execute(
            select(ProductEvent.id, ProductEvent.observed_at, ProductEvent.product_id)
            .where(ProductEvent.product_id.in_([busy.product_id, quiet.product_id]))
        ).all()
        tracking_of = {busy.product_id: busy.id, quiet.product_id: quiet.id}
        expected = sorted(events, key=lambda row: (row.observed_at.replace(tzinfo=UTC), row.id), reverse=True)[:20]

        updates = routes.get_dashboard(user, session).recent_updates
        assert [(update.id, update.tracked_product_id) for update in updates] == [
            (row.id, tracking_of[row.product_id]) for row in expected
        ]
        assert {update.tracked_product_id for update in updates} == {busy.id, quiet.id}
