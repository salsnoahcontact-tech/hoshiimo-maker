#!/usr/bin/env python3
"""ほしいもメーカー ビルドスクリプト

src/data/*.txt（商品データ）と src/template.html を合体して、
リポジトリ直下の index.html（1ファイルで動く完成品）を作ります。

使い方:  python3 src/build.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DATA_DIR = SRC / "data"

THEMES = {
    # key: (表示名, 組み合わせやすいテーマ)
    "shachiku":  ("限界社会人",       ["sleep", "karada", "gohoubi", "yofukashi", "remote", "kinketsu"]),
    "remote":    ("在宅ワーク",       ["shachiku", "interior", "cafe", "karada", "haishin", "yofukashi"]),
    "asa":       ("朝が弱い",         ["sleep", "shachiku", "cafe", "kaji", "jisui"]),
    "gohoubi":   ("自分へのご褒美",   ["amai", "sauna", "oshi", "kinketsu", "cafe", "shachiku"]),
    "kinketsu":  ("給料日前",         ["jisui", "gohoubi", "kaji", "oshi", "ensei"]),
    "benkyo":    ("資格勉強",         ["cafe", "shachiku", "sleep", "asa", "yofukashi"]),
    "karada":    ("体のガタ",         ["shachiku", "remote", "sauna", "kenkou", "gamer"]),
    "sleep":     ("睡眠不足",         ["shachiku", "asa", "yofukashi", "karada", "gohoubi"]),
    "kenkou":    ("健康に目覚めた",   ["diet", "kintore", "amai", "sleep", "yofukashi"]),
    "diet":      ("ダイエット決意",   ["kenkou", "amai", "kintore", "gohoubi", "yofukashi"]),
    "kintore":   ("筋トレ",           ["diet", "kenkou", "sauna", "amai"]),
    "jisui":     ("ひとり暮らし自炊", ["kinketsu", "kaji", "cafe", "amai", "yofukashi"]),
    "kaji":      ("ズボラ家事",       ["jisui", "interior", "asa", "sleep", "remote"]),
    "sauna":     ("ととのい",         ["gohoubi", "karada", "kintore", "outdoor"]),
    "cafe":      ("コーヒー沼",       ["remote", "amai", "benkyo", "jisui", "interior"]),
    "amai":      ("甘党",             ["diet", "gohoubi", "cafe", "oshi", "yofukashi"]),
    "interior":  ("部屋づくり",       ["remote", "kaji", "otakuroom", "haishin", "sleep"]),
    "outdoor":   ("アウトドアに憧れ", ["sauna", "ensei", "kenkou", "interior", "remote"]),
    "oshi":      ("推し活",           ["ensei", "otakuroom", "kinketsu", "gohoubi", "sousaku"]),
    "ensei":     ("遠征・現場",       ["oshi", "karada", "kinketsu", "sleep"]),
    "haishin":   ("配信者",           ["gamer", "remote", "interior", "yofukashi", "sousaku"]),
    "gamer":     ("ゲーマー",         ["haishin", "yofukashi", "karada", "otakuroom"]),
    "sousaku":   ("創作・絵描き",     ["haishin", "yofukashi", "otakuroom", "shachiku", "oshi"]),
    "otakuroom": ("オタク部屋",       ["oshi", "interior", "gamer", "sousaku"]),
    "yofukashi": ("深夜テンション",   ["gamer", "haishin", "amai", "sleep", "shachiku"]),
}

MULT = [1.0, 1.6, 2.4, 3.2]


def nice_price(v: float) -> int:
    """それっぽい値段（980円、1,480円、12,800円…）に丸める"""
    if v < 1000:
        return max(180, int(round(v / 100.0)) * 100 - 20)
    if v < 10000:
        return int(round(v / 500.0)) * 500 - 20
    if v < 100000:
        return int(round(v / 1000.0)) * 1000 - 200
    if v < 1000000:
        return int(round(v / 10000.0)) * 10000 - 2000
    # 激レア枠など桁が大きいものは、上から2桁で丸める（例：380,000,000円）
    unit = 10 ** (len(str(int(v))) - 2)
    return int(round(v / unit)) * unit


def parse():
    nouns = []
    errors = []
    for path in sorted(DATA_DIR.glob("*.txt")):
        for ln, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("|")
            if len(parts) < 5:
                errors.append(f"{path.name}:{ln} 列が足りません: {line}")
                continue
            emoji, noun, specs, price, tags = [p.strip() for p in parts[:5]]
            comment = parts[5].strip() if len(parts) > 5 else ""
            if "skip" in tags or price in ("", "0") or specs in ("...", ""):
                continue
            try:
                base = int(price)
            except ValueError:
                errors.append(f"{path.name}:{ln} 価格が数字ではありません: {price}")
                continue
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for t in tag_list:
                if t not in ("surreal", "rare") and t not in THEMES:
                    errors.append(f"{path.name}:{ln} 不明なタグ: {t}")
            variants = []
            for i, s in enumerate([s.strip() for s in specs.split("/") if s.strip()]):
                if "@" in s:
                    s, p = s.rsplit("@", 1)
                    p = int(p)
                else:
                    p = nice_price(base * MULT[min(i, len(MULT) - 1)]) if i else base
                variants.append([s.strip(), p])
            nouns.append({
                "e": emoji, "n": noun, "v": variants, "t": tag_list,
                "c": comment, "src": f"{path.name}:{ln}",
            })
    return nouns, errors


def main():
    nouns, errors = parse()
    # 名詞の重複チェック
    seen = {}
    for it in nouns:
        if it["n"] in seen:
            errors.append(f"名詞が重複: {it['n']} ({seen[it['n']]} と {it['src']})")
        seen[it["n"]] = it["src"]
    # 商品名（名詞＋仕様）の重複チェック
    titles = set()
    for it in nouns:
        for s, _ in it["v"]:
            title = f"{it['n']} {s}"
            if title in titles:
                errors.append(f"商品名が重複: {title}")
            titles.add(title)

    total = sum(len(it["v"]) for it in nouns)
    surreal = [it for it in nouns if "surreal" in it["t"]]
    rare = [it for it in nouns if "rare" in it["t"]]
    print(f"名詞: {len(nouns)}種 / 商品（名詞×仕様）: {total}件 / うちシュール枠: {sum(len(i['v']) for i in surreal)}件 / 激レア枠: {sum(len(i['v']) for i in rare)}件")
    for key, (label, _) in THEMES.items():
        n = sum(1 for it in nouns if key in it["t"])
        print(f"  {label:<10} {n:>3}種")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)

    if "--check" in sys.argv:
        return

    data = {
        "themes": {k: {"label": v[0], "nb": v[1]} for k, v in THEMES.items()},
        "items": [[it["e"], it["n"], it["v"], it["t"], it["c"]] for it in nouns],
        "comments": json.loads((SRC / "comments.json").read_text(encoding="utf-8")),
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = (SRC / "template.html").read_text(encoding="utf-8")
    html = html.replace("/*__DATA__*/null", payload)
    # 公開URL（OGP画像用）: python3 src/build.py --site-url https://ユーザー名.github.io/リポジトリ名/
    site = ""
    if "--site-url" in sys.argv:
        site = sys.argv[sys.argv.index("--site-url") + 1].rstrip("/") + "/"
    elif (ROOT / "site_url.txt").exists():
        site = (ROOT / "site_url.txt").read_text(encoding="utf-8").strip().rstrip("/") + "/"
    html = html.replace("__OG_IMAGE__", site + "ogp.png").replace("__SITE_URL__", site or "./")
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print(f"index.html を書き出しました（{len(html.encode('utf-8')) // 1024}KB）")


if __name__ == "__main__":
    main()
