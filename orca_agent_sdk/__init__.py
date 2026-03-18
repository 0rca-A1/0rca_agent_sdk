try:
    from .agent import OrcaAgent
    from .cdc_agent import CryptoComAgent as CDCAgent
    from .contract_agent import ContractAgent
    from .adapters import LangchainOrcaTool, CrewAIOrcaTask
except (ImportError, ModuleNotFoundError) as e:
    # Optional backends (crewai, agno, etc.) might be missing
    pass

from .config import AgentConfig
from .core.wallet import create_or_load_avalanche_wallet
from .core.avalanche_client import to_token_units, from_token_units, USDT_DECIMALS
from .kite_client import KiteClient

__all__ = [
    "OrcaAgent", 
    "CDCAgent", 
    "ContractAgent", 
    "AgentConfig", 
    "LangchainOrcaTool", 
    "CrewAIOrcaTask",
    "create_or_load_avalanche_wallet",
    "to_token_units",
    "from_token_units", 
    "USDT_DECIMALS",
    "KiteClient"
]
