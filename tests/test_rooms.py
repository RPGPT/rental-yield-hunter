"""Unit tests for room / student-residence / non-apartment rental filtering."""

from __future__ import annotations

import pytest

from tests.conftest import make_item
from yieldhunter.analysis.rooms import is_casasapo_apartment_type, is_room_listing
from yieldhunter.sources.casasapo.parser import parse_card as parse_casasapo_card
from yieldhunter.sources.era.parser import parse_listing as parse_era_listing
from yieldhunter.sources.imovirtual.parser import parse_listing as parse_imovirtual_listing


class TestIsRoomListing:
    @pytest.mark.parametrize(
        "title",
        [
            "Quarto T1 Paranhos, Porto",
            "Quarto T3 Oliveira do Douro, Vila Nova de Gaia",
            "Quartos para arrendar em Vila Nova de Gaia",
            "Quarto individual - avenida da republica",
            "Quarto ou Apartamento T2+1",
            "Quarto Duplo para Estudantes Universitárias – Porto | 350 € por pessoa",
            "Quarto para arrendar (Pedrouços, Maia - Porto)",
            "QUARTO individual c/ wc privativo e despesas incluídas - Amial -HSJ",
            "Suite num Apartamento junto à Rotunda da Boavista, Porto",
            "Short-term room near Campanhã",
            "Private room in shared apartment Porto",
            "Room for rent near FEUP",
            "Residência com 40 quartos - localizado em Paranhos Porto",
            "Residência com 1 quartos - localizado em Paranhos Porto",
            "Residência Estudantil Stephouse Porto Aspresa",
            "Studio em Residencia Estudantil",
            "Studio for 2 people (C) - Coliving in Porto",
            "Arrendamento de 1 quarto, despesas incluídas",
            "Arrenda-se Apartamento/quartos",
            "Aluga se apartamento T3 / quartos",
            "Alugo quarto mobilado no centro do Porto",
        ],
    )
    def test_detects_room_titles(self, title):
        assert is_room_listing(title=title) is True

    @pytest.mark.parametrize(
        "title",
        [
            "Apartamento com 1 quarto para arrendar na Rua de Santa Catarina",
            "Apartamento com 1 quartos - localizado em Massarelos Porto",
            "Apartamento com 2 quartos - localizado em Penafiel Porto",
            "Casa com 2 quartos na zona do cais de Gaia",
            "T2 com Suite | Rua de São Gens | Matosinhos",
            "Apartamento T3 com Suíte e Garagem junto ao Arrábida Shopping",
            "T2/T3 c QUARTO EXTRA | 150 m² | Condominhas / Campo Alegre | PORTO",
            "Bonfim, Porto | Apartamento de um quarto | 77 m²",
            "Apartamento T2 São Mamede de Infesta, Matosinhos",
            "One-bedroom City View Apartment",
            "2-bedroom apartment, with outdoor area and garage",
            "Estúdio renovado em Paranhos",
            "T0 no Porto - com quarto isolado junto ao polo universitário",
            "T1 Apartamento Condomínio Residencial das Devesas",
            "Arrendamento residencial de apartamento em rua do Tenente Valadim",
        ],
    )
    def test_allows_whole_apartment_titles(self, title):
        assert is_room_listing(title=title) is False

    @pytest.mark.parametrize(
        "description",
        [
            "Alugo quarto individual num apartamento T3 em Gaia.",
            "Arrenda-se quarto mobilado para duas estudantes.",
            "Quarto para alugar a uma jovem estudante.",
            "é para alugar um quarto. Vivo sozinha num T2 e tenho um quarto disponível.",
            "Apartamento para estudantes universitários \n2quartos disponíveis , 1wc",
            "Private room in a shared flat near metro.",
            "Espaço de coliving moderno no Porto.",
        ],
    )
    def test_detects_room_descriptions(self, description):
        assert is_room_listing(title="Apartamento T2 Porto", description=description) is True

    @pytest.mark.parametrize(
        "description",
        [
            "O apartamento dispõe de um quarto mobilado conforme as fotografias, uma casa de banho completa.",
            "Apartamento t1, sala e quarto mobilados, cozinha equipada.",
            "T2 completamente renovado e mobilado. Quarto de casal e quarto individual. Marquise grande.",
            "Apartamento T3 com 3 quartos amplos e garagem.",
        ],
    )
    def test_allows_normal_apartment_descriptions(self, description):
        assert is_room_listing(title="Apartamento T2 Porto", description=description) is False

    def test_detects_room_url_and_property_type(self):
        assert (
            is_room_listing(
                title="Alojamento Porto",
                url="https://casa.sapo.pt/alugar-quarto-t3-porto-paranhos-123.html",
            )
            is True
        )
        assert is_room_listing(title="Alojamento Porto", property_type="room") is True
        assert is_room_listing(title="Alojamento Porto", property_type="Quarto") is True
        assert is_room_listing(title="Estúdio - localizado em Cedofeita Porto", agency="Uniplaces") is True
        assert is_room_listing(title="Apartamento T1 Porto", agency="RE/MAX + Grupo Vantagem") is False


class TestIsCasaSapoApartmentType:
    @pytest.mark.parametrize(
        ("type_text", "url", "expected"),
        [
            ("Apartamento T2", "/alugar-apartamento-t2-porto-1.html", True),
            ("Flat T1", "/comprar-flat-t1-gaia-1.html", True),
            ("Estúdio", "/alugar-estudio-porto-1.html", True),
            ("Loft T0", "/alugar-loft-t0-gaia-1.html", True),
            ("Duplex T2", "/alugar-duplex-t2-porto-1.html", True),
            ("", "/alugar-apartamento-t1-porto-1.html", True),
            ("Quarto T3", "/alugar-quarto-t3-porto-1.html", False),
            ("Escritório", "/alugar-escritorio-porto-1.html", False),
            ("Loja", "/alugar-loja-matosinhos-1.html", False),
            ("Armazém", "/alugar-armazem-maia-1.html", False),
            ("Moradia T2", "/alugar-moradia-t2-paredes-1.html", False),
            ("Andar de Moradia T2", "/alugar-andar-de-moradia-t2-ermesinde-1.html", False),
            ("Terreno", "/comprar-terreno-penafiel-1.html", False),
            ("Garagem", "/alugar-garagem-porto-1.html", False),
            ("", "/alugar-quarto-t1-porto-1.html", False),
        ],
    )
    def test_type_filtering(self, type_text, url, expected):
        assert is_casasapo_apartment_type(type_text, url) is expected


class TestParserRoomFiltering:
    def test_imovirtual_rent_rejects_rooms_but_keeps_apartments(self):
        room = make_item(
            id=1,
            title="Quarto individual - avenida da republica",
            totalPrice={"value": 450},
            areaInSquareMeters=150,
            roomsNumber="FOUR",
        )
        residence = make_item(
            id=2,
            title="Residência com 40 quartos - localizado em Paranhos Porto",
            totalPrice={"value": 650},
            areaInSquareMeters=18,
            roomsNumber="MORE",
        )
        apt = make_item(
            id=3,
            title="Apartamento com 1 quarto para arrendar no Porto",
            totalPrice={"value": 950},
            areaInSquareMeters=55,
            roomsNumber="TWO",
        )

        uniplaces = make_item(
            id=4,
            title="Apartamento com 1 quartos - localizado em Bonfim Porto",
            totalPrice={"value": 850},
            areaInSquareMeters=15,
            roomsNumber="TWO",
            agency={"id": 3549564, "name": "Uniplaces"},
        )

        assert parse_imovirtual_listing(room, min_price=300, max_price=4000, listing_type="rent") is None
        assert parse_imovirtual_listing(residence, min_price=300, max_price=4000, listing_type="rent") is None
        assert parse_imovirtual_listing(uniplaces, min_price=300, max_price=4000, listing_type="rent") is None
        parsed = parse_imovirtual_listing(apt, min_price=300, max_price=4000, listing_type="rent")
        assert parsed is not None
        assert parsed["id"] == "3"

    def test_casasapo_rejects_rooms_and_non_apartments(self):
        base = {
            "uid": "u-1",
            "location_text": "Paranhos, Porto, Distrito do Porto",
            "features_text": "80m²",
            "price_text": "450 €/mês",
            "description": "",
            "ld": {},
        }
        room_card = {**base, "href": "/alugar-quarto-t3-porto-u-1.html", "type_text": "Quarto T3"}
        office_card = {**base, "href": "/alugar-escritorio-porto-u-1.html", "type_text": "Escritório"}
        hidden_room = {
            **base,
            "href": "/alugar-apartamento-t3-porto-u-1.html",
            "type_text": "Apartamento T3",
            "description": "Alugo quarto individual em apartamento T3.",
        }
        valid_apt = {
            **base,
            "href": "/alugar-apartamento-t2-porto-u-1.html",
            "type_text": "Apartamento T2",
            "price_text": "950 €/mês",
            "description": "Apartamento T2 com quarto de casal e quarto individual.",
        }

        assert (
            parse_casasapo_card(room_card, target_city="Porto", min_price=300, max_price=4000, listing_type="rent")
            is None
        )
        assert (
            parse_casasapo_card(office_card, target_city="Porto", min_price=300, max_price=4000, listing_type="rent")
            is None
        )
        assert (
            parse_casasapo_card(hidden_room, target_city="Porto", min_price=300, max_price=4000, listing_type="rent")
            is None
        )
        parsed = parse_casasapo_card(valid_apt, target_city="Porto", min_price=300, max_price=4000, listing_type="rent")
        assert parsed is not None
        assert parsed["id"] == "casasapo-u-1"

    def test_era_rent_rejects_rooms(self):
        item = {
            "Reference": "999001",
            "Title": "Quarto individual / Porto, Paranhos",
            "Localization": "Paranhos, Porto",
            "RentPrice": {"Value": "450 €"},
            "IsOnline": True,
            "BusinessStatus": {"Id": 1},
            "DetailUrl": "https://www.era.pt/imovel/999001",
            "ListingArea": 18,
            "Rooms": 1,
            "PropertyType": "Apartamento",
        }
        assert parse_era_listing(item, target_city="Porto", min_price=300, max_price=4000, listing_type="rent") is None


class TestMigration0031Cleanup:
    def test_purges_rooms_and_casasapo_non_apartments_with_child_rows(self, clean_db):
        import importlib.util
        from pathlib import Path
        from unittest.mock import patch

        from yieldhunter.db.models import RentalListing, RentalListingPriceHistory, RentalRawData

        mig_path = (
            Path(__file__).resolve().parent.parent
            / "migrations"
            / "versions"
            / "0031_remove_room_and_non_apartment_rentals.py"
        )
        spec = importlib.util.spec_from_file_location("mig_0031", mig_path)
        mig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig)

        rows = [
            RentalListing(
                id="casasapo-room-1",
                source="casasapo",
                url="https://casa.sapo.pt/alugar-quarto-t3-porto-1.html",
                title="Quarto T3 Paranhos, Porto",
                price=400,
                area=110,
                property_type="apartment",
                city="Porto",
            ),
            RentalListing(
                id="casasapo-office-1",
                source="casasapo",
                url="https://casa.sapo.pt/alugar-escritorio-porto-1.html",
                title="Escritório Cedofeita, Porto",
                price=450,
                area=35,
                property_type="apartment",
                city="Porto",
            ),
            RentalListing(
                id="19272801",
                source="imovirtual",
                url="https://www.imovirtual.com/pt/anuncio/quarto-individual-ID1",
                title="Quarto individual - avenida da republica",
                price=450,
                area=150,
                property_type="apartment",
                city="Vila Nova de Gaia",
            ),
            RentalListing(
                id="19399237",
                source="imovirtual",
                url="https://www.imovirtual.com/pt/anuncio/residencia-ID2",
                title="Residência com 40 quartos - localizado em Paranhos Porto",
                price=602,
                area=25,
                property_type="apartment",
                city="Porto",
            ),
            RentalListing(
                id="18942637",
                source="imovirtual",
                url="https://www.imovirtual.com/pt/anuncio/apartamento-uniplaces-ID4",
                title="Apartamento com 1 quartos - localizado em Bonfim Porto",
                price=775,
                area=15,
                property_type="apartment",
                city="Porto",
            ),
            RentalListing(
                id="casasapo-apt-1",
                source="casasapo",
                url="https://casa.sapo.pt/alugar-apartamento-t2-porto-1.html",
                title="Apartamento T2 Paranhos, Porto",
                description="T2 renovado com quarto de casal e quarto individual.",
                price=950,
                area=75,
                property_type="apartment",
                city="Porto",
            ),
            RentalListing(
                id="18997571",
                source="imovirtual",
                url="https://www.imovirtual.com/pt/anuncio/apartamento-1-quarto-ID3",
                title="Apartamento com 1 quarto para arrendar na Rua de Santa Catarina",
                price=995,
                area=57,
                property_type="apartment",
                city="Porto",
            ),
        ]
        clean_db.add_all(rows)
        clean_db.flush()
        clean_db.add_all(
            [
                RentalListingPriceHistory(listing_id="casasapo-room-1", previous_price=420, price=400),
                RentalRawData(listing_id="casasapo-room-1", raw_json={"uid": "1"}),
                RentalRawData(listing_id="19272801", raw_json={"id": 19272801}),
                RentalRawData(listing_id="18942637", raw_json={"id": 18942637, "agency": {"name": "Uniplaces"}}),
                RentalRawData(listing_id="casasapo-apt-1", raw_json={"uid": "apt1"}),
            ]
        )
        clean_db.commit()

        with patch.object(mig.op, "get_bind", return_value=clean_db.connection()):
            mig.upgrade()
        clean_db.commit()

        remaining_ids = {r.id for r in clean_db.query(RentalListing).all()}
        assert remaining_ids == {"casasapo-apt-1", "18997571"}
        assert clean_db.query(RentalListingPriceHistory).count() == 0
        assert {r.listing_id for r in clean_db.query(RentalRawData).all()} == {"casasapo-apt-1"}
