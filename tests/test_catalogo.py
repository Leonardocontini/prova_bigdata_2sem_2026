import json

from hypothesis import given
from hypothesis import strategies as st

from mercadofacil.catalogo import CAMPOS, imprimir, parse

inteiro = st.integers(min_value=0, max_value=10**9)

produto = st.fixed_dictionaries(
    {
        "product_id": st.one_of(inteiro, inteiro.map(str)),
        "category": st.text(),
        "brand": st.text(),
        "price": st.one_of(
            st.floats(min_value=0, max_value=1e6, allow_nan=False, allow_infinity=False),
            st.integers(min_value=0, max_value=10**6).map(str),
        ),
        "title": st.text(),
    }
)


@given(st.lists(produto))
def test_round_trip(lista):
    primeiro = parse(json.dumps(lista))
    assert parse(imprimir(primeiro)) == primeiro


@given(st.lists(produto, min_size=1))
def test_tipos_e_ordem_dos_campos(lista):
    for documento in parse(json.dumps(lista)):
        assert list(documento.keys()) == CAMPOS
        assert isinstance(documento["product_id"], int)
        assert isinstance(documento["price"], float)