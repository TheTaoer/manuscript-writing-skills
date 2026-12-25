"""Read-only structural checks for Word OOXML files. Python 3.9+."""
import argparse
import posixpath
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def check(path):
    errors = []
    with ZipFile(path) as archive:
        damaged = archive.testzip()
        if damaged:
            errors.append(f"CRC校验失败 {damaged}")
        names = set(archive.namelist())
        document = ET.fromstring(archive.read("word/document.xml"))
        relations = {}
        for name in sorted(names):
            if not name.endswith(".rels"):
                continue
            folder = posixpath.dirname(posixpath.dirname(name))
            for rel in ET.fromstring(archive.read(name)):
                if name == "word/_rels/document.xml.rels":
                    relations[rel.get("Id")] = rel
                if rel.get("TargetMode") == "External":
                    continue
                target = unquote(rel.get("Target", "").split("#")[0])
                if target:
                    resolved = posixpath.normpath(posixpath.join(folder, target)).lstrip("/")
                    if resolved not in names:
                        errors.append(f"缺少内部资源 {resolved}（{name}）")
        marks = {x.get(W+"name") for x in document.iter(W+"bookmarkStart")}
        anchors = [x.get(W+"anchor") for x in document.iter(W+"hyperlink")
                   if x.get(W+"anchor") and not x.get(R+"id")]
        for anchor in sorted(set(anchors) - marks):
            errors.append(f"缺少书签 {anchor}")
        images = document.findall(".//{*}blip")
        for image in images:
            rid = image.get(R+"embed") or image.get(R+"link")
            if rid and rid not in relations:
                errors.append(f"缺少图片关系 {rid}")
        tables = len(list(document.iter(W+"tbl")))
        print(f"{path.name}  正文图片引用 {len(images)}  表格 {tables}  内部链接 {len(anchors)}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    args = parser.parse_args()
    try:
        errors = check(args.document)
    except (OSError, BadZipFile, ET.ParseError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
