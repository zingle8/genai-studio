"""NanoJev 决策引擎（迁移自 ai-infer/py_nano_jev/nano_jev_engine.py）

torch 后端：Qwen3-0.6B backbone + set-attention 头。
继承公共 loadmodel.BaseModelEngine：加载幂等/降级/推理锁由基类统一管理。
"""
import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from app.common.exceptions import EngineNotLoadedError
from app.config import settings
from loadmodel import BaseModelEngine


def _torch_device(name: str):
    """auto → cuda > mps > cpu；显式设备原样使用。缺 torch 时返回 None，由 _do_load 报清楚错误。"""
    try:
        import torch
    except Exception:
        return None
    if name and name != "auto":
        return torch.device(name)
    if torch.cuda.is_available():
        return torch.device("cuda")
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def _decision_model_class():
    """延迟构造 DecisionModel：避免未安装 torch 的进程在 import 阶段失败。"""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class SetAttention(nn.Module):
        """权重名与 checkpoint 对齐：in_proj_weight / in_proj_bias / out_proj.*。"""

        def __init__(self, embed_dim: int = 128, num_heads: int = 1):
            super().__init__()
            self.embed_dim = embed_dim
            self.num_heads = num_heads
            self.head_dim = embed_dim // num_heads
            self.in_proj_weight = nn.Parameter(torch.empty(3 * embed_dim, embed_dim))
            self.in_proj_bias = nn.Parameter(torch.empty(3 * embed_dim))
            self.out_proj = nn.Linear(embed_dim, embed_dim)
            nn.init.xavier_uniform_(self.in_proj_weight)
            nn.init.zeros_(self.in_proj_bias)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            q, k, v = F.linear(x, self.in_proj_weight, self.in_proj_bias).chunk(3, dim=-1)
            p = x.size(0)
            h, d = self.num_heads, self.head_dim
            q = q.view(p, h, d).transpose(0, 1)
            k = k.view(p, h, d).transpose(0, 1)
            v = v.view(p, h, d).transpose(0, 1)
            scores = torch.matmul(q, k.transpose(-2, -1)) / math.sqrt(d)
            out = torch.matmul(torch.softmax(scores, dim=-1), v)
            return self.out_proj(out.transpose(0, 1).contiguous().view(p, self.embed_dim))

    class DecisionModel(nn.Module):
        """Qwen3-0.6B backbone + set-attention 决策头。"""

        def __init__(self, backbone: nn.Module, hidden: int = 1024,
                     attn_dim: int = 128, num_heads: int = 1):
            super().__init__()
            self.backbone = backbone
            self.norm = nn.LayerNorm(hidden)
            self.scalar = nn.Linear(hidden, 1)
            self.set_project = nn.Linear(hidden + 1, attn_dim)
            self.set_attention = SetAttention(attn_dim, num_heads)
            self.set_output = nn.Linear(attn_dim, 1)

        def encode_paths(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
            out = self.backbone(input_ids=input_ids, attention_mask=attention_mask)
            hidden = out.last_hidden_state
            lengths = attention_mask.sum(dim=1) - 1
            idx = lengths.clamp(min=0).view(-1, 1, 1).expand(-1, 1, hidden.size(-1))
            return self.norm(hidden.gather(1, idx).squeeze(1))

        def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor,
                    extra_value: float = 1.0) -> torch.Tensor:
            pooled = self.encode_paths(input_ids, attention_mask)
            extra = torch.full((pooled.size(0), 1), extra_value,
                               dtype=pooled.dtype, device=pooled.device)
            x = F.gelu(self.set_project(torch.cat([pooled, extra], dim=-1)))
            return self.set_output(self.set_attention(x)).squeeze(-1)

    return DecisionModel


class NanoJevEngine(BaseModelEngine):
    model_id = "nanojev"
    backend = "torch"

    def __init__(self, cfg=settings):
        self._torch_device = _torch_device(cfg.nanojev_device)
        super().__init__(cfg, device=(self._torch_device.type if self._torch_device else "cpu"))
        self._tokenizer = None

    def _resolve_checkpoint(self) -> Path:
        """兼容 best.safetensors / stage1/best.safetensors / variants/<name>/best.safetensors。"""
        base = Path(self.settings.nanojev_model_dir)
        ck = self.settings.nanojev_checkpoint
        candidates = [base / ck, base / "stage1" / ck]
        variants = base / "variants"
        if variants.exists():
            candidates += [p / ck for p in variants.glob("*")]
        for cand in candidates:
            if cand.is_file():
                return cand
        return base / ck

    def _load_tokenizer(self, tok_dir: Path):
        """优先直接读 tokenizer.json，避开 transformers 对旧 tokenizer_class 的兼容问题。"""
        from transformers import AutoTokenizer, PreTrainedTokenizerFast

        tk = Path(tok_dir) / "tokenizer.json"
        if tk.exists():
            tok = PreTrainedTokenizerFast(tokenizer_file=str(tk))
        else:
            tok = AutoTokenizer.from_pretrained(str(Path(tok_dir).parent))
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token or "<|endoftext|>"
        return tok

    def _do_load(self) -> Any:
        import torch
        from safetensors.torch import load_file
        from transformers import AutoConfig

        if self._torch_device is None:
            raise RuntimeError("未安装 torch，无法加载 nanojev（请使用 bge-env 启动）")
        DecisionModel = _decision_model_class()

        cfg_dir = self.settings.nanojev_backbone_config_dir
        bb_cfg = AutoConfig.from_pretrained(cfg_dir)
        from transformers.models.qwen3.modeling_qwen3 import Qwen3Model

        backbone = Qwen3Model(bb_cfg)
        model = DecisionModel(
            backbone,
            hidden=getattr(bb_cfg, "hidden_size", 1024),
            attn_dim=128,
            num_heads=1,
        )
        dtype = getattr(torch, self.settings.nanojev_dtype, torch.float32)
        model = model.to(dtype)

        checkpoint = self._resolve_checkpoint()
        state = load_file(str(checkpoint))
        missing, unexpected = model.load_state_dict(state, strict=False)
        backbone_missing = [k for k in missing if k.startswith("backbone.")]
        head_missing = [k for k in missing if not k.startswith("backbone.")]
        if backbone_missing:
            raise RuntimeError(f"nanojev backbone 权重缺失 {len(backbone_missing)} 项：{backbone_missing[:3]}")
        if head_missing:
            raise RuntimeError(f"nanojev 决策头权重缺失 {len(head_missing)} 项：{head_missing[:3]}")
        if unexpected:
            raise RuntimeError(f"nanojev 权重多余 {len(unexpected)} 项：{unexpected[:3]}")

        model = model.to(self._torch_device)
        model.eval()
        self._tokenizer = self._load_tokenizer(Path(self.settings.nanojev_model_dir) / "tokenizer")
        return model

    def warmup(self) -> None:
        """首次前向构图开销挪到启动阶段；失败不影响服务启动。"""
        if not self.ready or not self.settings.nanojev_warmup:
            return
        try:
            self.predict([{"id": "warmup", "state": "warm up.",
                           "questions": {"q": {"type": "boolean", "instructions": "Is this a warm up?"}}}])
        except Exception:
            pass

    def describe(self) -> Dict[str, Any]:
        d = super().describe()
        d.update({
            "model_dir": self.settings.nanojev_model_dir,
            "checkpoint": str(self._resolve_checkpoint()),
            "backbone": "Qwen3-0.6B + set-attention",
            "device": str(self._torch_device) if self._torch_device else "unavailable",
        })
        return d

    def _build_paths(self, states: Sequence[Dict[str, Any]]) -> Tuple[List[str], List[Tuple[int, str, str, List[str]]]]:
        paths: List[str] = []
        groups: List[Tuple[int, str, str, List[str]]] = []
        tpl = self.settings.nanojev_path_template
        for si, st in enumerate(states):
            state_text = str(st.get("state", ""))
            for qid, q in (st.get("questions") or {}).items():
                qtype = q.get("type")
                if qtype == "noul":
                    qtype = "boolean"
                instructions = str(q.get("instructions", ""))
                criteria = q.get("criteria")

                if qtype == "choice":
                    labels = list(criteria.keys()) if isinstance(criteria, dict) else list(criteria or [])
                    texts = [f"{k}: {v}" if isinstance(criteria, dict) else str(v)
                             for k, v in (criteria.items() if isinstance(criteria, dict)
                                          else [(x, x) for x in (criteria or [])])]
                elif qtype == "boolean":
                    labels = ["false", "true"]
                    texts = list(labels)
                elif qtype == "score":
                    levels = list(criteria or [])
                    labels = [str(i + 1) for i in range(len(levels))]
                    texts = [f"{i + 1}: {v}" for i, v in enumerate(levels)]
                else:
                    raise ValueError(f"不支持的题型: {qtype}（支持 choice/boolean/score/noul）")
                if not labels:
                    raise ValueError(f"question '{qid}' 缺少候选（criteria）")
                for text in texts:
                    paths.append(tpl.format(state=state_text, instructions=instructions,
                                            candidate=text, question=instructions))
                groups.append((si, str(st.get("id", f"state_{si}")), str(qid), labels))
        return paths, groups

    def _predict_locked(self, states: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        import torch

        paths, groups = self._build_paths(states)
        if not paths:
            return {"states": [], "counters": {"paths": 0, "forwards": 0}}
        batch = self._tokenizer(paths, padding=True, truncation=True,
                                max_length=self.settings.nanojev_max_length,
                                return_tensors="pt")
        input_ids = batch["input_ids"].to(self._torch_device)
        attention_mask = batch["attention_mask"].to(self._torch_device)
        autocast_dtype = getattr(torch, self.settings.nanojev_autocast_dtype, None)

        cap = max(1, self.settings.nanojev_max_paths_per_forward)
        logits_all, forwards = [], 0
        with torch.no_grad():
            for i in range(0, input_ids.size(0), cap):
                ids, mask = input_ids[i:i + cap], attention_mask[i:i + cap]
                if autocast_dtype is not None and self._torch_device.type in ("cuda", "mps"):
                    with torch.autocast(device_type=self._torch_device.type, dtype=autocast_dtype):
                        logits_all.append(self._model(ids, mask, self.settings.nanojev_extra_feature_value))
                else:
                    logits_all.append(self._model(ids, mask, self.settings.nanojev_extra_feature_value))
                forwards += 1
        logits = torch.cat(logits_all, dim=0) if len(logits_all) > 1 else logits_all[0]

        results: Dict[int, Dict[str, Any]] = {}
        cursor = 0
        for si, state_id, qid, labels in groups:
            n = len(labels)
            probs = torch.softmax(logits[cursor:cursor + n].float(), dim=-1).tolist()
            cursor += n
            qtype = (states[si].get("questions") or {}).get(qid, {}).get("type")
            answer: Dict[str, Any] = {
                "type": qtype,
                "distribution": {lab: round(p, 6) for lab, p in zip(labels, probs)},
            }
            best = max(range(n), key=lambda i: probs[i])
            if qtype in ("choice", "noul"):
                answer["selected"] = labels[best]
                answer["confidence"] = round(probs[best], 6)
            if qtype in ("boolean", "noul"):
                answer["probability"] = round(probs[1], 6)
                answer["value"] = bool(probs[1] >= 0.5)
                answer["confidence"] = round(max(probs), 6)
            elif qtype == "score":
                answer["expected_score"] = round(sum((i + 1) * p for i, p in enumerate(probs)), 6)
                answer["selected"] = best + 1
                answer["confidence"] = round(max(probs), 6)
            results.setdefault(si, {"id": state_id, "answers": {}})
            results[si]["answers"][qid] = answer
        return {
            "states": [results[k] for k in sorted(results.keys())],
            "counters": {"paths": len(paths), "forwards": forwards},
        }

    def predict(self, states) -> Dict:
        """states: List[dict] → 决策结果 dict（含 states/counters）。"""
        if not self.ready:
            raise EngineNotLoadedError("nanojev 引擎未加载：" + (self.load_error or ""))
        with self.inference_lock():
            return self._predict_locked(states)
