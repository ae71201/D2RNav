"""Read D2R local/*.json for review. Game string IDs are not navigation IDs."""
from collections import defaultdict
import json

import styles


MAX_BYTES = 16 * 1024 * 1024
LOCALES = ("zhCN", "sgCN", "zhTW", "enUS", "deDE", "esES", "frFR", "itIT",
           "koKR", "plPL", "esMX", "jaJP", "ptBR", "ruRU")


def keys():
    """Return the explicit, editable navigation ID -> game Key mapping."""
    table = styles.strict_json((styles.HERE / "translation_keys.json").read_bytes())
    if not isinstance(table, dict) or not table:
        raise ValueError("游戏翻译映射表为空或格式错误")
    valid = {str(i) for i, caption in enumerate(styles.NAMES) if caption}
    for target, aliases in table.items():
        if (target not in valid or not isinstance(aliases, list) or not aliases
                or any(not isinstance(k, str) or not 1 <= len(k) <= 256
                       or not k.isprintable() or k.strip() != k for k in aliases)
                or len(set(aliases)) != len(aliases)):
            raise ValueError(f"导航 ID {target[:12]} 的游戏翻译映射无效")
    return table


def _records(text):
    if not isinstance(text, str):
        raise ValueError("请提供 UTF-8 游戏翻译 JSON")
    if len(text) > MAX_BYTES or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("游戏翻译文件超过 16 MiB")
    try:
        rows = styles.strict_json(text.removeprefix("\ufeff"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"游戏翻译 JSON 无效，第 {exc.lineno} 行，第 {exc.colno} 列") from exc
    except RecursionError as exc:
        raise ValueError("游戏翻译 JSON 嵌套过深") from exc
    # JCY's ext tables are keyed objects. Some entries omit the duplicated
    # inner Key, but if it is present it must agree with the outer key.
    if isinstance(rows, dict):
        if not all(isinstance(row, dict) and row.get("Key", key) == key for key, row in rows.items()):
            raise ValueError("翻译对象需要以游戏 Key 为键，内外 Key 必须一致")
        rows = [dict(row, Key=key) for key, row in rows.items()]
    if not isinstance(rows, list) or not rows:
        raise ValueError("游戏翻译应为包含 Key 和语言字段的非空 JSON 数组")
    if len(rows) > 65536:
        raise ValueError("游戏翻译条目超过 65536 条")
    return rows


def _entry(row, n):
    key = row.get("Key") if isinstance(row, dict) else None
    if (not isinstance(key, str) or not 1 <= len(key) <= 256
            or not key.isprintable() or key.strip() != key):
        raise ValueError(f"第 {n} 条缺少有效的游戏 Key")
    if "id" in row and (type(row["id"]) is not int or not 0 <= row["id"] <= 0xffffffff):
        raise ValueError(f"第 {n} 条游戏字符串 id 无效")
    values = {k: row[k] for k in LOCALES if k in row}
    if not values:
        raise ValueError(f"第 {n} 条缺少 zhCN、enUS 等语言字段")
    for locale, value in values.items():
        if not isinstance(value, str) or len(value) > 4096 or "\0" in value:
            raise ValueError(f"第 {n} 条的 {locale} 必须是 4096 字以内的文本")
        # Reject unpaired surrogate escapes, even when the JSON itself is ASCII.
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError(f"第 {n} 条的 {locale} 包含无效字符") from exc
    return key, values


def read(text):
    """Match an entire D2R string table without truncating or applying names."""
    records = _records(text)
    lookup = defaultdict(list)
    for target, aliases in keys().items():
        for key in aliases:
            lookup[key].append(int(target))

    locales = set()
    rows = {}
    chosen = {}
    conflicts = set()
    for n, record in enumerate(records, 1):
        key, values = _entry(record, n)
        locales.update(values)
        # A single game file can contain both Chest and chest as separate keys.
        if key not in lookup:
            continue
        if key not in rows:
            rows[key] = dict(key=key, ids=sorted(lookup[key]), values={})
        result = rows[key]
        for locale, value in values.items():
            if not value.strip():
                continue
            result["values"].setdefault(locale, value)
            # Check both repeat records and different aliases of the same ID.
            for target in result["ids"]:
                if chosen.setdefault((target, locale), value) != value:
                    conflicts.add(target)
    for row in rows.values():
        row["conflict"] = not conflicts.isdisjoint(row["ids"])
    return dict(locales=[k for k in LOCALES if k in locales],
                rows=list(rows.values()), total=len(records))
