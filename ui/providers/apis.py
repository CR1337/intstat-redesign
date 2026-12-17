"""The provider APIs the import page can fetch from, in the order it offers them (see providers.api)."""
from types import ModuleType
from typing import Dict

from providers import eurostat_api, fao_api, ilo_api, imf_api, oecd_api, who_api, worldbank_api

API_PROVIDERS: Dict[str, ModuleType] = {
    "eurostat": eurostat_api, "oecd": oecd_api, "worldbank": worldbank_api, "imf": imf_api, "ilo": ilo_api, "fao": fao_api, "who": who_api,
}
