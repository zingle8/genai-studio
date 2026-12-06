"""Laya 决策引擎（迁移自 ai-infer/py_laya_mlx/laya_engine.py）

MLX 后端（laya-mlx Agent + Router 语言路由）；推理锁串行（MLX 并发会互相打断）。
继承公共 loadmodel.BaseModelEngine：加载幂等/降级由基类统一管理。
"""
from pathlib import Path
from typing import Any, Dict

from app.common.exceptions import EngineNotLoadedError
from app.config import settings
from loadmodel import BaseModelEngine


class LayaEngine(BaseModelEngine):
    model_id = "laya"
    backend = "mlx"

    def __init__(self, cfg=settings):
        super().__init__(cfg, device=cfg.laya_device)
        self._router = None

    def _english_dir(self) -> str:
        d = self.settings.laya_english_model_dir
        return d if Path(d).exists() else self.settings.laya_model_dir

    def _do_load(self) -> Any:
        import laya_mlx as laya

        agent = laya.load(
            self.settings.laya_model_dir,
            dtype=self.settings.laya_dtype,
            device=self.settings.laya_device,
            batch_size=self.settings.laya_batch_size,
        )
        if self.settings.laya_warmup:
            try:
                agent.predict("warm up", {"q": {"type": "noul", "instructions": "Is this a warm up?"}})
            except Exception:
                pass
        if self.settings.laya_router and self.settings.laya_router_preload:
            en_dir = self._english_dir()
            try:
                self._router = laya.Router(
                    models={"english": en_dir, "multilingual": self.settings.laya_model_dir},
                    default="multilingual", max_loaded=2, preload=False,
                    dtype=self.settings.laya_dtype,
                )
                self._router.preload(["english", "multilingual"])
            except Exception:
                self._router = None
        return agent

    @property
    def router_loaded(self) -> bool:
        return self._router is not None

    def describe(self) -> Dict:
        d = super().describe()
        d.update({
            "model_dir": self.settings.laya_model_dir,
            "english_model_dir": self._english_dir(),
            "english_is_fallback": not Path(self.settings.laya_english_model_dir).exists(),
            "router_loaded": self.router_loaded,
        })
        return d

    def predict(self, state, questions) -> Dict:
        if not self.ready:
            raise EngineNotLoadedError("laya 引擎未加载：" + (self.load_error or ""))
        with self.inference_lock():
            return self._model.predict(state, questions)

    def route_predict(self, state, questions) -> Dict:
        if not self.ready:
            raise EngineNotLoadedError("laya 引擎未加载：" + (self.load_error or ""))
        if not self.router_loaded:
            raise EngineNotLoadedError("laya Router 未加载")
        with self.inference_lock():
            return self._router.predict(state, questions)
