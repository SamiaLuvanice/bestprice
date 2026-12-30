import pytest

from app.research.comparison_facts import calculated_facts


def product(details="", price=None, name="Item"):
    return {"name": name, "details": details, "price": price}


def test_orders_prices_numerically_from_lowest_to_highest():
    facts = calculated_facts([product(price="1000.00"), product(price="219.00"), product(price="159.90")])
    assert facts == ["Preços informados, do menor para o maior: Produto 3 (R$ 159,90) < Produto 2 (R$ 219,00) < Produto 1 (R$ 1.000,00)."]


def test_identifies_ties_and_missing_prices():
    facts = calculated_facts([product(price="50.00"), product(), product(price="50.00")])
    assert facts == ["Preços informados, do menor para o maior: Produto 1 (R$ 50,00) = Produto 3 (R$ 50,00). Sem preço informado: Produto 2."]


def test_one_price_is_not_an_order():
    assert calculated_facts([product(price="50.00"), product()]) == []


@pytest.mark.parametrize(("first", "second", "expected"), [
    ("Peso de 1.200 g", "Peso de 1,1 kg", "Produto 2 (1.100 g) < Produto 1 (1.200 g)"),
    ("Pacote de 500g", "Pacote de 1 quilo", "Produto 1 (500 g) < Produto 2 (1.000 g)"),
    ("1.5 kg", "900 gramas", "Produto 2 (900 g) < Produto 1 (1.500 g)"),
    ("1,2 litro", "800 ml", "Produto 2 (800 ml) < Produto 1 (1.200 ml)"),
    ("1 L", "1000 mL", "Produto 1 (1.000 ml) = Produto 2 (1.000 ml)"),
])
def test_converts_different_units_before_ordering(first, second, expected):
    facts = calculated_facts([product(first), product(second)])
    assert len(facts) == 1
    assert expected in facts[0]


def test_reads_the_quantity_from_the_name_and_reports_the_product_without_it():
    facts = calculated_facts([product(name="Café 500 g"), product("1 kg"), product("Torrado")])
    assert "Produto 1 (500 g) < Produto 2 (1.000 g)" in facts[0]
    assert "Sem medida única: Produto 3" in facts[0]


@pytest.mark.parametrize(("first", "second"), [
    ("Suporta 110 kg", "Suporta 150 kg"),
    ("2 kg. Ficha: 1.800 g", "1.900 g"),
    ("6x350 ml", "2 L"),
    ("350 ml x 6", "2 L"),
    ("Kit com 3 pacotes de 500 g", "1 kg"),
    ("500 g, 3 unidades", "1 kg"),
    ("De 1 a 2 kg", "900 g"),
    ("1-2 kg", "900 g"),
    ("1.200 kg", "900 g"),
    ("Papel 90 g/m²", "1 kg"),
    ("Vazão 5 L/min", "800 ml"),
    ("Celular 5G", "1 kg"),
    ("Celular 5g", "1 kg"),
    ("8 GB de RAM", "1 kg"),
    ("0 g de açúcar", "1 kg"),
])
def test_omits_conversion_when_it_is_unneeded_or_ambiguous(first, second):
    assert calculated_facts([product(first), product(second)]) == []
