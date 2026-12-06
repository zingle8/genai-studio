"""SystemOne 判断模型服务配置（端口 38109）

systemone = 判断模型集合（System One / Judge 类）：
- laya    ：迁移自 ai-infer/py_laya_mlx（MLX 后端，laya-mlx Agent/Router）
- nanojev ：迁移自 ai-infer/py_nano_jev（torch 后端，Qwen3-0.6B + set-attention，权重已在 ../py-genai-infer/local_models/NanoJev）
题型统一支持：choice（单选）/ score（2-10 档打分）/ boolean（noul，判断题）
"""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    service_id: str = "py-genai-rag-systemone"
    service_name: str = "SystemOne 判断模型服务（laya + nanojev）"
    # 网关平台
    gateway_app_id: str = "app-genai-studio"
    gateway_app_name: str = "genai-studio管理平台"
    gateway_server_addr: str = os.environ.get("GATEWAY_SERVER_ADDR", "http://127.0.0.1:28090/api")
    gateway_client_token: str = os.environ.get("GATEWAY_CLIENT_TOKEN", "dev-gateway-token")

    # ===== laya（MLX 侧，env: LAYA_*；来源 ai-infer/py_laya_mlx/laya_config.py）=====
    laya_model_dir: str = os.environ.get(
        "LAYA_MODEL", "../py-genai-infer/local_models/laya-multilingual-mlx")
    laya_english_model_dir: str = os.environ.get(
        "LAYA_MODEL_EN", "../py-genai-infer/local_models/laya-mlx")
    laya_dtype: str = os.environ.get("LAYA_DTYPE", "float16")
    laya_device: str = os.environ.get("LAYA_DEVICE", "gpu")
    laya_batch_size: int = int(os.environ.get("LAYA_BATCH_SIZE", "16"))
    laya_warmup: bool = os.environ.get("LAYA_WARMUP", "1") != "0"
    laya_router: bool = os.environ.get("LAYA_ROUTER", "1") != "0"
    laya_router_preload: bool = os.environ.get("LAYA_ROUTER_PRELOAD", "1") != "0"
    laya_max_questions: int = 24
    laya_max_batch_items: int = 32

    # ===== nanojev（torch 侧，env: NANOJEV_*；来源 ai-infer/py_nano_jev/nano_jev_config.py）=====
    nanojev_model_dir: str = os.environ.get(
        "NANOJEV_MODEL_DIR", "../py-genai-infer/local_models/NanoJev")
    nanojev_checkpoint: str = os.environ.get("NANOJEV_CHECKPOINT", "best.safetensors")
    nanojev_device: str = os.environ.get("NANOJEV_DEVICE", "auto")
    nanojev_dtype: str = os.environ.get("NANOJEV_DTYPE", "float32")
    nanojev_autocast_dtype: str = os.environ.get("NANOJEV_AUTOCAST_DTYPE", "bfloat16")
    nanojev_warmup: bool = os.environ.get("NANOJEV_WARMUP", "1") != "0"
    nanojev_max_length: int = int(os.environ.get("NANOJEV_MAX_LENGTH", "512"))
    nanojev_max_states: int = 32
    nanojev_max_questions: int = 64
    nanojev_max_candidates: int = 255
    nanojev_max_paths_per_forward: int = 256
    nanojev_extra_feature_value: float = 1.0
    nanojev_path_template: str = (
        "State: {state}\n"
        "Question: {instructions}\n"
        "Candidate: {candidate}\n"
    )

    @property
    def nanojev_backbone_config_dir(self) -> str:
        """backbone_config 优先，缺失时回退模型根目录（兼容不同权重打包方式）。"""
        candidate = str(Path(self.nanojev_model_dir) / "backbone_config")
        return candidate if Path(candidate, "config.json").exists() else self.nanojev_model_dir


SERVICE_ROOT = Path(__file__).resolve().parents[2]


def _service_path(value: str) -> str:
    """相对路径按服务目录解析，避免从任意工作目录启动时找不到权重。"""
    p = Path(value)
    return str(p if p.is_absolute() else (SERVICE_ROOT / p).resolve())


# 相对路径统一按服务目录解析
_defaults = Settings()
settings = Settings(
    laya_model_dir=_service_path(_defaults.laya_model_dir),
    laya_english_model_dir=_service_path(_defaults.laya_english_model_dir),
    nanojev_model_dir=_service_path(_defaults.nanojev_model_dir),
)
