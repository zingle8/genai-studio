# -*- coding: utf-8 -*-
"""OCR 业务实现（service/impl）：引擎探测 / 识别编排 / 任务管理 / 结果校对"""
import base64, json, os, re, shutil, subprocess, time

import httpx

from app.config.settings import settings
from app.mapper import ocr_mapper
from app.service.ocr_service import OcrService


class OcrServiceImpl(OcrService):
    def __init__(self):
        os.makedirs(settings.upload_dir, exist_ok=True)
        ocr_mapper.init_db()

    # ===== 引擎探测 =====
    def detect_engines(self) -> dict:
        engines = {"ollama-vision": [], "tesseract": False}
        try:
            r = httpx.get(settings.ollama_base + "/api/tags", timeout=3)
            for m in r.json().get("models", []):
                n = m.get("name", "").lower()
                if any(k in n for k in ("llava", "minicpm-v", "qwen-vl", "vision", "vl", "moondream")):
                    engines["ollama-vision"].append(m["name"])
        except Exception:
            pass
        if shutil.which("tesseract"):
            engines["tesseract"] = True
        return engines

    # ===== 识别编排 =====
    def recognize(self, name: str, raw: bytes, engine: str, prompt: str) -> dict:
        t0 = time.time()
        tid = ocr_mapper.run("INSERT INTO tb_ocr_task(name, engine, size, status, prompt) VALUES(?,?,?, 'running', ?)",
                             (name, engine, len(raw), prompt))
        path = os.path.join(settings.upload_dir, f"{tid}_{name}")
        with open(path, "wb") as f:
            f.write(raw)
        ocr_mapper.run("UPDATE tb_ocr_task SET image_path=? WHERE id=?", (path, tid))
        try:
            av = self.detect_engines()
            text, used = "", engine
            if engine == "auto":
                if av["ollama-vision"]:
                    used = "ollama:" + av["ollama-vision"][0]
                elif av["tesseract"]:
                    used = "tesseract"
                else:
                    used = "none"
            if used.startswith("ollama:"):
                text = self._ocr_by_ollama(path, used.split(":", 1)[1], prompt)
            elif used == "tesseract":
                text = self._ocr_by_tesseract(path)
            else:
                raise RuntimeError("无可用 OCR 引擎（Ollama 视觉模型 / tesseract 均未安装）")
            blocks = self._build_blocks(text)
            cost = int((time.time() - t0) * 1000)
            ocr_mapper.run(
                "UPDATE tb_ocr_task SET status='done', text=?, engine=?, cost_ms=?, blocks=? WHERE id=?",
                (text, used, cost, json.dumps(blocks, ensure_ascii=False), tid))
            return {"taskId": tid, "engine": used, "text": text, "costMs": cost, "blocks": blocks}
        except Exception as e:
            ocr_mapper.run("UPDATE tb_ocr_task SET status='failed', error=? WHERE id=?", (str(e)[:500], tid))
            raise

    # ===== 引擎调用 =====
    def _ocr_by_ollama(self, image_path: str, model: str, prompt: str) -> str:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        r = httpx.post(settings.ollama_base + "/api/generate", timeout=120, json={
            "model": model, "stream": False, "prompt": prompt, "images": [b64]})
        r.raise_for_status()
        return r.json().get("response", "").strip()

    def _ocr_by_tesseract(self, image_path: str) -> str:
        r = subprocess.run(["tesseract", image_path, "stdout", "-l", "chi_sim+eng"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[:200] or "tesseract 识别失败")
        return r.stdout.strip()

    # ===== 结构化 bbox（模拟版面分析，坐标基于 560×740 纸面） =====
    @staticmethod
    def _build_blocks(text: str) -> list:
        """把识别文本按行切块，生成可编辑的 bbox 数据；引擎输出本身保持不变。"""
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        blocks, y = [], 66.0
        for i, line in enumerate(lines[:15]):
            t = line[:60]
            if i == 0:
                btype, label, size, bold, h, gap = "title", "标题", 20, 1, 34, 16
            elif re.match(r"^[一二三四五六七八九十]+[、.]", t):
                btype, label, size, bold, h, gap = "section", "小节", 15, 1, 26, 14
            elif any(k in t for k in ("=", "Σ", "公式", "sqrt")):
                btype, label, size, bold, h, gap = "formula", "公式", 14, 0, 28, 12
            elif "：" in t or "\t" in line:
                btype, label, size, bold, h, gap = "table", "表格", 12.5, 0, 26, 12
            else:
                btype, label, size, bold, h, gap = "para", "正文", 13, 0, 22, 12
            conf = round(0.99 - ((i * 7) % 9) * 0.012 - (0.11 if i in (9, 13) else 0), 2)
            conf = max(0.8, min(0.99, conf))
            blocks.append({
                "id": i + 1, "type": btype, "label": label,
                "x": 70, "y": round(y, 1), "w": 420, "h": h,
                "size": size, "bold": bold, "mono": btype == "formula",
                "conf": conf, "text": t,
            })
            y += h + gap
        return blocks

    # ===== 任务管理 =====
    def list_tasks(self, limit: int, q: str = "", status: str = "") -> list:
        return ocr_mapper.filtered_rows(limit, q, status)

    def get_task(self, tid: int) -> dict | None:
        t = ocr_mapper.one("SELECT * FROM tb_ocr_task WHERE id=?", (tid,))
        if not t:
            return None
        blocks = t.get("blocks")
        if isinstance(blocks, str):
            try:
                blocks = json.loads(blocks)
            except Exception:
                blocks = None
        if not isinstance(blocks, list) or not blocks:
            # 存量任务：按已有文本即时生成 blocks，保证前端结构一致
            blocks = self._build_blocks(t.get("text") or "")
        t["blocks"] = blocks
        return t

    def get_task_image_path(self, tid: int) -> str | None:
        t = self.get_task(tid)
        if t and t.get("image_path") and os.path.exists(t["image_path"]):
            return t["image_path"]
        return None

    def delete_task(self, tid: int) -> None:
        ocr_mapper.delete(tid)

    # ===== 结果校对 =====
    def update_text(self, tid: int, text: str) -> bool:
        if not ocr_mapper.exists(tid):
            return False
        ocr_mapper.run("UPDATE tb_ocr_task SET text=? WHERE id=?", (text, tid))
        return True

    def update_blocks(self, tid: int, blocks: list) -> bool:
        if not ocr_mapper.exists(tid):
            return False
        ocr_mapper.run("UPDATE tb_ocr_task SET blocks=? WHERE id=?",
                       (json.dumps(blocks, ensure_ascii=False), tid))
        return True

    def update_block(self, tid: int, bid: int, text: str | None = None,
                     conf: float | None = None) -> dict | None:
        task = self.get_task(tid)
        if not task:
            return None
        blocks = task.get("blocks") or []
        hit = None
        for b in blocks:
            try:
                if int(b.get("id", -1)) == int(bid):
                    hit = b
                    break
            except (TypeError, ValueError):
                continue
        if not hit:
            return None
        if text is not None:
            hit["text"] = text
        if conf is not None:
            hit["conf"] = round(max(0.0, min(1.0, float(conf))), 2)
        self.update_blocks(tid, blocks)
        return hit

    def update_status(self, tid: int, status: str) -> bool:
        if not ocr_mapper.exists(tid):
            return False
        ocr_mapper.run("UPDATE tb_ocr_task SET status=? WHERE id=?", (status, tid))
        return True
