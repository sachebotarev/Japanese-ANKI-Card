"""Проверка и восстановление оформления существующего типа заметки Anki."""
import argparse
import json
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
META = json.loads((ROOT / "model.json").read_text(encoding="utf-8"))
NAME = META["modelName"]


def call(action, **params):
    payload = json.dumps(dict(action=action, version=6, params=params)).encode()
    with urlopen("http://127.0.0.1:8765", payload, timeout=30) as response:
        reply = json.load(response)
    if reply["error"]:
        raise RuntimeError(reply["error"])
    return reply["result"]


def read_anki():
    return {
        "templates": call("modelTemplates", modelName=NAME),
        "css": call("modelStyling", modelName=NAME)["css"],
    }


def read_files():
    templates = {}
    for entry in META["templates"]:
        folder = ROOT / entry["folder"]
        templates[entry["name"]] = {
            side: (folder / (side.lower() + ".html")).read_text(encoding="utf-8")
            for side in ("Front", "Back")
        }
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    if not css.strip() or any(not s.strip() for t in templates.values() for s in t.values()):
        raise ValueError("Обнаружен пустой файл оформления.")
    return {"templates": templates, "css": css}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Заменить оформление в Anki")
    args = parser.parse_args()
    saved = read_files()
    current = read_anki()
    if (call("modelFieldNames", modelName=NAME) != META["fields"]
            or list(current["templates"]) != list(saved["templates"])):
        raise SystemExit("Поля, шаблоны или их порядок отличаются. Запись отменена.")
    if current == saved:
        print("Все стороны шаблонов и стили совпадают с Anki.")
        return
    for name, sides in saved["templates"].items():
        for side, html in sides.items():
            if current["templates"][name][side] != html:
                print("Отличается", repr(name), side)
    if current["css"] != saved["css"]:
        print("Отличается style.css")
    if not args.restore:
        raise SystemExit("Проверка завершена без записи.")
    backup = Path(tempfile.mkdtemp(prefix="anki-before-restore-")) / "model.json"
    backup.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Оформление до восстановления сохранено в", backup)
    if current["templates"] != saved["templates"]:
        call("updateModelTemplates", model={"name": NAME, "templates": saved["templates"]})
    if current["css"] != saved["css"]:
        call("updateModelStyling", model={"name": NAME, "css": saved["css"]})
    if read_anki() != saved:
        raise SystemExit("Проверка после восстановления выявила расхождение.")
    print("Оформление восстановлено и проверено.")


if __name__ == "__main__":
    main()
