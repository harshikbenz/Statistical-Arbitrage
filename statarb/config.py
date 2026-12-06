from pydantic import BaseModel, ConfigDict, Field
from pathlib import Path
import yaml


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    seed: int = 1729
    sessions: int = Field(1500, ge=756)
    dataset: str = "data/synthetic"
    capital: float = Field(100000, gt=0)
    slippage_bps: float = Field(5, ge=0, lt=1000)
    commission_bps: float = Field(1, ge=0, lt=1000)
    borrow_annual: float = Field(.03, ge=0, le=1)
    adv_fraction: float = Field(.01, gt=0, le=.01)
    delay: int = Field(1, ge=1, le=2)


def read(path):
    return Config.model_validate(yaml.safe_load(Path(path).read_text()) or {})
