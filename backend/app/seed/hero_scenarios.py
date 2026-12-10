from datetime import date, timedelta
from typing import Dict, List, Tuple


def get_hero_batch_overrides(as_of: date) -> Dict[Tuple[str, str], List[dict]]:
    """
    Explicit initial batch definitions (qty_on_hand, expiry_date, received_date, batch_no)
    keyed by (facility_code, medicine_code) for the hero and engineered edge cases.
    """
    return {
        # Hero X: Amoxicillin 500 mg (MED-01)
        ("F-A", "MED-01"): [
            {
                "batch_no": "AMOX-A1",
                "qty_received": 40,
                "qty_on_hand": 5,
                "received_date": as_of - timedelta(days=25),
                "manufacture_date": as_of - timedelta(days=120),
                "expiry_date": as_of + timedelta(days=180),
            }
        ],
        ("F-B", "MED-01"): [
            {
                "batch_no": "AMOX-B1",
                "qty_received": 80,
                "qty_on_hand": 50,
                "received_date": as_of - timedelta(days=45),
                "manufacture_date": as_of - timedelta(days=337),
                "expiry_date": as_of + timedelta(days=28),
            },
            {
                "batch_no": "AMOX-B2",
                "qty_received": 60,
                "qty_on_hand": 50,
                "received_date": as_of - timedelta(days=10),
                "manufacture_date": as_of - timedelta(days=155),
                "expiry_date": as_of + timedelta(days=210),
            },
        ],
        ("F-C", "MED-01"): [
            {
                "batch_no": "AMOX-C1",
                "qty_received": 40,
                "qty_on_hand": 20,
                "received_date": as_of - timedelta(days=18),
                "manufacture_date": as_of - timedelta(days=140),
                "expiry_date": as_of + timedelta(days=190),
            }
        ],
        # Hero Y: Insulin 30/70 (MED-02)
        ("F-A", "MED-02"): [
            {
                "batch_no": "INS-A1",
                "qty_received": 100,
                "qty_on_hand": 80,
                "received_date": as_of - timedelta(days=14),
                "manufacture_date": as_of - timedelta(days=180),
                "expiry_date": as_of + timedelta(days=120),
            }
        ],
        ("F-B", "MED-02"): [
            {
                "batch_no": "INS-B1",
                "qty_received": 50,
                "qty_on_hand": 10,
                "received_date": as_of - timedelta(days=20),
                "manufacture_date": as_of - timedelta(days=150),
                "expiry_date": as_of + timedelta(days=150),
            }
        ],
        ("F-C", "MED-02"): [
            {
                "batch_no": "INS-C1",
                "qty_received": 30,
                "qty_on_hand": 15,
                "received_date": as_of - timedelta(days=16),
                "manufacture_date": as_of - timedelta(days=140),
                "expiry_date": as_of + timedelta(days=160),
            }
        ],
        # Hero Z: Metformin 500 mg (MED-03)
        ("F-A", "MED-03"): [
            {
                "batch_no": "MET-A1",
                "qty_received": 40,
                "qty_on_hand": 20,
                "received_date": as_of - timedelta(days=20),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=180),
            }
        ],
        ("F-B", "MED-03"): [
            {
                "batch_no": "MET-B1",
                "qty_received": 40,
                "qty_on_hand": 15,
                "received_date": as_of - timedelta(days=20),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=180),
            }
        ],
        ("F-C", "MED-03"): [
            {
                "batch_no": "MET-C1",
                "qty_received": 90,
                "qty_on_hand": 70,
                "received_date": as_of - timedelta(days=30),
                "manufacture_date": as_of - timedelta(days=495),
                "expiry_date": as_of + timedelta(days=45),
            },
            {
                "batch_no": "MET-C2",
                "qty_received": 50,
                "qty_on_hand": 50,
                "received_date": as_of - timedelta(days=5),
                "manufacture_date": as_of - timedelta(days=240),
                "expiry_date": as_of + timedelta(days=300),
            },
        ],
        # Engineered case 1: Blocked transfer at F-F Periyapatna for Ceftriaxone (MED-08)
        ("F-F", "MED-08"): [
            {
                "batch_no": "CEF-F1",
                "qty_received": 40,
                "qty_on_hand": 5,
                "received_date": as_of - timedelta(days=10),
                "manufacture_date": as_of - timedelta(days=180),
                "expiry_date": as_of + timedelta(days=180),
            }
        ],
        ("F-B", "MED-08"): [
            {
                "batch_no": "CEF-B1",
                "qty_received": 280,
                "qty_on_hand": 240,
                "received_date": as_of - timedelta(days=12),
                "manufacture_date": as_of - timedelta(days=160),
                "expiry_date": as_of + timedelta(days=200),
            }
        ],
        # Engineered case 2: Expired batch at F-D for Metronidazole (MED-09)
        ("F-D", "MED-09"): [
            {
                "batch_no": "METRO-EXP",
                "qty_received": 25,
                "qty_on_hand": 12,
                "received_date": as_of - timedelta(days=90),
                "manufacture_date": as_of - timedelta(days=543),
                "expiry_date": as_of - timedelta(days=3),
            },
            {
                "batch_no": "METRO-OK",
                "qty_received": 60,
                "qty_on_hand": 45,
                "received_date": as_of - timedelta(days=15),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=180),
            },
        ],
        # Engineered case 3: Slow mover at F-E for Atorvastatin (MED-07)
        ("F-E", "MED-07"): [
            {
                "batch_no": "ATOR-E1",
                "qty_received": 160,
                "qty_on_hand": 140,
                "received_date": as_of - timedelta(days=40),
                "manufacture_date": as_of - timedelta(days=465),
                "expiry_date": as_of + timedelta(days=75),
            }
        ],
        # Engineered case 4: Shelf-life rejection on Paracetamol (MED-04)
        # F-D needs Paracetamol (6 units, ~2/day), only donor with surplus is F-E whose batch expires in 22d (< 30d min)
        ("F-D", "MED-04"): [
            {
                "batch_no": "PARA-D1",
                "qty_received": 40,
                "qty_on_hand": 6,
                "received_date": as_of - timedelta(days=18),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=160),
            }
        ],
        ("F-E", "MED-04"): [
            {
                "batch_no": "PARA-E-SHORT",
                "qty_received": 110,
                "qty_on_hand": 90,
                "received_date": as_of - timedelta(days=60),
                "manufacture_date": as_of - timedelta(days=518),
                "expiry_date": as_of + timedelta(days=22),
            }
        ],
        ("F-A", "MED-04"): [
            {
                "batch_no": "PARA-A1",
                "qty_received": 40,
                "qty_on_hand": 22,
                "received_date": as_of - timedelta(days=15),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=220),
            }
        ],
        ("F-B", "MED-04"): [
            {
                "batch_no": "PARA-B1",
                "qty_received": 90,
                "qty_on_hand": 65,
                "received_date": as_of - timedelta(days=15),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=240),
            }
        ],
        ("F-C", "MED-04"): [
            {
                "batch_no": "PARA-C1",
                "qty_received": 65,
                "qty_on_hand": 45,
                "received_date": as_of - timedelta(days=15),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=240),
            }
        ],
        ("F-F", "MED-04"): [
            {
                "batch_no": "PARA-F1",
                "qty_received": 25,
                "qty_on_hand": 12,
                "received_date": as_of - timedelta(days=15),
                "manufacture_date": as_of - timedelta(days=200),
                "expiry_date": as_of + timedelta(days=240),
            }
        ],
    }


def get_hero_rate_override(fac_code: str, med_code: str) -> float | None:
    overrides = {
        ("F-A", "MED-01"): 1.25,
        ("F-B", "MED-01"): 1.35,
        ("F-C", "MED-01"): 1.10,
        ("F-A", "MED-02"): 1.50,
        ("F-B", "MED-02"): 2.00,
        ("F-C", "MED-02"): 0.80,
        ("F-A", "MED-03"): 0.90,
        ("F-B", "MED-03"): 1.15,
        ("F-C", "MED-03"): 1.05,
        ("F-F", "MED-08"): 10.00,
        ("F-B", "MED-08"): 3.00,
        ("F-D", "MED-09"): 1.00,
        ("F-E", "MED-07"): 1.00,
        ("F-D", "MED-04"): 2.00,
        ("F-E", "MED-04"): 1.00,
    }
    return overrides.get((fac_code, med_code))
