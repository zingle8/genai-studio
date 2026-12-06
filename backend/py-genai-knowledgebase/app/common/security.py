# -*- coding: utf-8 -*-
"""连接配置的敏感字段脱敏与掩码回填

- `mask_db_config`：下发前把 password / secret / token 等替换为 `******`
- `fill_db_config`：收到前端回传的配置时，把 `******` 还原成库中真实值

这样列表/详情接口不再把数据库口令明文返回给浏览器，同时编辑弹窗
「原样保存」也不会把口令写成 `******`。
"""
import json

MASK = "******"

SENSITIVE_KEYS = (
    "password", "passwd", "pwd", "secret", "token",
    "accesskey", "access_key", "secretkey", "secret_key",
    "apikey", "api_key",
)


def _as_dict(raw):
    if not raw:
        return None
    if isinstance(raw, dict):
        return dict(raw)
    try:
        v = json.loads(raw)
    except Exception:
        return None
    return v if isinstance(v, dict) else None


def _is_sensitive(key) -> bool:
    return str(key).strip().lower() in SENSITIVE_KEYS


def mask_db_config(raw):
    """把配置字符串中的敏感字段替换为掩码；非法 JSON 原样返回"""
    cfg = _as_dict(raw)
    if cfg is None:
        return raw
    for k in list(cfg.keys()):
        if _is_sensitive(k) and cfg[k]:
            cfg[k] = MASK
    return json.dumps(cfg, ensure_ascii=False)


def fill_db_config(raw, old_raw):
    """用旧配置的真实敏感值回填 `******`；无变化时原样返回"""
    cfg, old = _as_dict(raw), _as_dict(old_raw)
    if cfg is None or old is None:
        return raw
    changed = False
    for k in list(cfg.keys()):
        if not _is_sensitive(k):
            continue
        val = cfg[k]
        if val == MASK:
            if old.get(k):
                cfg[k] = old[k]
            else:
                cfg.pop(k, None)
            changed = True
    return json.dumps(cfg, ensure_ascii=False) if changed else raw


def has_mask(raw) -> bool:
    """配置中是否还残留掩码占位（用于决定能否直接拿它去连接）"""
    cfg = _as_dict(raw)
    if cfg is None:
        return False
    return any(_is_sensitive(k) and v == MASK for k, v in cfg.items())
