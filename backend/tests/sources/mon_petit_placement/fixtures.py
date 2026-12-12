"""Fictitious API responses shaped like the real Mon Petit Placement ones."""

ACCOUNT_ID = "0190aaaa-0000-7000-8000-000000000001"
ACCOUNT_PATH = f"/v1/user_investment_accounts/{ACCOUNT_ID}"
PROVIDER_PATH = "/v1/providers/1edc4d1a-0000-6000-8000-000000000002"
CONTRACT_TYPE_PATH = "/v1/provider_contract_types/1edc7097-0000-6000-8000-000000000003"
MANAGEMENT_MODE_PATH = "/v1/management_modes/0190bbbb-0000-7000-8000-000000000004"


def account(account_path: str = ACCOUNT_PATH) -> dict:
    return {
        "id": account_path.rsplit("/", 1)[-1],
        "status": "active",
        "lifecycleStatus": "contract-active",
        "reference": "MPP-000123",
        "effectiveDate": "2023-03-15T00:00:00+01:00",
        "provider": PROVIDER_PATH,
        "providerContractType": CONTRACT_TYPE_PATH,
        "managementMode": MANAGEMENT_MODE_PATH,
        "paymentBankAccount": "/v1/bank_accounts/0190cccc-0000-7000-8000-000000000005",
    }


FINANCIAL_CAPITAL = {
    "amount": 3000.01,
    "performance": 12.34,
    "totalInvestAmount": 2700,
    "totalRepurchasedAmount": 1.5,
    "lastValuatedAt": "2026-12-10",
    "annualizedPerformance": 4.56,
    "gain": 301.51,
}

PRODUCTS_CURRENT_VALUES = [
    {
        "amount": 2000.01,
        "investedAmount": 1800,
        "repurchaseAmount": 0,
        "securityUnits": 10.12345,
        "averageAcquisitionAmount": 177.8,
        "performance": 11.11,
        "investmentCompartment": "default",
        "date": "2026-12-10T00:00:00+01:00",
        "product": {"name": "Fonds Alpha", "slug": "fonds-alpha-c"},
    },
    {
        "amount": 1000,
        "investedAmount": 900,
        "repurchaseAmount": 1.5,
        "securityUnits": 4.5,
        "averageAcquisitionAmount": 200,
        "performance": -1.25,
        "investmentCompartment": "default",
        "date": "2026-12-09T00:00:00+01:00",
        "product": {"name": "Fonds Beta", "slug": "fonds-beta-r"},
    },
]


def responses(account_path: str = ACCOUNT_PATH) -> dict[str, object]:
    return {
        "/v1/me": {
            "id": "0190dddd-0000-7000-8000-000000000006",
            "userInvestmentAccounts": [account_path],
        },
        account_path: account(account_path),
        PROVIDER_PATH: {"id": "p", "name": "Assureur Test"},
        CONTRACT_TYPE_PATH: {"id": "c", "name": "Contrat Test Vie"},
        MANAGEMENT_MODE_PATH: {"id": "m", "name": "Libre conseillé"},
        f"{account_path}/user_financial_capital": FINANCIAL_CAPITAL,
        f"{account_path}/products_current_values": PRODUCTS_CURRENT_VALUES,
    }
