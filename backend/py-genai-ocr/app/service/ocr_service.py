# -*- coding: utf-8 -*-
"""OCR 业务层接口（service）：定义对外业务能力契约（Spring Service 风格）"""
import abc


class OcrService(abc.ABC):
    """OCR 识别业务接口——impl 由 service/impl/ocr_service_impl.py 提供"""

    @abc.abstractmethod
    def detect_engines(self) -> dict:
        """运行时探测可用引擎"""

    @abc.abstractmethod
    def recognize(self, name: str, raw: bytes, engine: str, prompt: str) -> dict:
        """图片识别：落任务 → 调引擎 → 回写结果，返回 {taskId, engine, text, costMs, blocks}"""

    @abc.abstractmethod
    def list_tasks(self, limit: int, q: str = "", status: str = "") -> list:
        """任务历史列表；q 模糊匹配名称/文本，status 精确筛选"""

    @abc.abstractmethod
    def get_task(self, tid: int) -> dict | None:
        """任务详情（含 blocks 结构化块）"""

    @abc.abstractmethod
    def get_task_image_path(self, tid: int) -> str | None:
        """任务原图路径（不存在返回 None）"""

    @abc.abstractmethod
    def delete_task(self, tid: int) -> None:
        """删除任务"""

    @abc.abstractmethod
    def update_text(self, tid: int, text: str) -> bool:
        """保存人工校对后的识别文本"""

    @abc.abstractmethod
    def update_blocks(self, tid: int, blocks: list) -> bool:
        """整体保存结构化识别块"""

    @abc.abstractmethod
    def update_block(self, tid: int, bid: int, text: str | None = None,
                     conf: float | None = None) -> dict | None:
        """编辑单个文本块的文本与置信度，返回更新后的块"""

    @abc.abstractmethod
    def update_status(self, tid: int, status: str) -> bool:
        """更新任务状态"""
