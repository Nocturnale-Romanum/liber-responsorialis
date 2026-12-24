#!/usr/bin/env python3
"""Writes layout/illustrations.csv from the Pustet engravings (days of each engraving below):
    python3 layout/mkindex_pustet.py <Pustet_Breviary_Engravings> <lr>
The CSV may then be edited by hand (off, notop, days): rerunning this script overwrites it."""
import csv, os, sys
from PIL import Image

src, lr = sys.argv[1], sys.argv[2]
W, H = 312.98, 506.46          # text block of the LR (pt)
PLATE = 139.0                  # printed width of a full plate (mm, at the 1200 dpi of the files)

def wk(p, n=7): return ' '.join(f'{p}F{i}' for i in range(2, n + 1))
PSALF = 'F1 F2 F3 F4 F5 F6 F7'
ANNUM = 'E2F1 H4F1 08H1F1 09H1F1 10H1F1 11H1F1'
MARY = '0202 0211 0325 0531b 0702 0716 0805 0815 0822 0908 0912 0915 0924 1007 1011 1121 1208 Q5F6b CBMV CSMS OPBM'
ANGELS = '0929 0508 1002 0324 1024'
PASSION = 'Q5F1 Q6F1 Q6F2 Q6F3 Q6F4 Q6F5 Q6F6 Q6F7'
DOCTORS = '0114 0127 0129 0209 0223 0307 0312 0318 0327 0404 0411 0421 0427 0502 0509 0513 0527 0614 0618 0628 0714 0721b 0802 0820 0828 0930 1115 1124 1204 1207'
VMART = '0121 0205 0130 0724b 1122 1125 1202 1213'

# name: (main days, other days, flags)
D = {
 'All_Saints_frontispiece': ('1101', '1031 APEX PMEX COPO MU', ''),
 'All_Saints_horizontal': ('1101', '1031 PMEX', ''),
 'All_Saints_vertical': ('1101', '1031 PMEX', ''),
 'Annunciation_1874_horizontal': ('0325', 'A3F4 A4F1 0324 CBMV', ''),
 'Annunciation_1892_horizontal': ('0325', 'A3F4 A4F1 0324 CBMV', ''),
 'Annunciation_vertical': ('0325', 'A3F4 A4F1 0324 CBMV', ''),
 'Ascension_horizontal': ('P5F5', 'P5F4 P6F1', ''),
 'Ascension_vertical': ('P5F5', 'P5F4 P6F1', ''),
 'Assumption_horizontal': ('0815', '0814 0531b CBMV', ''),
 'Assumption_vertical': ('0815', '0814 0531b CBMV', ''),
 'Ave_Maria_angel_musicians': ('OPBM CBMV CSMS', '1225 1011 0531b', ''),
 'Baptism_of_Christ_vertical': ('0113', '0106 E0B', ''),
 'Calling_of_Isaiah': ('A1F1', wk('A1') + ' 11H1F1 PSAL', ''),
 'Carrying_of_the_Cross': ('Q6F6 PMEX', 'Q5F1 Q6F1 Q6F2 Q6F3 Q6F4 UMEX', ''),
 'Christ_eternal_priest': ('H1F5 Q6F5', '0701 COPO APEX', ''),
 'Christmas_frontispiece': ('1225', '1224 N1F1 1230', ''),
 'Christmas_horizontal': ('1225', '1224 N1F1 1229 1230 0101', ''),
 'Christmas_vertical': ('1225', '1224 N1F1 1229 1230 0101', ''),
 'Circumcision_horizontal': ('0101', 'N2', ''),
 'Circumcision_vertical': ('0101', 'N2', ''),
 'Confirmation': ('P7F1', wk('P7'), ''),
 'Conversion_of_Saint_Paul': ('0125', '0630', ''),
 'Coronation_of_the_Virgin': ('0531b 0815', 'CBMV 1007 0716', ''),
 'Corpus_Christi_adoration_horizontal': ('H1F5', 'Q6F5', ''),
 'Corpus_Christi_procession_vertical': ('H1F5', '', ''),
 'Crowning_with_Thorns_vertical': ('Q5F1', 'Q6F1 Q6F2 Q6F3 Q6F4 Q6F6', ''),
 'Crucifix': ('Q6F6', 'Q5F1 0503 0914', ''),
 'Crucifixion_horizontal': ('Q6F6', '0503 0914 0701', ''),
 'Crucifixion_medallion': ('Q6F6 0701', 'Q5F1 0503 0914', ''),
 'Crucifixion_vertical': ('Q6F6', '0503 0914 0701', ''),
 'David_with_harp': ('PSAL OR', PSALF + ' H4F1', ''),
 'David_with_harp_Deus_in_adjutorium': ('PSAL OR', PSALF + ' H4F1', ''),
 'Death_of_Saint_Joseph': ('0319', 'P2F4 ODEF', ''),
 'Dedication_Heavenly_Jerusalem': ('CDED', '1109 1118 0805', ''),
 'Deus_canticum_novum': ('PSAL', PSALF + ' OR', ''),
 'Divina_psalmodia': ('OR PSAL', PSALF, ''),
 'Doubting_Thomas': ('P1F1 1221', wk('P0'), ''),
 'Ecce_Agnus_Dei_bestiary': ('P3F1', 'P0F1 H1F5 0425 0921 1018 1227 APEX', ''),
 'Ecce_panis_angelorum': ('H1F5', 'Q6F5', ''),
 'Election_of_Saint_Matthias': ('0224', '0224b', ''),
 'Entombment_horizontal': ('Q6F7', 'Q6F6', ''),
 'Entombment_vertical': ('Q6F7', 'Q6F6', ''),
 'Epiphany_horizontal': ('0106', '0105 E0B 0113', ''),
 'Epiphany_vertical': ('0106', '0105 E0B 0113', ''),
 'Et_Verbum_caro': ('0325 1225', 'A3F4 A4F1 1224 CBMV', ''),
 'Euntes_ergo_docete': ('APEX VIAP', 'APTP P5F5', ''),
 'Euntes_in_mundum': ('APTP P5F5', 'APEX P6F1 1203', ''),
 'Finding_in_the_Temple_horizontal': ('E1F1', 'E0B', ''),
 'Finding_in_the_Temple_vertical': ('E1F1', 'E0B', ''),
 'Finding_of_the_Holy_Cross': ('0503', '0914', ''),
 'Garden_of_Olives_horizontal': ('Q6F5', 'Q5F1 Q6F2 Q6F3 Q6F4', ''),
 'Garden_of_Olives_vertical': ('Q6F5', 'Q5F1 Q6F2 Q6F3 Q6F4', ''),
 'Glory_of_Christ_and_the_Virgin': ('MRTP APTP', '1101 CBMV', ''),
 'Headpiece_Caeli_enarrant': ('APEX', 'APTP PSAL 1225 P5F5', ''),
 'Headpiece_Cherub': ('0929 1002', '0508 0324 1024 *', ''),
 'Headpiece_Crowned_angel': ('0929 0508', '1002 0324 1024', ''),
 'Headpiece_Flagellation': ('Q6F6', 'Q5F1 Q6F2 Q6F3 Q6F4 0701', ''),
 'Headpiece_Guardian_angel': ('1002', '0929', ''),
 'Headpiece_IHS': ('N2', '0101 H1F5 10H5F1', ''),
 'Headpiece_Praying_angel': ('1002 0929', '0508 0324 1024 ODEF *', ''),
 'Headpiece_Quemadmodum_desiderat': ('Q6F7 PSAL', 'ODEF 0822', ''),
 'Headpiece_Sacred_Heart': ('H2F6', 'H3F7 1017', ''),
 'Headpiece_Virgin_and_Child': ('CBMV CSMS MU', 'OPBM 1011 0101 ' + MARY, ''),
 'Heart_of_Mary_horizontal': ('0822', 'CSMS CBMV', ''),
 'Heart_of_Mary_vertical': ('0822', 'CSMS CBMV', ''),
 'Holy_Confessors_and_Doctors': ('COPO CONP', DOCTORS, ''),
 'Holy_Family_workshop': ('E1F1 0501b', 'P2F4 0319 1011 MU', ''),
 'Holy_Innocents': ('1228', '0104', ''),
 'Holy_Rosary': ('1007', 'CBMV CSMS', ''),
 'Holy_Virgins': ('MU', VMART + ' 0210 0729 1116', ''),
 'Immaculate_Conception_horizontal': ('1208', '0211', ''),
 'Immaculate_Conception_vertical': ('1208', '0211', ''),
 'Jesus_corona_sanctorum': ('CONP COPO', '1101 10H5F1 MU', ''),
 'Job_horizontal': ('09H1F1', wk('09H1') + ' ODEF', ''),
 'Job_vertical': ('09H1F1', wk('09H1') + ' ODEF', ''),
 'Lamb_and_martyrs_Apocalypse': ('UMEX PMEX', 'MRTP 1101 1228', ''),
 'Last_Judgment_horizontal': ('A1F1', wk('A1') + ' 11H1F1 10H5F1 1102 ODEF', ''),
 'Last_Judgment_vertical': ('A1F1', wk('A1') + ' 11H1F1 10H5F1 1102 ODEF', ''),
 'Last_Supper_headpiece': ('Q6F5 H1F5', '', ''),
 'Last_Supper_horizontal': ('Q6F5', 'H1F5', ''),
 'Last_Supper_vertical': ('Q6F5', 'H1F5', ''),
 'Laying_on_of_hands': ('P7F1', wk('P7') + ' 1226 0611 COPO', ''),
 'Lent_Temptation_horizontal': ('Q1F1', '5GF4 ' + wk('Q1'), ''),
 'Lent_Temptation_vertical': ('Q1F1', '5GF4 ' + wk('Q1'), ''),
 'Marriage_of_the_Virgin_horizontal': ('0319 P2F4', '1224 E1F1', ''),
 'Marriage_of_the_Virgin_vertical': ('0319 P2F4', '1224 E1F1', ''),
 'Martyrs_instruments': ('PMEX UMEX MRTP', '', ''),
 'Meal_at_the_house_of_Simon_the_Pharisee': ('0722', 'Q5F5 09H3F6', ''),
 'Multiplication_of_the_Loaves_vertical': ('Q4F1', 'H1F5', ''),
 'Nativity_of_Saint_John_the_Baptist_horizontal': ('0624', '0623 0829', ''),
 'Nativity_of_Saint_John_the_Baptist_vertical': ('0624', '0623 0829', ''),
 'Nativity_of_the_Virgin_horizontal': ('0908', '0912 0726 0816', ''),
 'Nativity_of_the_Virgin_vertical': ('0908', '0912 0726 0816', ''),
 'Noah_and_the_dove': ('6GF1 OPBM', wk('6G') + ' CBMV CSMS', ''),
 'Noli_me_tangere_horizontal': ('0722 P0F1', wk('P0'), ''),
 'Noli_me_tangere_vertical': ('0722 P0F1', wk('P0'), ''),
 'Office_of_the_Dead_Purgatory': ('ODEF 1102', '', ''),
 'Ornament_Angel': (ANGELS, '*', 'reuse'),
 'Ornament_Ave_gratia_plena': ('0325 CBMV CSMS', MARY + ' MU', 'reuse'),
 'Ornament_Cherub': (ANGELS, '*', 'reuse'),
 'Ornament_ChiRho': ('N2 10H5F1 ' + ANNUM, '*', 'reuse'),
 'Ornament_ChiRho_fleur_de_lis': ('N2 10H5F1 ' + ANNUM, '*', 'reuse'),
 'Ornament_Cross_crown_of_thorns': ('Q6F6 Q5F1', 'Q6F1 Q6F2 Q6F3 Q6F4 0503 0914 0701', 'reuse'),
 'Ornament_Deo_gratias': ('END', '', ''),
 'Ornament_Double_rosette': (ANNUM, '*', 'reuse'),
 'Ornament_Dove': ('P7F1', wk('P7') + ' MU', 'reuse'),
 'Ornament_Enclosed_garden': ('1208 CBMV', 'MU CSMS OPBM ' + MARY, 'reuse'),
 'Ornament_Eye_in_triangle': ('H1F1', 'H1F2 H1F3 H1F4 *', 'reuse'),
 'Ornament_Fiat_pax': ('CDED', '1109 1118 END', 'reuse'),
 'Ornament_Flowers': (ANNUM, 'CBMV MU *', 'notop reuse'),
 'Ornament_Heart_of_Mary': ('0822 Q5F6b 0915', 'CSMS CBMV', 'reuse'),
 'Ornament_Holy_Family': ('E1F1', 'P2F4 0319 0501b', 'reuse'),
 'Ornament_Incense': ('0106', '0105 E0B 0113 CDED', 'reuse'),
 'Ornament_Justus_ut_palma': ('CONP COPO', DOCTORS, 'reuse'),
 'Ornament_Lamb': ('P0F1 P3F1', 'H1F5 1228 MU', 'reuse'),
 'Ornament_Lilies': ('MU 0319', 'CBMV CONP 0621 1208', 'reuse'),
 'Ornament_Lion_and_Lamb': ('P0F1 P3F1', '1101 10H5F1 PSAL *', 'reuse'),
 'Ornament_Mary_Queen': ('0531b 0815', 'CBMV CSMS 1007', 'reuse'),
 'Ornament_Monogram_of_Mary': ('0912 CBMV CSMS', 'OPBM ' + MARY, 'reuse'),
 'Ornament_Monogram_of_Saint_Joseph': ('0319 P2F4', '0501b', 'reuse'),
 'Ornament_O_Crux_ave': ('0914 0503 Q5F1', 'Q6F1 Q6F6', 'reuse'),
 'Ornament_Palms_and_lily': ('MU', VMART + ' *', 'reuse'),
 'Ornament_Pax_vobis_1': ('P1F1 P0F3', 'P0F1 *', 'reuse'),
 'Ornament_Pax_vobis_2': ('P1F1 P0F3', 'P0F1 PMEX', 'reuse'),
 'Ornament_Rosette': (ANNUM, '*', 'reuse'),
 'Ornament_Rosette_in_almond': (ANNUM, '*', 'reuse'),
 'Ornament_Trinity': ('H1F1', 'H1F2 H1F3 H1F4', 'reuse'),
 'Ornament_United_Hearts': ('H2F6 0822', 'H3F7', 'reuse'),
 'Ornament_United_Hearts_Ubi_est_mors': ('ODEF 1102', 'H2F6 0822 P0F1', 'reuse'),
 'Our_Lady_of_Sorrows_medallion_1': ('Q5F6b 0915', '0212', ''),
 'Our_Lady_of_Sorrows_medallion_2': ('Q5F6b 0915', '0212', ''),
 'Our_Lady_of_Sorrows_vertical': ('Q5F6b 0915', 'Q6F7', ''),
 'Palm_Sunday_horizontal': ('Q6F1', '', ''),
 'Palm_Sunday_vertical': ('Q6F1', '', ''),
 'Pasce_oves_meas_horizontal': ('0629', 'P2F1 0118 0222 COPO', ''),
 'Pasce_oves_meas_vertical': ('0629', 'P2F1 0118 0222 COPO', ''),
 'Passion_triptych': ('Q6F6 UMEX', 'Q5F1 Q6F1 Q6F2 Q6F3 Q6F4 Q6F5', ''),
 'Pentecost_dove_horizontal': ('P7F1', wk('P7'), ''),
 'Pentecost_tongues_of_fire_horizontal': ('P7F1', wk('P7'), ''),
 'Pentecost_vertical': ('P7F1', wk('P7'), ''),
 'Precious_Blood_angels_with_chalice': ('0701', 'Q6F6 H2F6', ''),
 'Precious_Blood_instruments_of_the_Passion': ('0701 Q5F1', 'Q6F6 Q6F1', ''),
 'Presentation_of_the_Virgin_horizontal': ('1121', 'CBMV', ''),
 'Presentation_of_the_Virgin_vertical': ('1121', 'CBMV', ''),
 'Purification_horizontal': ('0202', 'N1F1', ''),
 'Purification_vertical': ('0202', 'N1F1', ''),
 'Raising_of_Lazarus': ('ODEF 1102', 'Q4F6 0729', ''),
 'Resurrection_horizontal': ('P0F1', wk('P0') + ' P1F1', ''),
 'Sacred_Heart_Venite_ad_me': ('H2F6', 'H3F7 1017', ''),
 'Sacred_Heart_horizontal': ('H2F6', 'H3F7 1017', ''),
 'Sacred_Heart_vertical': ('H2F6', 'H3F7 1017', ''),
 'Saint_Andrew': ('1130', '1129', ''),
 'Saint_Anne': ('0726', '0816 0908', ''),
 'Saint_Anne_2': ('0726', '0816 0908', ''),
 'Saint_Bartholomew': ('0824', '', ''),
 'Saint_Bartholomew_2': ('0824', '', ''),
 'Saint_Bernard_Mass': ('0820', 'CONP', ''),
 'Saint_James': ('0725', '0724', ''),
 'Saint_James_2': ('0725', '0724', ''),
 'Saint_Joachim': ('0816', '0726 0908', ''),
 'Saint_Joachim_2': ('0816', '0726 0908', ''),
 'Saint_John': ('1227', '0103 0506 APEX', ''),
 'Saint_Joseph_Patron_of_the_Church': ('P2F4', '0319 0501b', ''),
 'Saint_Joseph_horizontal': ('0319', 'P2F4 0501b', ''),
 'Saint_Joseph_vertical': ('0319', 'P2F4 0501b', ''),
 'Saint_Lawrence': ('0810', '0809b', ''),
 'Saint_Lawrence_2': ('0810', '0809b', ''),
 'Saint_Louis': ('0825', '', ''),
 'Saint_Luke': ('1018', 'APEX', ''),
 'Saint_Luke_2': ('1018', 'APEX', ''),
 'Saint_Mark': ('0425', 'APEX APTP', ''),
 'Saint_Mark_2': ('0425', 'APEX APTP', ''),
 'Saint_Matthew': ('0921', 'APEX', ''),
 'Saint_Matthew_2': ('0921', 'APEX', ''),
 'Saint_Matthias': ('0224', '0224b', ''),
 'Saint_Michael_choirs_of_angels': ('0929 0508', '1002 0324 1024', ''),
 'Saint_Norbert_receiving_the_Rule': ('0606', '0828 CONP', ''),
 'Saint_Peter': ('0118 0222 0801', '0629 0706 1118', ''),
 'Saint_Peter_and_the_Apostles': ('0629 APEX', '0118 0222 P6F1', ''),
 'Saint_Philip_Neri': ('0526', '', ''),
 'Saint_Raphael': ('1024', wk('09H3') + ' 09H3F1 1002', ''),
 'Saint_Stephen': ('1226', '0102 0803', ''),
 'Saint_Thomas': ('1221', 'P1F1', ''),
 'Saints_Peter_and_Paul': ('0629', '0628b 0630 0706 1118', ''),
 'Saints_Philip_and_James': ('0501 0511', '', ''),
 'Saints_Philip_and_James_2': ('0501 0511', '', ''),
 'Saints_Simon_and_Jude': ('1028', '1027', ''),
 'Samuel': ('H4F1 H1F2 H1F3 H1F4', 'PSAL', ''),
 'Sapientia_aedificavit': ('08H1F1 CBMV', wk('08H1') + ' CDED 0815', ''),
 'Seven_Sacraments_Pieta': ('H1F5', 'Q6F7 0701 Q5F6b 0915', ''),
 'Sinite_parvulos': ('0827 0131', '0515 0621', ''),
 'Transfiguration_horizontal': ('0806', 'Q2F1 Q1F7', ''),
 'Transfiguration_vertical': ('0806', 'Q2F1 Q1F7', ''),
 'Tree_of_Jesse': ('A4F1 0908', '1208 1224 1225 0816 CBMV', ''),
 'Trinity_horizontal': ('H1F1', '', ''),
 'Trinity_vertical': ('H1F1', '', ''),
 'Virgin_of_Mercy': ('0924', 'CBMV CSMS 0822', ''),
 'Visitation_horizontal': ('0702', 'A3F6', ''),
 'Visitation_vertical': ('0702', 'A3F6', ''),
 'Washing_of_the_Feet_vertical': ('Q6F5', '', ''),
 'Woman_of_the_Apocalypse': ('1208 0815', '0531b 0929', ''),
}
for i in range(1, 10):
    D[f'Ornament_Geometric{i}'] = (ANNUM, '*', 'reuse')

rows = list(csv.DictReader(open(os.path.join(src, 'documentation/engravings.csv'), encoding='utf-8-sig'), delimiter=';'))
assert set(D) == {r['name'] for r in rows}, set(D) ^ {r['name'] for r in rows}
out = [
 '# Illustrations available to layout/plan.py: the Pustet engravings (Pustet_Breviary_Engravings,',
 '# reduced in illustrations/ by layout/reduce_illustrations.py).',
 '# file; height (% of the text block; 100 = a page of its own); width (full or half, centred);',
 '# main days; other compatible days (feast codes, space-separated; * = any feast,',
 '# END = end of the book or of a major part, PSAL and OR = next to the fixed psalter block);',
 '# optional flags: off = left out of the pool, notop = never at the top of a page (goes under',
 '# a text or a score), reuse = may serve up to 4 times, more than 20 pages apart (small ornaments).',
 '# Each line is preceded by the subject and the feast it comes from in the breviaries.',
 '# Heights: full width for plates and headpieces, page of its own for the vertical plates and',
 '# frontispieces; ornaments in half width at most, at their size relative to the plates.',
]
for r in rows:
    n = r['name']
    w, h = Image.open(os.path.join(lr, 'illustrations', n + '.png')).size
    ratio = h / w
    scale = 3 if '1901' in r['copy chosen'] else 4
    wo, ho = Image.open(os.path.join(src, 'greyscale_oldtext', n + '.png')).size
    printed = wo / 1200 * 25.4 * 4 / scale        # mm, comparable between volumes
    if (n.startswith('Ornament_') or n in ('Crucifix', 'Crucifixion_medallion')) and n != 'Ornament_Lion_and_Lamb':
        width = 'half'
        wmm = min(55.0, printed / PLATE * 110)
        pct = round(100 * wmm * ratio / (H * 25.4 / 72.27))
    else:
        width = 'full'
        pct = round(100 * ratio * W / H)
        if pct > 80:
            pct = 100
    main, other, flags = D[n]
    other = ' '.join(d for d in dict.fromkeys(other.split()) if d not in main.split())
    out.append(f"# {r['subject']} -- {r['feasts']}")
    line = f'{n}.png;{max(pct, 5)};{width};{main};{other}'
    out.append(line + (f';{flags}' if flags else ''))
open(os.path.join(lr, 'layout/illustrations.csv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(len(rows), 'engravings')
