from onomalab.ingest.web import page_reservee, passages


def test_reservation_de_fouille_respectee():
    assert page_reservee({"TDM-Reservation": "1"}, "")
    assert page_reservee({}, '<meta name="tdm-reservation" content="1">')
    assert not page_reservee({}, '<meta name="viewport" content="width=1">')


def test_seuls_les_passages_sur_l_origine_sont_gardes():
    page = (
        "Alma est un prénom d'origine latine qui veut dire nourricière, selon cette page.\n\n"
        "Alma adore les jeux de société et se montre très curieuse avec ses camarades."
    )
    assert passages(page, "Alma").endswith("selon cette page.")
