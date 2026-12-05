from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from common import RAW, log

GUIDE = ("https://medbox.org/index.php/dl/5e9d82924b9817284241d683 (DGHS National Guideline for "
         "Clinical Management of Dengue Syndrome, 4th ed. 2018, printed 2020, Figure 3 p.4)")
KAYESH = "https://pmc.ncbi.nlm.nih.gov/articles/PMC9866424/"
HOSSAIN = "https://pmc.ncbi.nlm.nih.gov/articles/PMC11446421/"
DON481 = "https://www.who.int/emergencies/disease-outbreak-news/item/2023-DON481"
WB = "https://web.archive.org/web/{ts}id_/https://old.dghs.gov.bd/images/docs/vpr/{d}_dengue_all.pdf"
DASH = "https://dashboard.dghs.gov.bd/pages/heoc_dengue_v1.php"

ANNUAL = [
    (2000, 5551, 93, None, f"{GUIDE}; {KAYESH}", "First DHF epidemic; cases from Dhaka, Chattogram and Khulna cities (guideline text)."),
    (2001, 2430, 44, None, GUIDE, "Deaths read from chart labels of guideline Figure 3."),
    (2002, 6232, 58, None, GUIDE, "Guideline text and Figure 3 give 6,232; OpenDengue V1.3 (MOH-BGD) gives 6,132. 6,232 makes the 2000-2022 total equal Hasan et al. 2024 (244,246), so 6,232 is used."),
    (2003, 486, 10, None, GUIDE, "Figure 3 labels."),
    (2004, 3934, 13, None, GUIDE, "Figure 3 case label partly hidden by the death line; consistent with OpenDengue."),
    (2005, 1048, 4, None, GUIDE, "Figure 3 labels."),
    (2006, 2200, 11, None, GUIDE, "Figure 3 labels."),
    (2007, 466, 0, None, GUIDE, "Figure 3 labels."),
    (2008, 1153, 0, None, GUIDE, "Figure 3 labels."),
    (2009, 474, 0, None, GUIDE, "Figure 3 labels."),
    (2010, 409, 0, None, GUIDE, "Figure 3 labels."),
    (2011, 1359, 6, None, GUIDE, "Figure 3 labels."),
    (2012, 671, 1, None, GUIDE, "Figure 3 labels."),
    (2013, 1749, 2, None, GUIDE, "Figure 3 labels."),
    (2014, 375, 0, None, GUIDE, "Figure 3 labels."),
    (2015, 3162, 6, None, GUIDE, "Figure 3 labels."),
    (2016, 6060, 14, None, GUIDE, "Figure 3 labels."),
    (2017, 2769, 8, None, GUIDE, "Figure 3 labels. Guideline 2000-2017 deaths sum to 270; Mutsuddy et al. 2019 give 268."),
    (2018, 10148, 26, None, f"{GUIDE}; {DON481}", "Same in WHO DON481 Table 1."),
    (2019, 101354, 179, 51810, f"{GUIDE}; https://en.prothomalo.com/amp/story/bangladesh/no-new-dengue-case-in-24-hrs; {HOSSAIN}",
     "179 deaths after DGHS death-review completion (28 Mar 2020); 164 was the interim figure (9 Jan 2020) still used by WHO DON481 and Hasan et al. 2024. OpenDengue V1.3 monthly sum 104,954. Dhaka city cases from Hossain et al. 2024."),
    (2020, 1405, 3, None, f"{KAYESH}; {DASH}", "3 deaths confirmed after review (Kayesh 2023); a figure of 7 reported deaths was seen only in search snippets. COVID-19 likely suppressed reporting. Dashboard yearly chart also gives 1,405."),
    (2021, 28429, 105, 23617, WB.format(ts="20260711045722", d="20211231"), "DGHS 31 Dec 2021 release. Dhaka = patients in Dhaka city hospitals (95 deaths). OpenDengue V1.3 sums to 26,151."),
    (2022, 62382, 281, 39220, WB.format(ts="20260711045541", d="20221231"), "DGHS 31 Dec 2022 release; Dhaka city hospitals (173 deaths). The often-quoted 62,423 adds 41 cases from the 1 Jan 2023 release, which DGHS counts in 2023."),
    (2023, 321179, 1705, 110008, WB.format(ts="20260810154314", d="20231231"), "DGHS 31 Dec 2023 release; Dhaka city admissions 110,008 (980 deaths). Hossain et al. 2024 give 108,733, which is the Dhaka discharged count. Dashboard yearly chart shows 321,017."),
    (2024, 101214, 575, 39133, WB.format(ts="20260711045211", d="20241231"), "DGHS 31 Dec 2024 release: DNCC 21,254 + DSCC 17,879 (343 deaths). Dashboard yearly chart shows 101,211."),
    (2025, 102861, 413, 31682, WB.format(ts="20260711045023", d="20251231"), "DGHS 31 Dec 2025 release: DNCC 17,059 + DSCC 14,623 (262 deaths). 102,562/412 (Ratopati) is the 28 Dec figure and 102,793/413 the 30 Dec figure."),
    (2026, 114251, 352, 25128, DASH, "Year to date, 1 Jan-19 Oct 2026 (dashboard 'Last Updated: 19-Oct-2026'): DNCC 11,902 + DSCC 13,226 (145 deaths). Partial year."),
]

CENSUS_FINAL = ("https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/"
                "office-bbs/2024/12/9ce5bd160bb14a1ab1eabe886adddb9a.pdf")
CENSUS_PRELIM = ("https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/"
                 "office-bbs/2024/12/64cfb2e2a63042c9b96acfc276275836.pdf")
CENSUS_PAGE = "https://bbs.gov.bd/pages/static-pages/6922e0ff933eb65569e297dc"
KEYFEAT = "https://bbs.gov.bd/pages/static-pages/6922df4a933eb65569e2112c"

CENSUS = [
    ("Dhaka North", 5990723, 30531, 5979537, 54),
    ("Dhaka South", 4305063, 39406, 4299345, 75),
    ("Gazipur", 2677715, 8126, 2674697, 57),
    ("Narayanganj", 967951, 13364, 967724, 27),
    ("Chattogram", 3230507, 20788, 3227246, 41),
    ("Cumilla", 440233, 8300, 439414, 27),
    ("Khulna", 719557, 15762, 718735, 31),
    ("Rajshahi", 553288, 5693, 552791, 30),
    ("Sylhet", 532839, 6702, 532426, 27),
    ("Barishal", 419484, 7232, 419351, 30),
    ("Rangpur", 708570, 3445, 708384, 33),
    ("Mymensingh", 577000, 6318, 576722, 33),
]

CITY_LIST = [
    ("Dhaka North", "DNCC", 2011, "yes (Banglapedia)", 54, True, "Split from Dhaka City Corporation in 2011; 18 new wards added in 2017 (36 -> 54)."),
    ("Dhaka South", "DSCC", 2011, "yes (Banglapedia)", 75, True, "Split in 2011; 18 new wards added in 2017 (57 -> 75)."),
    ("Gazipur", "GCC", 2013, "no", 57, True, ""),
    ("Narayanganj", "NCC", 2011, "search snippet", 27, True, ""),
    ("Chattogram", "CCC", 1990, "no", 41, True, ""),
    ("Cumilla", "CuCC", 2011, "no", 27, True, ""),
    ("Khulna", "KCC", 1990, "no", 31, True, ""),
    ("Rajshahi", "RCC", 1991, "search snippet", 30, True, ""),
    ("Sylhet", "SCC", 2001, "search snippet", 42, True, "Expanded 31 Aug 2021 from 27 to 42 wards (about 26.5 -> 79.5 km2); the HDX polygon (27.1 km2) is the pre-2021 boundary."),
    ("Barishal", "BCC", 2002, "search snippet", 30, True, ""),
    ("Rangpur", "RpCC", 2012, "no", 33, True, ""),
    ("Mymensingh", "MCC", 2018, "yes (bdnews24)", 33, True, "Approved 2 Apr 2018 as the 12th city corporation."),
    ("Bogura", "BgCC", 2026, "yes (press: FE, BSS, Observer)", 21, False,
     "13th city corporation, gazetted by the Local Government Division on 14 May 2026 (Bogura municipality plus parts of Sadar and Shahjahanpur upazilas). No open boundary polygon exists yet, so it is not in the downloaded data products. Sources: https://thefinancialexpress.com.bd/national/govt-declares-bogura-city-corporation ; https://observerbd.com/news/575544"),
]


def main() -> None:
    od = pd.read_csv(RAW / "dengue" / "opendengue_bangladesh.csv")
    odn = od[od["extract"] == "national"].groupby("Year")["dengue_total"].sum()
    rows = []
    for y, cases, deaths, dh, src, note in ANNUAL:
        rows.append({"year": y, "cases": cases, "deaths": deaths,
                     "dhaka_city_cases": dh if dh is not None else "",
                     "dhaka_share": round(dh / cases, 3) if dh is not None else "",
                     "period": "1 Jan-19 Oct (year to date)" if y == 2026 else "full year",
                     "opendengue_v13_cases": int(odn[y]) if y in odn.index and y <= 2024 else "",
                     "source_url": src, "note": note})
    a = pd.DataFrame(rows)
    a.to_csv(RAW / "dengue" / "dghs_annual_cases_deaths.csv", index=False)
    chk = a[(a.year >= 2000) & (a.year <= 2022)]
    log(f"2000-2022 total cases {chk.cases.sum():,} (Hasan 2024: 244,246); deaths {chk.deaths.sum()} "
        f"(Hasan 2024: 849, using 164 for 2019)")

    wp = pd.read_csv(RAW / "population" / "city_population_worldpop_totals.csv").set_index("city")
    rows = []
    for city, pop, dens, prelim, wards in CENSUS:
        area = round(pop / dens, 2)
        poly = float(wp.loc[city, "polygon_area_km2"])
        rows.append({"city": city, "city_code": wp.loc[city, "city_code"], "population": pop,
                     "population_preliminary": prelim, "density_per_km2_bbs": dens,
                     "area_km2_bbs_implied": area, "wards_bbs_key_features": wards,
                     "hdx_polygon_area_km2": poly, "polygon_to_bbs_area_ratio": round(poly / area, 3),
                     "worldpop2020_in_polygon": int(wp.loc[city, "worldpop2020_constrained_total"]),
                     "worldpop_to_census_ratio": round(wp.loc[city, "worldpop2020_constrained_total"] / pop, 3),
                     "source_url": CENSUS_FINAL,
                     "source": "BBS Population and Housing Census 2022, National Report Vol. I (Nov 2023), Table 3.2.6, p.56 (enumerated, not PES-adjusted)",
                     "source_preliminary_url": CENSUS_PRELIM, "census_landing_page": CENSUS_PAGE,
                     "wards_source_url": KEYFEAT})
    c = pd.DataFrame(rows)
    assert c.population.sum() == 21122930, c.population.sum()
    c.to_csv(RAW / "population" / "city_corporation_census_2022.csv", index=False)

    pd.DataFrame(CITY_LIST, columns=["city", "city_code", "established_year", "established_verified",
                                     "wards_2026", "in_data_products", "note"]).to_csv(
        RAW / "boundaries" / "city_corporations_list_2026.csv", index=False)
    print(a[["year", "cases", "deaths", "dhaka_share", "opendengue_v13_cases"]].to_string())
    print(c[["city", "population", "area_km2_bbs_implied", "hdx_polygon_area_km2",
             "polygon_to_bbs_area_ratio", "worldpop_to_census_ratio"]].to_string())


if __name__ == "__main__":
    main()
