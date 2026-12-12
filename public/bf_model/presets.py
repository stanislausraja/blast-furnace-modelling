"""Raw-material presets (chemistry only; flows, blast and geometry are kept).

Indonesian data that is publicly available is limited to product
specifications, not plant analyses, so every value below is labelled with its
basis.  Specification limits ("max"/"min") are used as point values.
"""

PRESETS = [
    {
        "id": "default",
        "name": "Reference furnace (default chemistry)",
        "description": "The original default burden of this simulator.",
        "values": {},          # empty = reset these keys to their defaults
        "keys_from_defaults": True,
        "sources": [],
    },
    {
        "id": "indonesia",
        "name": "Indonesia — Krakatau-type burden (spec-based)",
        "description": (
            "Pellet and lump ore: Krakatau Steel group (PT Krakatau National Resources) iron-ore product "
            "specifications. Sinter: no Indonesian plant analysis is published, so it is derived from the "
            "same group's ore-fines specifications (50/50 blend, Fe 60 %, SiO₂ 6.0 %, Al₂O₃ 2.5 %, LOI 4 %) "
            "fluxed to CaO/SiO₂ = 1.9 and 1.6 % MgO; FeO 8 % assumed. Coke: met coke traded FOB Morowali "
            "(Platts 65/63 CSR assessment: ash 12.5 %, S 0.65 %, VM 1.3 %, TM 5 %). Hot metal: Krakatau "
            "Jasa Industri ranges (mid-points; Mn kept at 0.30 % because the quoted 0.55–0.75 % needs Mn ore, "
            "which is not a burden component here). PCI coal is kept at the default — no Indonesian PCI ultimate "
            "analysis was found."),
        "values": {
            # sinter (derived from KNR fines specs, fluxed)
            "sinter_fe": 55.0, "sinter_feo": 8.0, "sinter_sio2": 5.5, "sinter_al2o3": 2.28,
            "sinter_cao": 10.45, "sinter_mgo": 1.6, "sinter_p2o5": 0.12, "sinter_h2o": 0.0,
            # pellet (KNR pellet spec: Fe 64 min, SiO2 2.5 max, Al2O3 1.0 max, P 0.06 max, H2O 3 max)
            "pellet_fe": 64.0, "pellet_sio2": 2.5, "pellet_al2o3": 1.0, "pellet_p2o5": 0.14, "pellet_h2o": 3.0,
            # lump ore (KNR lump spec: Fe 63 min, SiO2 6.1, Al2O3 1.4, P 0.07, moisture 6 max)
            "lump_fe": 63.0, "lump_sio2": 6.1, "lump_al2o3": 1.4, "lump_p2o5": 0.16, "lump_h2o": 6.0,
            # coke (FOB Morowali spec): C by difference with H 0.3, N 1.0, O ~0.25
            "coke_c": 85.3, "coke_h": 0.3, "coke_n": 1.0, "coke_s": 0.65, "coke_ash": 12.5, "coke_h2o": 5.0,
            # hot metal (Krakatau Jasa Industri: C 4.1-4.4, Si 0.3-0.9, Mn 0.55-0.75*, P 0.03-0.09, S 0.025-0.05)
            "hm_c": 4.25, "hm_si": 0.6, "hm_mn": 0.30, "hm_p": 0.06, "hm_s": 0.035,
        },
        "sources": [
            ["Pellet & lump ore specifications", "PT Krakatau National Resources (Krakatau Steel group), "
             "product page 'Bijih Besi'", "https://ksglobaltrading.co.id/produk/detail/85/bijih-besi"],
            ["Met coke specification, FOB Morowali", "S&P Global Platts subscriber note, 2 Jan 2025",
             "https://www.spglobal.com/energy/en/pricing-benchmarks/our-methodology/subscriber-notes/"
             "010225-platts-launches-6563-csr-metallurgical-coke-fob-indonesia-price-assessment-jan-2"],
            ["Hot-metal composition ranges", "Krakatau Jasa Industri, 'Mengenal tentang Blast Furnace'",
             "https://krakataujasaindustri.com/info-media/artikel/mengenal-tentang-blast-furnace-dan-blast-furnace-complex"],
        ],
    },
]


def presets_meta(defaults):
    out = []
    for p in PRESETS:
        vals = dict(p["values"])
        if p.get("keys_from_defaults"):
            keys = set()
            for q in PRESETS:
                keys |= set(q["values"])
            vals = {k: defaults[k] for k in keys if k in defaults}
        out.append({"id": p["id"], "name": p["name"], "description": p["description"],
                    "values": vals, "sources": p["sources"]})
    return out
