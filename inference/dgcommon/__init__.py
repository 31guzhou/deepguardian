"""dgcommon：DG 共享基础库（配置、类型、错误、响应、图像、日志）。"""
from .config import Config, DG_ROOT, load_config, load_scenes
from .errors import DGError, ERROR_SPEC
from .response import fail, fail_from_error, new_request_id, ok
from .types import (
    BRANCHES,
    STAGES,
    STAGE_ZH,
    VERDICTS,
    ArbiterResult,
    Cluster,
    DeepEvidence,
    Keypoint,
    MatchPair,
    TraditionalEvidence,
)

__all__ = [
    "Config",
    "DG_ROOT",
    "load_config",
    "load_scenes",
    "DGError",
    "ERROR_SPEC",
    "ok",
    "fail",
    "fail_from_error",
    "new_request_id",
    "ArbiterResult",
    "Cluster",
    "DeepEvidence",
    "Keypoint",
    "MatchPair",
    "TraditionalEvidence",
    "STAGES",
    "BRANCHES",
    "VERDICTS",
    "STAGE_ZH",
]
