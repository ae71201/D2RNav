"""Shared profile operations for the standalone D2RNav desktop editor."""
from __future__ import annotations

from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import os
import sys

import styles
import typeface


LANGUAGES = {
    "compact": "简中短名", "zhCN": "简体中文", "sgCN": "国服松岗", "zhTW": "繁體中文",
    "enUS": "English", "koKR": "한국어", "deDE": "Deutsch", "esES": "Español",
    "frFR": "Français", "itIT": "Italiano", "plPL": "Polski", "esMX": "Español (MX)",
    "jaJP": "日本語", "ptBR": "Português", "ruRU": "Русский",
}
PROFILE_LIMIT = 512 * 1024


def language_keys(style):
    return list(dict.fromkeys((styles.DEFAULT_LOCALE, styles.COMPACT, *styles.LOCALIZED,
                               style["locale"], *style["labelsByLocale"])))


def base_names(style):
    return styles.LOCALIZED.get(style["locale"], styles.NAMES)


def switch_language(style, key):
    """Keep only the selected language's overrides active for compilation."""
    if key not in LANGUAGES:
        raise ValueError("不支持的导航语言")
    old = style["locale"]
    if key == old:
        return
    if key == styles.KOREAN:
        if not typeface.korean_available():
            raise ValueError("缺少 Windows Malgun Gothic（malgun.ttf），请安装韩语补充字体。")
        style["previousFont"], style["font"] = style["font"], typeface.KOREAN_FONT
    elif old == styles.KOREAN:
        style["font"], style["previousFont"] = style["previousFont"] or "yahei", ""
    bank = style["labelsByLocale"]
    if style["labels"]:
        bank[old] = style["labels"]
    style["labels"] = bank.pop(key, {})
    style["locale"] = key


def read_profile(path):
    with Path(path).open("rb") as stream:
        data = stream.read(PROFILE_LIMIT + 1)
    if len(data) > PROFILE_LIMIT:
        raise ValueError("配置文件超过 512 KiB")
    s = styles.imported(styles.strict_json(data.decode("utf-8-sig")))
    names = styles.validate(s)
    typeface.atlas(names, s, s["mode"])
    return s


def profile_bytes(style):
    styles.validate(style)
    return (json.dumps(style, indent=2, ensure_ascii=False)+"\n").encode("utf-8")


def write_output(path, data):
    """Only replace the selected destination after the entire file is written."""
    path = Path(path)
    protected = styles.ROOT / "packages"
    exe = Path(sys.executable).resolve()
    if getattr(sys, "frozen", False) and exe.parent.name.lower() == "developer":
        protected = exe.parent.parent / "packages"
    if path.resolve().is_relative_to(protected.resolve()):
        raise ValueError("请在项目 packages 目录外保存，避免覆盖正式包。")
    stream = NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp")
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
