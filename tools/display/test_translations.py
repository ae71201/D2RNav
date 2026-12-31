"""Exercise actual navigation Keys with small, local D2R-shaped test tables."""
import json
import unittest
from unittest.mock import patch

import render
import styles
import translations
import typeface


def read(*entries):
    return translations.read("\ufeff" + json.dumps(entries, ensure_ascii=False))


class TranslationTests(unittest.TestCase):
    def test_act1_quest_keys_and_korean_names(self):
        rows = read({"Key": "Inifuss", "koKR": "이니푸스의 나무"},
                    {"Key": "The Smith", "koKR": "대장장이"})["rows"]
        self.assertEqual([row["ids"] for row in rows], [[146], [147]])
        self.assertEqual([row["values"]["koKR"] for row in rows],
                         styles.LOCALIZED["koKR"][146:148])

    def test_songgang_tables(self):
        result = translations.read(json.dumps({
            "Ruined Temple": {"Key": "Ruined Temple", "zhCN": "毁灭的神庙", "sgCN": "残破神殿"},
            "Rogue Encampment": {"sgCN": "萝格营地"},
        }))
        self.assertEqual(result["locales"], ["zhCN", "sgCN"])
        self.assertEqual(result["rows"][0]["values"]["sgCN"], styles.LOCALIZED["sgCN"][94])
        self.assertEqual(result["rows"][1]["ids"], [1])
        self.assertEqual(styles.LOCALIZED["sgCN"][39], "秘密母牛关卡")
        with self.assertRaises(ValueError):
            translations.read('{"Waypoint":{"Key":"Diablo","sgCN":"不可误配"}}')

    def test_example_can_apply_in_full(self):
        path = styles.HERE / "examples/game-translation.json"
        data = translations.read(path.read_text(encoding="utf-8"))
        for lang in data["locales"]:
            labels = {str(i): row["values"][lang] for row in data["rows"] for i in row["ids"]}
            self.assertEqual(set(labels), {str(i) for i, _, _ in render.SHOWCASE})
            for mode in styles.MODES:
                profile = styles.imported(dict(styles.defaults(mode), locale=lang, labels=labels))
                if lang == styles.KOREAN:
                    self.assertEqual(profile["font"], typeface.KOREAN_FONT)
                    if not typeface.korean_available():
                        with self.assertRaisesRegex(ValueError, "Malgun Gothic"):
                            styles.validate(profile)
                        continue
                typeface.atlas(styles.validate(profile), profile, mode)

    def test_key_not_string_id(self):
        long_name = "被遗忘的高塔"
        result = read({"id": 94, "Key": "Forgotten Tower", "enUS": "Tower", "zhCN": long_name},
                      {"id": 20, "Key": "Ruined Temple", "zhTW": "神廟", "zhCN": "毁灭神庙"},
                      {"id": 167, "Key": "Unknown", "zhCN": "小站"})
        self.assertEqual(result, dict(total=3, locales=["zhCN", "zhTW", "enUS"], rows=[
            dict(key="Forgotten Tower", ids=[20], conflict=False,
                 values=dict(zhCN=long_name, enUS="Tower")),
            dict(key="Ruined Temple", ids=[94], conflict=False,
                 values=dict(zhTW="神廟", zhCN="毁灭神庙"))]))

    def test_exact_case_and_shared_keys(self):
        data = read(*[{"Key": key, "zhCN": "短名"} for key in (
            "Chest", "chest", "WAYPOINT", "Waypoint", "Diablo", "Tal Rasha's Tomb",
            "Sewers Level 1", "Sewers Level 2", "Tristram")])
        self.assertEqual([row["ids"] for row in data["rows"]],
                         [[156], [167], [168], list(range(66, 73)), [47, 92], [48, 93], [38, 136]])
        self.assertEqual(data["locales"], ["zhCN"])

    def test_all_mapped_ids_are_addressable(self):
        mapping = translations.keys()
        distinct = {key for aliases in mapping.values() for key in aliases}
        parsed = read(*[{"Key": key, "zhCN": "测试"} for key in distinct])
        self.assertEqual({str(i) for row in parsed["rows"] for i in row["ids"]}, mapping.keys())
        self.assertFalse(any(row["conflict"] for row in parsed["rows"]))

    def test_portal_names_preserve_the_uber_prefix(self):
        data = read(*[{"Key": key, "enUS": key} for key in ("Lilith", "Duriel", "izual")])
        self.assertEqual([row["ids"] for row in data["rows"]], [[170], [163]])
        self.assertEqual(styles.LOCALIZED["enUS"][171:173], ["Uber Duriel", "Uber Izual"])

    def test_duplicate_values_merge_and_conflict(self):
        entry = {"Key": "Waypoint", "enUS": "WP", "zhCN": "  "}
        second = {"Key": "Waypoint", "zhCN": "小站"}
        data = read(entry, second, entry)
        self.assertEqual(data["rows"], [dict(key="Waypoint", ids=[167], conflict=False,
                                              values=dict(enUS="WP", zhCN="小站"))])
        data = read(entry, second, {"Key": "Waypoint", "zhCN": "传送点"})
        self.assertEqual(len(data["rows"]), 1)
        self.assertTrue(data["rows"][0]["conflict"])
        self.assertEqual(data["rows"][0]["values"]["zhCN"], "小站")
        with patch.object(translations, "keys", return_value={"167": ["A", "B"]}):
            data = read(dict(Key="A", zhCN="小站"), dict(Key="B", zhCN="传送点"))
            self.assertTrue(all(row["conflict"] for row in data["rows"]))

    def test_malformed_and_oversize_inputs(self):
        for text in ("", "[]", "{}", "[{}]", "[1]", "{", "null", '{"20":"高塔"}',
                     '[{"Key":"A"}]', '[{"Key":"A","xxYY":"塔"}]',
                     '[{"Key":"A","Key":"B","zhCN":"塔"}]',
                     '[{"Key":"A","zhCN":"塔","zhCN":"台"}]',
                     r'[{"Key":"A","zhCN":"\ud800"}]', "[" * 2000 + "]" * 2000):
            with self.subTest(text=text[:60]), self.assertRaises(ValueError):
                translations.read(text)
        for change in (dict(Key=[]), dict(Key=""), dict(Key="A"*257), dict(id=True),
                       dict(zhCN=None), dict(zhCN=["A"]), dict(zhCN="A"*4097),
                       dict(zhCN="A\0"), dict(Key="A\nB")):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                read(dict(Key="Waypoint", zhCN="小站") | change)
        text = json.dumps([dict(Key="Waypoint", zhCN="小站")], ensure_ascii=False)
        with patch.object(translations, "MAX_BYTES", len(text.encode("utf-8"))):
            self.assertEqual(translations.read(text)["total"], 1)
            with self.assertRaises(ValueError):
                translations.read(text + " ")
        with self.assertRaisesRegex(ValueError, "65536"):
            translations.read("[{}" + ",{}" * 65536 + "]")


if __name__ == "__main__":
    unittest.main()
