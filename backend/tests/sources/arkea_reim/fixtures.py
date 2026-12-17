import json

ASSETS = {
    "version": "v1",
    "data": [
        {
            "product_id": 2,
            "product_code": "TE",
            "product_name": "TRANSITIONS EUROPE",
            "property_nature": "fullownership",
            "nb_unit": 198,
            "unit_value": 183.6,
            "total_value": 36352.8,
            "value_date": "2026-12-17",
        }
    ],
}
HISTORY = {
    "version": "v1",
    "data": [
        {
            "date": "2026-10-07",
            "product_id": 2,
            "product_code": "TE",
            "product_name": "TRANSITIONS EUROPE",
            "type": "Achat de parts nouvelles",
            "amount": 39996,
        }
    ],
}
SNAPSHOT = json.dumps({"assets": ASSETS, "financial_history": HISTORY})
