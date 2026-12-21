"""Crop catalogue for Saudi Arabia (started as the Al-Qassim pilot).

Every number here comes from a published reference, cited per field, and is
meant to be reviewed by an agronomist before commercial use:

* Kc and stage lengths: FAO-56 (Allen et al., 1998), Tables 11 and 12. Stage
  lengths use the arid/desert examples where FAO-56 lists one.
* Salinity tolerance (threshold ECe and % yield loss per dS/m): Maas & Hoffman
  (1977) as tabulated in FAO-29 Rev.1 (Ayers & Westcot, 1985), Table 4.
* Temperature and pH ranges: optimal ranges in the style of FAO ECOCROP,
  rounded. These are the least certain inputs and are configurable.
* Planting windows: the months a crop is sown somewhere in the Kingdom. The
  recommender tries each month at the chosen site and keeps the best one, so
  the central winter calendar, the cooler highland spring (Asir, Al-Baha,
  Taif) and the Jazan summer season all come out of the same list.
* Regional crops (sorghum, grapes, olive, citrus) cover the south-west
  lowlands, the highlands and the olive belt of Al-Jouf and Tabuk.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class CropProfile:
    key: str
    name_en: str
    name_ar: str
    category: str
    # FAO-56
    kc_ini: float
    kc_mid: float
    kc_end: float
    stage_days: tuple[int, int, int, int]  # initial, development, mid, late
    # Maas & Hoffman salinity response
    ece_threshold: float  # dS/m, no yield loss below this
    ece_slope: float  # % yield loss per dS/m above threshold
    # Optimal growing-season mean temperature and soil pH
    temp_opt: tuple[float, float]
    temp_abs: tuple[float, float]
    ph_opt: tuple[float, float]
    ph_abs: tuple[float, float]
    planting_months: tuple[int, ...]
    perennial: bool = False
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["season_days"] = sum(self.stage_days)
        return d


CROPS: dict[str, CropProfile] = {
    c.key: c
    for c in [
        CropProfile(
            key="wheat",
            name_en="Wheat",
            name_ar="القمح",
            category="cereal",
            kc_ini=0.3, kc_mid=1.15, kc_end=0.25,
            stage_days=(20, 25, 60, 30),
            ece_threshold=6.0, ece_slope=7.1,
            temp_opt=(15, 23), temp_abs=(5, 32),
            ph_opt=(6.0, 8.0), ph_abs=(5.0, 8.7),
            planting_months=(11, 12),
            notes=["Wheat area in Saudi Arabia is regulated; check current MEWA policy."],
        ),
        CropProfile(
            key="barley",
            name_en="Barley",
            name_ar="الشعير",
            category="cereal",
            kc_ini=0.3, kc_mid=1.15, kc_end=0.25,
            stage_days=(15, 25, 50, 30),
            ece_threshold=8.0, ece_slope=5.0,
            temp_opt=(12, 22), temp_abs=(3, 32),
            ph_opt=(6.0, 8.5), ph_abs=(5.0, 9.0),
            planting_months=(11, 12),
        ),
        CropProfile(
            key="tomato",
            name_en="Tomato",
            name_ar="الطماطم",
            category="vegetable",
            kc_ini=0.6, kc_mid=1.15, kc_end=0.80,
            stage_days=(30, 40, 40, 25),
            ece_threshold=2.5, ece_slope=9.9,
            temp_opt=(20, 27), temp_abs=(10, 35),
            ph_opt=(5.5, 7.5), ph_abs=(4.5, 8.3),
            planting_months=(9, 10, 1, 2, 3),
        ),
        CropProfile(
            key="potato",
            name_en="Potato",
            name_ar="البطاطس",
            category="vegetable",
            kc_ini=0.5, kc_mid=1.15, kc_end=0.75,
            stage_days=(25, 30, 45, 30),
            ece_threshold=1.7, ece_slope=12.0,
            temp_opt=(15, 20), temp_abs=(7, 30),
            ph_opt=(5.0, 7.0), ph_abs=(4.5, 8.5),
            planting_months=(1, 2, 8, 9, 10),
            notes=[
                "Very salt sensitive; needs good-quality irrigation water.",
                "Upper pH limit raised from ECOCROP's 8.0 to 8.5: Hail, Al-Jouf and Tabuk grow potatoes commercially on pH 8 calcareous soils.",
            ],
        ),
        CropProfile(
            key="onion",
            name_en="Onion (dry)",
            name_ar="البصل",
            category="vegetable",
            kc_ini=0.7, kc_mid=1.05, kc_end=0.75,
            stage_days=(15, 25, 70, 40),
            ece_threshold=1.2, ece_slope=16.0,
            temp_opt=(13, 24), temp_abs=(5, 32),
            ph_opt=(6.0, 7.5), ph_abs=(5.0, 8.5),
            planting_months=(10, 11),
        ),
        CropProfile(
            key="alfalfa",
            name_en="Alfalfa (one cutting cycle)",
            name_ar="البرسيم (دورة حش واحدة)",
            category="forage",
            kc_ini=0.40, kc_mid=0.95, kc_end=0.90,
            stage_days=(10, 30, 25, 10),
            ece_threshold=2.0, ece_slope=7.3,
            temp_opt=(15, 28), temp_abs=(5, 38),
            ph_opt=(6.5, 8.0), ph_abs=(5.5, 8.5),
            planting_months=(10, 11),
            notes=["Values cover one cutting cycle; a year has several. Very high water use."],
        ),
        CropProfile(
            key="date_palm",
            name_en="Date palm (mature, 1 year)",
            name_ar="النخيل",
            category="tree",
            kc_ini=0.90, kc_mid=0.95, kc_end=0.95,
            stage_days=(140, 0, 220, 5),
            ece_threshold=4.0, ece_slope=3.6,
            temp_opt=(25, 35), temp_abs=(12, 48),
            ph_opt=(6.5, 8.5), ph_abs=(5.5, 9.0),
            planting_months=(1,),
            perennial=True,
            notes=["Perennial; the water budget covers one calendar year from January."],
        ),
        CropProfile(
            key="sorghum",
            name_en="Sorghum (grain)",
            name_ar="الذرة الرفيعة",
            category="cereal",
            kc_ini=0.3, kc_mid=1.00, kc_end=0.55,
            stage_days=(20, 35, 40, 30),
            ece_threshold=6.8, ece_slope=16.0,
            temp_opt=(24, 33), temp_abs=(12, 40),
            ph_opt=(5.5, 7.5), ph_abs=(5.0, 8.5),
            planting_months=(3, 4, 7, 8),
            notes=["Traditional summer cereal of the Jazan and Tihama plains; heat and drought hardy."],
        ),
        CropProfile(
            key="grape",
            name_en="Grapes (table, 1 season)",
            name_ar="العنب",
            category="tree",
            kc_ini=0.30, kc_mid=0.85, kc_end=0.45,
            stage_days=(20, 40, 120, 60),
            ece_threshold=1.5, ece_slope=9.6,
            temp_opt=(18, 28), temp_abs=(10, 36),
            ph_opt=(5.5, 7.5), ph_abs=(4.5, 8.5),
            planting_months=(3,),
            perennial=True,
            notes=["Perennial; the season runs from budbreak in March. Grown in Taif, Al-Baha, Hail and Tabuk."],
        ),
        CropProfile(
            key="olive",
            name_en="Olive (1 season)",
            name_ar="الزيتون",
            category="tree",
            kc_ini=0.65, kc_mid=0.70, kc_end=0.70,
            stage_days=(30, 90, 60, 90),
            ece_threshold=4.0, ece_slope=7.0,
            temp_opt=(16, 27), temp_abs=(8, 36),
            ph_opt=(6.5, 8.5), ph_abs=(5.5, 9.0),
            planting_months=(3,),
            perennial=True,
            notes=[
                "Perennial; Al-Jouf and Tabuk hold most Saudi olive orchards.",
                "Salinity values are approximate: olive is rated moderately tolerant without a published Maas-Hoffman slope.",
            ],
        ),
        CropProfile(
            key="citrus",
            name_en="Citrus (orange, 1 year)",
            name_ar="الحمضيات",
            category="tree",
            kc_ini=0.70, kc_mid=0.65, kc_end=0.70,
            stage_days=(60, 90, 120, 95),
            ece_threshold=1.7, ece_slope=16.0,
            temp_opt=(22, 30), temp_abs=(13, 38),
            ph_opt=(6.0, 7.5), ph_abs=(5.0, 8.5),
            planting_months=(1,),
            perennial=True,
            notes=["Perennial; salt sensitive. Kc for about 70% canopy without ground cover (FAO-56)."],
        ),
    ]
}


def get_crop(key: str) -> CropProfile:
    try:
        return CROPS[key]
    except KeyError as e:
        raise KeyError(f"unknown crop '{key}'. Known: {', '.join(CROPS)}") from e
