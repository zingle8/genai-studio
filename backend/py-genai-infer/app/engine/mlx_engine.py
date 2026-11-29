"""MLX 推理引擎（mlx_lm 纯文本 / mlx_vlm 多模态）

继承 BaseModelEngine：加载幂等、推理锁、异常降级由基类统一管理。
按模型规格懒加载（首次请求时加载），避免服务启动时把 4 个模型全装进内存。

统一的返回契约（非流式 generate 与流式 stream_generate 内容一致）：
- content：最终答案（思考模型为 </think> 之后）
- reasoning_content：思考过程（无思考的模型为空串）
- usage：prompt_tokens / completion_tokens / total_tokens（均取 mlx 真实 token 数）
"""
from typing import Any, Dict, List, Optional

from loadmodel import BaseModelEngine

from app.common.exceptions import ModelNotLoadedError
from app.config import settings
from app.model_registry import ModelSpec, model_dir

THINK_OPEN = "<think>"
THINK_CLOSE = "</think>"
# Gemma 4 e4b 实际输出：<|channel>thought ... <channel|>最终答案
CHANNEL_THOUGHT = "<|channel>thought"
CHANNEL_ANSWER = "<channel|>"
CHANNEL = "<channel>"  # 兼容部分前端/旧输出里看到的简写形式


def split_reasoning(text: str, spec: Optional[ModelSpec] = None) -> tuple:
    """把模型输出拆成 (reasoning_content, content)。

    - GLM-4.7：开头 <think>，以 </think> 分隔思考与答案；未闭合时整段按思考。
    - Gemma 4 e4b：以 <|channel>thought / <channel|> 分隔思考与最终答案。
    - 其他模型：不识别特殊标记，整段按正文。
    """
    if THINK_CLOSE in text:
        reasoning, answer = text.split(THINK_CLOSE, 1)
        reasoning = reasoning[len(THINK_OPEN):] if reasoning.startswith(THINK_OPEN) else reasoning
        return reasoning.strip(), answer.strip()
    if THINK_OPEN in text:
        return text.split(THINK_OPEN, 1)[1].strip(), ""
    if spec and "channel" in spec.capabilities:
        work = text
        if CHANNEL_THOUGHT in work:
            work = work.split(CHANNEL_THOUGHT, 1)[1]
        for marker in (CHANNEL_ANSWER, CHANNEL):
            if marker in work:
                reasoning, answer = work.split(marker, 1)
                return reasoning.strip(), answer.strip()
        # channel 模式没走到答案标记，说明输出被截断，整段仍是思考。
        return work.strip(), ""
    return "", text.strip()


def usage_from_chunks(chunks) -> Dict[str, int]:
    """从 mlx 流式响应序列聚合真实 usage（末帧携带累积 token 数）"""
    last = chunks[-1] if chunks else None
    prompt = getattr(last, "prompt_tokens", 0) if last else 0
    gen = getattr(last, "generation_tokens", 0) if last else 0
    return {"prompt_tokens": prompt, "completion_tokens": gen, "total_tokens": prompt + gen}


def effective_max_tokens(max_tokens: Optional[int], spec: ModelSpec) -> int:
    """计算实际生成上限。

    thinking 模型（如 GLM-4.7）思考过程常需 400~600+ token，若沿用默认 512
    会在输出 </think> 前被截断，导致思考与答案无法分离（整段落进 content）。
    因此对 thinking 模型且调用方未显式指定 max_tokens 时，提高到 2048，
    保证思考能正常结束并输出 </think>；显式指定的情况尊重调用方。
    """
    if max_tokens is not None:
        return max_tokens
    if "thinking" in spec.capabilities:
        return max(settings.max_new_tokens, 2048)
    return settings.max_new_tokens


class MlxTextEngine(BaseModelEngine):
    """纯文本 MLX 引擎（GLM-4.7 / Qwen3.8 / gemma-e4b）"""

    def __init__(self, spec: ModelSpec):
        super().__init__(settings, device="mlx",
                         max_concurrency=settings.max_concurrency_per_model)
        self.spec = spec
        self.model_id = spec.alias
        self.backend = "mlx_lm"

    def _do_load(self) -> Any:
        from mlx_lm import load
        model, tokenizer = load(model_dir(self.spec))
        return (model, tokenizer)

    def describe(self) -> Dict:
        d = super().describe()
        d.update({"mode": "mlx", "model_dir": model_dir(self.spec),
                  "capabilities": self.spec.capabilities})
        return d

    def _stream_raw(self, messages, temperature, max_tokens, enable_thinking=None):
        """不带锁的逐 token 生成器；调用方需在 inference_lock 内消费"""
        from mlx_lm import stream_generate as mlx_stream
        from mlx_lm.sample_utils import make_sampler
        model, tokenizer = self._model
        template_kwargs = {}
        if enable_thinking is not None:
            template_kwargs["enable_thinking"] = enable_thinking
        prompt = tokenizer.apply_chat_template(messages, tokenize=False,
                                               add_generation_prompt=True, **template_kwargs)
        return mlx_stream(model, tokenizer, prompt=prompt,
                          max_tokens=effective_max_tokens(max_tokens, self.spec),
                          sampler=make_sampler(temp=temperature or settings.temperature))

    def stream_generate(self, messages: List[Dict], temperature: Optional[float] = None,
                        max_tokens: Optional[int] = None, enable_thinking: Optional[bool] = None):
        """逐 token 生成（生成器）；在线程池中迭代，经 asyncio 队列推给 SSE 响应"""
        if not self.ready:
            raise ModelNotLoadedError(self.load_error or "本地模型未加载")
        with self.inference_lock():
            yield from self._stream_raw(messages, temperature, max_tokens, enable_thinking)

    def generate(self, messages: List[Dict], temperature: Optional[float] = None,
                 max_tokens: Optional[int] = None, enable_thinking: Optional[bool] = None) -> Dict:
        if not self.ready:
            raise ModelNotLoadedError(self.load_error or "本地模型未加载")
        # 与流式共用同一生成路径，保证 usage 一致且是 mlx 真实 token 数
        with self.inference_lock():
            chunks = list(self._stream_raw(messages, temperature, max_tokens, enable_thinking))
        text = "".join(getattr(c, "text", "") for c in chunks)
        if enable_thinking is False:
            # 模板已禁用思考，输出就是纯正文；不能再走 split_reasoning，
            # 否则 channel 模型无标记时会把整段回答误判成 reasoning 后清空。
            reasoning, answer = "", text.strip()
        else:
            reasoning, answer = split_reasoning(text, self.spec)
        return {"content": answer, "reasoning_content": reasoning,
                "usage": usage_from_chunks(chunks)}


class MlxVisionEngine(BaseModelEngine):
    """多模态 MLX 引擎（gemma-26b，图片输入走 mlx_vlm）"""

    def __init__(self, spec: ModelSpec):
        super().__init__(settings, device="mlx",
                         max_concurrency=settings.max_concurrency_per_model)
        self.spec = spec
        self.model_id = spec.alias
        self.backend = "mlx_vlm"

    def _do_load(self) -> Any:
        from mlx_vlm import load
        model, processor = load(model_dir(self.spec))
        return (model, processor)

    def describe(self) -> Dict:
        d = super().describe()
        d.update({"mode": "mlx-vlm", "model_dir": model_dir(self.spec),
                  "capabilities": self.spec.capabilities})
        return d

    def _prompt(self, messages) -> str:
        return "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages)

    def _stream_raw(self, messages, images, temperature, max_tokens, enable_thinking=None):
        """不带锁的逐 token 生成器（多模态）；调用方需在 inference_lock 内消费"""
        from mlx_vlm import stream_generate as mlx_stream
        from mlx_lm.sample_utils import make_sampler
        model, processor = self._model
        return mlx_stream(model, processor, prompt=self._prompt(messages),
                          image=images or None,
                          max_tokens=effective_max_tokens(max_tokens, self.spec),
                          sampler=make_sampler(temp=temperature or settings.temperature))

    def stream_generate(self, messages: List[Dict], images: List[str],
                        temperature: Optional[float] = None,
                        max_tokens: Optional[int] = None,
                        enable_thinking: Optional[bool] = None):
        """多模态逐 token 生成（生成器），供 SSE 流式使用"""
        if not self.ready:
            raise ModelNotLoadedError(self.load_error or "本地模型未加载")
        with self.inference_lock():
            yield from self._stream_raw(messages, images, temperature, max_tokens, enable_thinking)

    def generate(self, messages: List[Dict], images: List[str],
                 temperature: Optional[float] = None,
                 max_tokens: Optional[int] = None,
                 enable_thinking: Optional[bool] = None) -> Dict:
        if not self.ready:
            raise ModelNotLoadedError(self.load_error or "本地模型未加载")
        with self.inference_lock():
            chunks = list(self._stream_raw(messages, images, temperature, max_tokens, enable_thinking))
        text = "".join(getattr(c, "text", "") for c in chunks)
        if enable_thinking is False:
            # 模板已禁用思考，输出就是纯正文；不能再走 split_reasoning，
            # 否则 channel 模型无标记时会把整段回答误判成 reasoning 后清空。
            reasoning, answer = "", text.strip()
        else:
            reasoning, answer = split_reasoning(text, self.spec)
        return {"content": answer, "reasoning_content": reasoning,
                "usage": usage_from_chunks(chunks)}
