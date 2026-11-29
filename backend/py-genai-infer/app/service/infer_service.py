"""推理业务层：按 real_name 选 MLX 引擎，编排多模态输入

并发设计：
- MLX GPU stream 是线程局部的：每个模型的所有加载/推理固定在其专用单线程执行器
- async 路由通过 run_in_executor 调用，不阻塞事件循环
- 不同模型使用不同执行器，但进入推理前统一过全局闸门（跨模型同时推理 ≤ 2，防 Metal GPU hang）
- 同一模型的推理由引擎信号量限流
"""
import asyncio
from typing import Any, Dict

from app.common.exceptions import ModelNotLoadedError
from app.engine.engine_manager import EngineManager
from app.engine.mlx_engine import CHANNEL, CHANNEL_ANSWER, CHANNEL_THOUGHT, THINK_CLOSE, THINK_OPEN
from app.mapper import upstream_mapper
from app.model_registry import resolve


class InferService:
    def __init__(self):
        self.manager = EngineManager()

    def _get_engine_sync(self, real_name: str):
        engine = self.manager.get(real_name)
        if not engine.ready:
            raise ModelNotLoadedError(engine.load_error or "本地模型未加载")
        return engine

    @staticmethod
    def _prepare_messages(req):
        images, messages = [], []
        for m in req.messages:
            c = m.content
            if isinstance(c, list):
                texts = [p.get("text", "") for p in c
                         if isinstance(p, dict) and p.get("type") == "text"]
                messages.append({"role": m.role, "content": "\n".join(texts)})
                for p in c:
                    if isinstance(p, dict) and p.get("type") == "image_url":
                        url = (p.get("image_url") or {}).get("url", "")
                        if url:
                            images.append(url)
            else:
                messages.append({"role": m.role, "content": c if isinstance(c, str) else str(c)})
        return messages, images

    def _generate_sync(self, engine, spec, messages, images, temperature, max_tokens, enable_thinking):
        with self.manager.inference_gate():
            if "vision" in spec.capabilities:
                return engine.generate(messages, images, temperature, max_tokens, enable_thinking)
            return engine.generate(messages, temperature, max_tokens, enable_thinking)

    async def chat(self, req) -> Dict[str, Any]:
        spec = resolve(req.model)  # KeyError → controller 404
        loop = asyncio.get_running_loop()
        executor = self.manager.executor_for(req.model)  # 模型专用线程
        engine = await loop.run_in_executor(executor, self._get_engine_sync, req.model)
        messages, images = self._prepare_messages(req)
        out = await loop.run_in_executor(executor, self._generate_sync, engine, spec,
                                         messages, images, req.temperature, req.max_tokens,
                                         req.enable_thinking)
        return upstream_mapper.wrap_response(req.model, out["content"], out["usage"],
                                             out.get("reasoning_content", ""))

    async def chat_stream(self, req):
        """SSE 流：生成器在模型专用线程产出，经 asyncio.Queue 推给响应

        整个流产出期间都持有全局闸门，直到流结束才释放，避免多模型流并发触发 GPU hang。
        """
        import uuid
        import time
        spec = resolve(req.model)
        loop = asyncio.get_running_loop()
        executor = self.manager.executor_for(req.model)
        engine = await loop.run_in_executor(executor, self._get_engine_sync, req.model)
        messages, images = self._prepare_messages(req)
        is_vision = "vision" in spec.capabilities
        queue: asyncio.Queue = asyncio.Queue(maxsize=64)
        cid = "chatcmpl-" + uuid.uuid4().hex[:24]

        def emit(content_delta, reasoning_delta, prompt_tokens=0, gen_tokens=0):
            """推一帧 SSE chunk。

            字段与非流式 message 完全对齐：delta 固定含 role/content/reasoning_content，
            未输出部分给空串，客户端无需区分两种模式即可用同一套解析逻辑。
            """
            chunk = {"id": cid, "object": "chat.completion.chunk",
                     "created": int(time.time()), "model": req.model,
                     "choices": [{"index": 0,
                                  "delta": {"role": "assistant", "content": content_delta,
                                            "reasoning_content": reasoning_delta},
                                  "finish_reason": None}],
                     "_stat": {"prompt_tokens": prompt_tokens,
                               "completion_tokens": gen_tokens}}
            queue.put_nowait(chunk)

        def raw_stream():
            """统一生成流：文本/多模态返回同构的 (text, prompt_tokens, generation_tokens)"""
            stream = engine.stream_generate(messages, temperature=req.temperature,
                                            max_tokens=req.max_tokens,
                                            enable_thinking=req.enable_thinking) if not is_vision \
                else engine.stream_generate(messages, images, temperature=req.temperature,
                                            max_tokens=req.max_tokens,
                                            enable_thinking=req.enable_thinking)
            for resp in stream:
                yield (getattr(resp, "text", ""),
                       getattr(resp, "prompt_tokens", 0),
                       getattr(resp, "generation_tokens", 0))

        def produce():
            # 思考/答案分离：GLM 用 </think>，Gemma 4 e4b 用 <channel>，标记都可能跨多个 token。
            # 用缓冲区吃掉标记：标记前按 reasoning 推，标记后按 content 推。
            # thinking 模型进 think 阶段；channel 模型进 channel 阶段；其他模型整段按 content 透传。
            # 显式关闭思考：模板会禁用思考段，整段按正文透传。
            # 自动/开启：按模型能力用 think/channel 标记拆分思考与正文。
            if req.enable_thinking is False:
                phase = "answer"
            else:
                phase = ("think" if "thinking" in spec.capabilities
                         else "channel" if "channel" in spec.capabilities else "answer")
            suppress_reasoning = req.enable_thinking is False
            buf = ""
            prompt_tokens = gen_tokens = 0
            try:
                with self.manager.inference_gate():
                    for text, prompt_tokens, gen_tokens in raw_stream():
                        buf += text
                        while True:
                            if phase == "think":
                                # 跳过开头的 <think>（若模型显式输出）
                                if THINK_OPEN in buf:
                                    buf = buf.split(THINK_OPEN, 1)[1]
                                    continue
                                if THINK_CLOSE in buf:
                                    thought, buf = buf.split(THINK_CLOSE, 1)
                                    if thought and not suppress_reasoning:
                                        emit("", thought, prompt_tokens, gen_tokens)
                                    phase = "answer"
                                    continue
                                # 保留可能是标记前缀的尾部（最长 8 字符 = len("</think>")）
                                keep = len(THINK_CLOSE) - 1
                                if len(buf) > keep:
                                    if not suppress_reasoning:
                                        emit("", buf[:-keep], prompt_tokens, gen_tokens)
                                    buf = buf[-keep:]
                                break
                            elif phase == "channel":
                                # Gemma 4 e4b：<|channel>thought 开头，<channel|> 之后才是最终答案。
                                if CHANNEL_THOUGHT in buf:
                                    buf = buf.split(CHANNEL_THOUGHT, 1)[1]
                                    continue
                                marker = next((m for m in (CHANNEL_ANSWER, CHANNEL) if m in buf), None)
                                if marker:
                                    thought, buf = buf.split(marker, 1)
                                    if thought and not suppress_reasoning:
                                        emit("", thought, prompt_tokens, gen_tokens)
                                    phase = "answer"
                                    continue
                                keep = max(len(CHANNEL_THOUGHT), len(CHANNEL_ANSWER), len(CHANNEL)) - 1
                                if len(buf) > keep:
                                    if not suppress_reasoning:
                                        emit("", buf[:-keep], prompt_tokens, gen_tokens)
                                    buf = buf[-keep:]
                                break
                            else:  # answer：直接透传
                                if buf:
                                    emit(buf, "", prompt_tokens, gen_tokens)
                                    buf = ""
                                break
                    # 收尾：think 未闭合、channel 未到答案标记，整段都按思考。
                    if buf:
                        if phase in ("think", "channel"):
                            if not suppress_reasoning:
                                emit("", buf, prompt_tokens, gen_tokens)
                        else:
                            emit(buf, "", prompt_tokens, gen_tokens)
            except Exception as e:  # noqa: BLE001
                queue.put_nowait({"_error": str(e)})
            finally:
                queue.put_nowait(None)

        loop.run_in_executor(executor, produce)
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item

    def shutdown(self):
        for ex in self.manager._executors.values():
            ex.shutdown(wait=False, cancel_futures=True)
