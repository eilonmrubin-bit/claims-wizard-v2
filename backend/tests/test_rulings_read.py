"""A ruling enters the legal text only through docs/skills/case-law-reading/SKILL.md.

User rule 25.12.2026: legal determinations rest on the full Nevo ruling. This list makes adding a
ruling to LEGAL_TEXT.md a deliberate step: read it in full, record the reading, then add its id here.
"""
import re
from pathlib import Path

LEGAL_TEXT = Path(__file__).resolve().parents[2] / "docs" / "legal" / "LEGAL_TEXT.md"
NOT_RULINGS = {"ratner", "foreign_regs", "area_order"}  # a book and two regulations
RULINGS = set("""
    abdalla abu_saftat abu_shakra achildiev adnan agri_bs aharonov alian alluf alnawagra asmara avigal
    ayanaw bahari balanga balsiano barad belhaoui ben_haim biton_agri biton_delay bleiba bussi chugiuk
    cleaning_youth cohen cohen547 construction_youth deeb diab duangkan dunaev dweikat dzbachuk efargan
    efi_avtacha elayev elbit eruv eshel falkowitz feuerman fisanko garages_youth gav gebremskel girnon golan
    halaila hawagra ibrahim ilan ilan_interim issa_seder jumaa khalilia kirbab kogan kuchik landsberg maatan
    mahamid mahari mansour masuda mikud minibaev mivtachim mubagar nabhan nahariya nirenberg nitzanim
    nitzanim_delay oder ohanon pension_delay pension_duty radwan raimonov ras recreation_delay ron saadia
    safia salah salman samer_halil sasson sauchenkov shabtai sharari sharawna sharawna_national sharkia
    sheikh sheleg_lavan shimshilashvili shriki shuhadi sidom strauss swaiti tabib_zada taha taha_garages tal
    tawil tesfo tiyulei toma tsagai waxman woldegergis xue_bin yafe yasin yitzhaki zalum zarzagi zerezgi
    lempel sadaka bachaib gimein sarkisov
""".split())


def test_new_ruling_goes_through_the_skill():
    cited = set(re.findall(r"^- \[case\.(\w+)\]", LEGAL_TEXT.read_text(encoding="utf-8"), re.M))
    assert cited
    assert sorted(cited - NOT_RULINGS - RULINGS) == [], "follow case-law-reading/SKILL.md, then add the id"
