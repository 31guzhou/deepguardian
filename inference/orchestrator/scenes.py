"""场景配置（orchestrator 职责 2，4.3 节）：决定传统通道开关、返回证据与报告模板。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..dgcommon.config import load_scenes

__all__ = ["get_scene", "list_scenes", "evidence_keys", "DEFAULT_SCENE"]

DEFAULT_SCENE = "free"
ALL_EVIDENCE = ["original", "deep_mask", "deep_heatmap", "deep_overlay", "trad_mask", "trad_lines"]


def list_scenes() -> List[str]:
    return sorted(load_scenes().keys())


def get_scene(name: str, cfg: Any = None) -> Dict[str, Any]:
    scenes = load_scenes(cfg) if cfg is not None else load_scenes()
    if not scenes:
        scenes = {DEFAULT_SCENE: {"label": "免费体验", "traditional": True, "evidence": "all", "report_template": "basic"}}
    key = str(name or DEFAULT_SCENE)
    if key not in scenes:
        key = DEFAULT_SCENE
    scene = dict(scenes.get(key, scenes[DEFAULT_SCENE]))
    scene["name"] = key
    scene.setdefault("traditional", True)
    scene.setdefault("evidence", "all")
    scene.setdefault("report_template", "basic")
    scene.setdefault("hash_chain", False)
    return scene


def evidence_keys(scene: Dict[str, Any]) -> List[str]:
    value = scene.get("evidence", "all")
    if value == "all" or value is None:
        return list(ALL_EVIDENCE)
    keys = [str(k) for k in value if str(k) in ALL_EVIDENCE]
    return keys or list(ALL_EVIDENCE)
