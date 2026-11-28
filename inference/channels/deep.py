"""深度双模型通道（B-D1 ~ B-D4，方案 3.1 / 契约 4.1）。

设计要点：
- 单例+预热：MVSSNet(constrain=True)+ResFCN，load_state_dict(strict=True)、to(device).eval()，
  zeros(1,3,512,512) 预热并记 warmup_ms（3.1.2 第 1-2 步）；
- 预处理：512×512 直接拉伸（未 letterbox，X-06）、BGR→RGB、ImageNet mean/std 归一化
  （复用原仓库 common.transforms.to_tensor，失败按同数值本地实现）；
- 前向：两模型均取 out[1]，sigmoid 后 512 域 0.7/0.3 融合，只回投一次到原图 H×W（3.1.2）；
- 派生（3.1.1）：deep_mask=(soft>=0.50)*255、peak=max、pixel_cov_deep=mean(mask>0)、
  is_tampered=(peak>=0.50 and cov>=0.001)、confidence 按 3.1.1 单调映射；
- 降级（3.1.4）：CUDA OOM → empty_cache 重试 1 次 → 仍 OOM 转 CPU 并标 degraded；
- 联调（契约第 9 节）：backend=stub 或 auto+allow_stub=true 走 StubChannel，固定矩形
  soft=0.85，notes 标 "stub_backend=true, 非真实推理（待核查）"。

顶层只 import numpy / 标准库 / dgcommon / 本包；torch、cv2 一律函数内延迟 import。
"""
from __future__ import annotations

import importlib
import importlib.util
import threading
import time
from typing import Any, Dict, Optional, Tuple

import numpy as np

from ..assets import legacy as legacy_assets
from ..dgcommon.config import load_config
from ..dgcommon.errors import DGError
from ..dgcommon.types import DeepEvidence

__all__ = [
    "DeepChannel",
    "TorchChannel",
    "StubChannel",
    "build_channel",
    "get_channel",
    "reset_channel",
    "health",
    "probe",
]

# 方案 3.1.3 参数表；mean/std 与 common/transforms.py:9-10 一致
_INPUT_SIZE = 512
_W_MVSS, _W_RESFCN = 0.7, 0.3
_MEAN = (0.485, 0.456, 0.406)
_STD = (0.229, 0.224, 0.225)
_STUB_SOFT = 0.85
_STUB_NOTE = "stub_backend=true, 非真实推理（待核查）"
_IMG_NOTE = "aspect_preserved=false"

# 进程内 GPU 互斥（契约 4.1）；跨进程锁由 store/redis 的 dg:lock:gpu 兜底
_GPU_LOCK = threading.Lock()
_CHANNEL_LOCK = threading.Lock()
_CHANNEL: Optional["DeepChannel"] = None

def _cfg_get(cfg: Any, dotted: str, default: Any = None) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            value = getter(dotted, default)
        except TypeError:
            value = getter(dotted)
        return default if value is None else value
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return default if node is None else node

def _torch_available() -> bool:
    try:
        return importlib.util.find_spec("torch") is not None
    except (ImportError, ValueError):
        return False

def _ensure_bgr(image_bgr: Any) -> Tuple[np.ndarray, bool]:
    """校验/归一化为 BGR uint8 HxWx3；返回 (image, color_converted)。"""
    arr = np.asarray(image_bgr)
    converted = False
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
        converted = True
    if arr.ndim != 3 or arr.shape[0] < 2 or arr.shape[1] < 2:
        raise DGError("invalid_image", "深度通道需要 HxW 或 HxWx3 图像，收到 shape=%s" % (arr.shape,))
    if arr.shape[2] == 4:
        arr = arr[:, :, :3]
        converted = True
    if arr.shape[2] != 3:
        raise DGError("invalid_image", "深度通道需要 3 通道图像，收到 shape=%s" % (arr.shape,))
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
        converted = True
    return np.ascontiguousarray(arr), converted

def _resize_rgb512(image_bgr: np.ndarray) -> np.ndarray:
    """512×512 直接拉伸 + BGR→RGB（沿用现有 MVSS 契约，未 letterbox）。"""
    from ..dgcommon import imaging  # numpy 安全；cv2/PIL 在函数内按需加载

    resized = imaging.resize(image_bgr, (_INPUT_SIZE, _INPUT_SIZE))
    if resized.ndim == 2:
        resized = np.stack([resized] * 3, axis=-1)
    if resized.shape[2] == 4:
        resized = resized[:, :, :3]
    return np.ascontiguousarray(resized[:, :, ::-1])

def _fit_soft(soft: np.ndarray, height: int, width: int) -> np.ndarray:
    """soft 尺寸不符时按最近邻回投（正常路径不触发，仅防御）。"""
    soft = np.asarray(soft, dtype=np.float32)
    if soft.ndim != 2:
        soft = np.squeeze(soft)
    if soft.ndim != 2:
        raise DGError("internal_error", "soft 不是二维概率图，shape=%s" % (soft.shape,))
    if soft.shape == (height, width):
        return soft
    ys = np.linspace(0, soft.shape[0] - 1, height).round().astype(np.int64)
    xs = np.linspace(0, soft.shape[1] - 1, width).round().astype(np.int64)
    return soft[np.ix_(ys, xs)]

def _looks_oom(exc: BaseException, torch_mod: Any, device: str) -> bool:
    if str(device) != "cuda":
        return False
    oom_cls = getattr(getattr(torch_mod, "cuda", None), "OutOfMemoryError", None)
    if isinstance(oom_cls, type) and isinstance(exc, oom_cls):
        return True
    msg = str(exc).lower()
    return "out of memory" in msg or ("cuda" in msg and "memory" in msg)

def _finalize(channel: "DeepChannel", soft: np.ndarray, image_bgr: np.ndarray, pre_ms: float,
              deep_ms: float, cfg: Any, notes: list, color_converted: bool) -> DeepEvidence:
    """把 soft 转成 DeepEvidence（3.1.1 全部派生字段 + 三类深度证据图）。"""
    height, width = image_bgr.shape[:2]
    soft = _fit_soft(soft, height, width).astype(np.float32, copy=False)
    np.clip(soft, 0.0, 1.0, out=soft)
    mask_thr = float(_cfg_get(cfg, "deep.mask_threshold", 0.50))
    peak_thr = float(_cfg_get(cfg, "deep.peak_threshold", 0.50))
    min_cov = float(_cfg_get(cfg, "deep.min_area_ratio", 0.001))
    deep_mask = (soft >= mask_thr).astype(np.uint8) * 255
    peak = float(soft.max()) if soft.size else 0.0
    pixel_cov = float((deep_mask > 0).mean()) if deep_mask.size else 0.0
    is_tampered = bool(peak >= peak_thr and pixel_cov >= min_cov)
    confidence = round(100.0 * peak if is_tampered else 100.0 * (1.0 - peak), 1)
    note_list = list(notes)
    if _IMG_NOTE not in note_list:
        note_list.append(_IMG_NOTE)
    ev = DeepEvidence(
        soft=soft, deep_mask=deep_mask, peak=peak, pixel_cov_deep=pixel_cov, max_score=peak,
        is_tampered=is_tampered, confidence=confidence, device=channel.device,
        degraded=bool(channel.degraded), degraded_reason=channel.degraded_reason if channel.degraded else None,
        aspect_preserved=False, color_converted=bool(color_converted),
        fusion_enabled=bool(getattr(channel, "fusion_enabled", True)),
        timings={"pre": round(float(pre_ms), 3), "deep": round(float(deep_ms), 3)},
        notes=note_list, model_ver=dict(channel.model_ver), shape=[int(height), int(width)],
    )
    # 契约 4.1：images 至少含 deep_mask/deep_heatmap/deep_overlay（复用证据模块；失败不致命）
    try:
        from ..evidence import render

        composed = render.compose(image_bgr, ev, None, soft, cfg)
        ev.images = {k: composed[k] for k in ("deep_mask", "deep_heatmap", "deep_overlay") if k in composed}
    except Exception as exc:  # noqa: BLE001 - 出图失败不影响深度推理
        ev.notes.append("evidence_render_failed: %s（深度结果不受影响）" % exc)
    return ev

class DeepChannel:
    """深度通道基类（契约 4.1）：available/device/warmup_ms/model_ver/backend + infer。"""

    def __init__(self, cfg: Any = None) -> None:
        self.cfg = cfg
        self.backend = "unavailable"
        self.available = False
        self.device = "cpu"
        self.warmup_ms = 0.0
        self.model_ver: Dict[str, str] = {}
        self.fusion_enabled = bool(_cfg_get(cfg, "deep.fusion_enabled", True))
        self.degraded = False
        self.degraded_reason: Optional[str] = None
        self.detail = ""

    def infer(self, image_bgr: np.ndarray) -> DeepEvidence:
        raise DGError("detector_unavailable", "深度通道未初始化（%s）" % (self.detail or self.backend))

class StubChannel(DeepChannel):
    """确定性 stub（契约第 9 节）：固定中心矩形 soft=0.85，仅联调，非真实推理。"""

    def __init__(self, cfg: Any = None) -> None:
        super().__init__(cfg)
        self.backend, self.available, self.device = "stub", True, "cpu"
        self.model_ver = {"mvssnet": "stub", "resfcn": "stub"}
        self.detail = "stub 后端（无 torch 或显式配置），固定矩形输出，结果待核查"

    def infer(self, image_bgr: np.ndarray) -> DeepEvidence:
        started = time.perf_counter()
        image, color_converted = _ensure_bgr(image_bgr)
        height, width = image.shape[:2]
        y0, x0 = max(0, height // 4), max(0, width // 4)
        y1, x1 = min(height, max(y0 + 1, 3 * height // 4)), min(width, max(x0 + 1, 3 * width // 4))
        soft = np.zeros((height, width), dtype=np.float32)
        soft[y0:y1, x0:x1] = _STUB_SOFT
        pre_ms = (time.perf_counter() - started) * 1000.0
        notes = [_STUB_NOTE, "stub 固定中心矩形 soft=0.85（确定性输出，不读取图像内容）", "resize=direct_512x512（stub 不实际缩放）"]
        return _finalize(self, soft, image, pre_ms, 0.0, self.cfg, notes, color_converted)

class TorchChannel(DeepChannel):
    """真实双模型通道（MVSSNet + ResFCN 0.7/0.3；方案 3.1.2）。"""

    def __init__(self, cfg: Any = None) -> None:
        super().__init__(cfg)
        self._torch = self._F = self._mvss = self._resfcn = None
        self._device = "cpu"

    # ---- 初始化：加载权重、设备选择、预热（3.1.2 第 1-2 步） ----
    def load(self, cfg: Any) -> "TorchChannel":
        self.cfg = cfg
        try:
            torch_mod = importlib.import_module("torch")
            functional = importlib.import_module("torch.nn.functional")
        except Exception as exc:  # noqa: BLE001
            raise DGError("detector_unavailable", "torch 不可用: %s" % exc)
        self._torch, self._F = torch_mod, functional
        self._device = self._choose_device(torch_mod, cfg)
        self.fusion_enabled = bool(_cfg_get(cfg, "deep.fusion_enabled", True))
        keys = ["mvssnet_casia"] + (["resfcn_casia"] if self.fusion_enabled else [])
        metas = {key: legacy_assets.weight_meta(cfg, key) for key in keys}
        for key, meta in metas.items():
            if not meta["exists"]:
                raise DGError("detector_unavailable", "权重缺失: %s" % meta["path"],
                              details={"weight": key, "path": meta["path"]})
        try:
            mvss_mod = legacy_assets.import_legacy("models.mvssnet", cfg)
            # constrain=True 会额外构造 ResNet50(pretrained=True)，离线环境需预置 TORCH_HOME（方案 1.1 #1）
            mvss = mvss_mod.get_mvss(backbone="resnet50", pretrained_base=True, nclass=1,
                                     sobel=True, constrain=True, n_input=3)
            resfcn = None
            if self.fusion_enabled:
                resfcn_mod = legacy_assets.import_legacy("models.resfcn", cfg)
                resfcn = resfcn_mod.ResFCN(nclass=1)
        except DGError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise DGError("detector_unavailable", "模型构造失败: %s" % exc)
        self._load_state(torch_mod, mvss, metas["mvssnet_casia"]["path"])
        if resfcn is not None:
            self._load_state(torch_mod, resfcn, metas["resfcn_casia"]["path"])
        self._mvss = mvss.to(self._device).eval()
        self._resfcn = resfcn.to(self._device).eval() if resfcn is not None else None
        self.model_ver = {"mvssnet": str(metas["mvssnet_casia"]["sha256_8"] or "unknown")}
        if self.fusion_enabled:
            self.model_ver["resfcn"] = str(metas["resfcn_casia"]["sha256_8"] or "unknown")
        self.backend, self.available = "torch", True
        self.detail = ("MVSSNet+ResFCN ready device=%s" if self.fusion_enabled else
                       "MVSSNet only（fusion_enabled=false，单模型基线）device=%s") % self._device
        self.warmup_ms = 0.0
        if bool(_cfg_get(cfg, "deep.warmup", True)):
            started = time.perf_counter()
            try:
                self._run_with_oom(torch_mod.zeros(1, 3, _INPUT_SIZE, _INPUT_SIZE, dtype=torch_mod.float32),
                                   _INPUT_SIZE, _INPUT_SIZE)
            except DGError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise DGError("detector_unavailable", "预热失败: %s" % exc)
            self.warmup_ms = (time.perf_counter() - started) * 1000.0
        self.device = self._device
        return self

    @staticmethod
    def _choose_device(torch_mod: Any, cfg: Any) -> str:
        want = str(_cfg_get(cfg, "deep.device", "auto") or "auto").lower()
        cuda_ok = False
        try:
            cuda_ok = bool(torch_mod.cuda.is_available())
        except Exception:  # noqa: BLE001
            cuda_ok = False
        if want == "cpu":
            return "cpu"
        if want == "cuda":
            if not cuda_ok:
                raise DGError("detector_unavailable", "deep.device=cuda 但 CUDA 不可用")
            return "cuda"
        return "cuda" if cuda_ok else "cpu"

    @staticmethod
    def _load_state(torch_mod: Any, model: Any, path: str) -> None:
        try:
            state = torch_mod.load(str(path), map_location="cpu", weights_only=True)
        except TypeError:  # 旧版 torch 没有 weights_only 参数
            state = torch_mod.load(str(path), map_location="cpu")
        model.load_state_dict(state, strict=True)

    # ---- 前向：GPU 锁 + OOM 降级（3.1.4） ----
    def _forward(self, x: Any, height: int, width: int) -> np.ndarray:
        torch_mod, functional = self._torch, self._F
        timeout = float(_cfg_get(self.cfg, "deep.gpu_lock_timeout_s", 30) or 0)
        acquired = _GPU_LOCK.acquire(timeout=timeout) if timeout > 0 else _GPU_LOCK.acquire()
        if not acquired:
            raise DGError("internal_error", "GPU 推理锁等待超时（%.1fs）" % timeout)
        try:
            with torch_mod.inference_mode():
                out_m = self._mvss(x)  # MVSSNet.forward -> (res1, x0)
                p_m = torch_mod.sigmoid(out_m[1]).float()
                if self._resfcn is not None:
                    out_r = self._resfcn(x)  # ResFCN.forward -> (0, x0)
                    p_r = torch_mod.sigmoid(out_r[1]).float()
                    p512 = _W_MVSS * p_m + _W_RESFCN * p_r  # 512 域先融合，只回投一次
                else:
                    p512 = p_m  # fusion_enabled=false：单模型基线（P1 验收对照）
                soft = functional.interpolate(p512, size=(height, width), mode="bilinear",
                                              align_corners=False)[0, 0]
                return soft.detach().cpu().numpy().astype(np.float32)
        finally:
            _GPU_LOCK.release()

    def _run_with_oom(self, x: Any, height: int, width: int) -> np.ndarray:
        torch_mod = self._torch
        x = x.to(self._device)
        try:
            return self._forward(x, height, width)
        except DGError:
            raise
        except Exception as exc:  # noqa: BLE001
            if not _looks_oom(exc, torch_mod, self._device):
                raise DGError("internal_error", "深度前向失败: %s" % exc)
        try:
            torch_mod.cuda.empty_cache()
        except Exception:  # noqa: BLE001
            pass
        try:
            return self._forward(x, height, width)  # OOM 后重试 1 次
        except Exception as exc2:  # noqa: BLE001
            if not _looks_oom(exc2, torch_mod, self._device) or self._device != "cuda":
                raise DGError("internal_error", "CUDA OOM 重试仍失败: %s" % exc2)
        self._move_to_cpu(torch_mod)
        self.degraded, self.degraded_reason = True, "cuda_oom_fallback_cpu"
        self.detail = "CUDA OOM 后降级 CPU（degraded=true）"
        try:
            return self._forward(x.to("cpu"), height, width)
        except Exception as exc3:  # noqa: BLE001
            raise DGError("detector_unavailable", "降 CPU 后推理仍失败: %s" % exc3)

    def _move_to_cpu(self, torch_mod: Any) -> None:
        for model in (self._mvss, self._resfcn):
            try:
                model.to("cpu")
            except Exception:  # noqa: BLE001
                pass
        self._device = self.device = "cpu"
        try:
            torch_mod.cuda.empty_cache()
        except Exception:  # noqa: BLE001
            pass

    # ---- 预处理（3.1.2 第 3 步） ----
    def _prepare_tensor(self, rgb512: np.ndarray) -> Tuple[Any, str]:
        torch_mod = self._torch
        note = "preprocess=local_imagenet_normalize（原仓库 common.transforms.to_tensor 不可用；mean/std 同 transforms.py:9-10）"
        tensor = None
        try:
            to_tensor = getattr(legacy_assets.import_legacy("common.transforms", self.cfg), "to_tensor", None)
            if callable(to_tensor):
                tensor = to_tensor(rgb512)
                note = "preprocess=legacy:common.transforms.to_tensor + imagenet_normalize（mean/std 同 transforms.py:9-10）"
        except Exception:  # noqa: BLE001 - 原仓库 transforms 不可用时按同样数值本地实现
            tensor = None
        if tensor is None:
            arr = np.ascontiguousarray(rgb512.transpose(2, 0, 1)).astype(np.float32) / 255.0
            tensor = torch_mod.from_numpy(arr)
        tensor = tensor.float()
        if tensor.dim() == 3:
            tensor = tensor.unsqueeze(0)
        if tensor.dim() != 4 or tensor.shape[1] != 3:
            raise DGError("internal_error", "预处理张量形状异常: %s" % (tuple(tensor.shape),))
        mean = torch_mod.tensor(_MEAN, dtype=tensor.dtype).view(1, 3, 1, 1)
        std = torch_mod.tensor(_STD, dtype=tensor.dtype).view(1, 3, 1, 1)
        return ((tensor - mean) / std).contiguous(), note

    def infer(self, image_bgr: np.ndarray) -> DeepEvidence:
        started = time.perf_counter()
        image, color_converted = _ensure_bgr(image_bgr)
        height, width = image.shape[:2]
        rgb512 = _resize_rgb512(image)
        pre_ms = (time.perf_counter() - started) * 1000.0
        tensor, pre_note = self._prepare_tensor(rgb512)
        fwd_started = time.perf_counter()
        soft = self._run_with_oom(tensor, height, width)
        deep_ms = (time.perf_counter() - fwd_started) * 1000.0
        notes = [pre_note, "resize=direct_512x512（未 letterbox，X-06 定位失真）"]
        return _finalize(self, soft, image, pre_ms, deep_ms, self.cfg, notes, color_converted)

def _resolve_backend(cfg: Any) -> Tuple[Optional[str], str]:
    if not bool(_cfg_get(cfg, "deep.enabled", True)):
        return None, "deep.enabled=false"
    backend = str(_cfg_get(cfg, "deep.backend", "auto") or "auto").lower()
    torch_ok = _torch_available()
    if backend == "stub":
        return "stub", "deep.backend=stub（仅联调，结果待核查）"
    if backend == "torch":
        return ("torch", "torch 可用") if torch_ok else (None, "deep.backend=torch 但 torch 未安装")
    if backend == "auto":
        if torch_ok:
            return "torch", "torch 可用（auto）"
        if bool(_cfg_get(cfg, "deep.allow_stub", False)):
            return "stub", "torch 不可用且 deep.allow_stub=true，回退 stub（待核查）"
        return None, "torch 未安装且 deep.allow_stub=false"
    return None, "未知 deep.backend=%s" % backend

def build_channel(cfg: Any = None) -> DeepChannel:
    """构建深度通道：加载权重 + 预热；不可用/失败抛 DGError("detector_unavailable")。"""
    cfg = cfg or load_config()
    backend, detail = _resolve_backend(cfg)
    if backend == "stub":
        return StubChannel(cfg)
    if backend == "torch":
        try:
            return TorchChannel(cfg).load(cfg)
        except DGError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise DGError("detector_unavailable", "深度通道初始化失败: %s" % exc)
    raise DGError("detector_unavailable", "深度通道不可用: %s" % detail,
                  details={"backend": "unavailable", "detail": detail})

def get_channel(cfg: Any = None) -> DeepChannel:
    """进程内单例（契约 4.1）；首次调用时才加载权重。"""
    global _CHANNEL
    if _CHANNEL is not None:
        return _CHANNEL
    with _CHANNEL_LOCK:
        if _CHANNEL is None:
            _CHANNEL = build_channel(cfg)
    return _CHANNEL

def reset_channel() -> None:
    """测试用：清空单例（模型交给 GC 回收）。"""
    global _CHANNEL
    with _CHANNEL_LOCK:
        _CHANNEL = None

def health() -> Dict[str, Any]:
    """通道健康（契约 4.1）：未初始化不加载权重、不抛异常。"""
    channel = _CHANNEL
    if channel is None:
        return {"available": False, "device": "cpu", "warmup_ms": 0.0, "model_ver": {},
                "backend": "unavailable", "detail": "not_initialised"}
    return {"available": bool(channel.available), "device": channel.device,
            "warmup_ms": round(float(channel.warmup_ms), 3), "model_ver": dict(channel.model_ver),
            "backend": channel.backend, "detail": channel.detail or ""}

def probe(cfg: Any = None) -> Dict[str, Any]:
    """轻量探测（不加载权重）：给 registry/healthz 汇总 backend/available 用。"""
    if _CHANNEL is not None:
        return health()
    if cfg is None:
        try:
            cfg = load_config()
        except Exception:  # noqa: BLE001 - 探测路径不得因缺配置崩溃
            cfg = None
    backend, detail = _resolve_backend(cfg)
    info: Dict[str, Any] = {"available": False, "device": "cpu", "warmup_ms": 0.0,
                            "model_ver": {}, "backend": "unavailable", "detail": detail}
    if backend == "stub":
        info.update(available=True, backend="stub", model_ver={"mvssnet": "stub", "resfcn": "stub"})
        return info
    if backend == "torch":
        device = "cpu"
        try:
            torch_mod = importlib.import_module("torch")
            want = str(_cfg_get(cfg, "deep.device", "auto") or "auto").lower()
            if want != "cpu" and bool(torch_mod.cuda.is_available()):
                device = "cuda"
        except Exception:  # noqa: BLE001
            device = "cpu"
        info.update(available=True, backend="torch", device=device,
                    detail="torch 可用，尚未初始化（首次 build_channel/get_channel 时加载权重并预热）")
    return info
