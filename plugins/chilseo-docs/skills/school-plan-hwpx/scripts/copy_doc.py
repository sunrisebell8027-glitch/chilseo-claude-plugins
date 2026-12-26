#!/usr/bin/env python3
"""작년 한글 문서(가정통신문·안내장 등)를 양식 그대로 두고 글만 바꿔 새 파일로 저장한다.

사용: python copy_doc.py 작년.hwpx -o 올해.hwpx --replace 바꿀글.json

바꿀글.json은 ["작년 글", "올해 글"] 쌍의 목록이다(또는 {"replace": [...]}).
표·그림·머리 표·글꼴은 건드리지 않는다. 바꿀 글을 하나라도 찾지 못하면 저장하지 않고 멈춘다
— 고친 줄 알았는데 옛 날짜가 남는 일을 막는다. 계획서 붙임 '가 판'과 같은 규칙이다.
"""
from __future__ import annotations
import argparse, json, re, sys, zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from lxml import etree as E  # noqa: E402
from import_fragment import Importer, NS, q  # noqa: E402


def load_pairs(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    pairs = data.get('replace') if isinstance(data, dict) else data
    if not isinstance(pairs, list) or not pairs:
        raise ValueError('바꿀 글은 ["작년 글", "올해 글"] 쌍의 목록으로 적어 주세요')
    return pairs


def copy_doc(source, target, pairs):
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        raise ValueError('작년 파일을 덮어쓰지 않아요. 다른 이름으로 저장해 주세요')
    with zipfile.ZipFile(source) as zin:
        infos = zin.infolist()
        data = {i.filename: zin.read(i.filename) for i in infos}
    names = [n for n in data if re.fullmatch(r'Contents/section\d+\.xml', n)]
    roots = {n: E.fromstring(data[n]) for n in names}
    paras = [p for n in names for p in roots[n]]
    allp = lambda: [p for r in roots.values() for p in r.iter(q('hp:p'))]
    before = [E.tostring(p) for p in allp()]
    imp = Importer.__new__(Importer)  # 글 바꾸기만 쓴다
    counts = imp.replace(paras, pairs)  # 못 찾으면 ValueError
    # 글이 바뀐 문단은 한/글이 줄 나눔을 다시 계산하도록 저장된 줄 정보를 지운다
    for p, old in zip(allp(), before):
        if E.tostring(p) != old:
            for ls in p.findall('hp:linesegarray', NS):
                p.remove(ls)
    for n, r in roots.items():
        data[n] = E.tostring(r, xml_declaration=True, encoding='UTF-8', standalone=True)
    if 'Preview/PrvText.txt' in data:
        try:
            prv = data['Preview/PrvText.txt'].decode('utf-8')
            for a, b in pairs:
                prv = prv.replace(a, b)
            data['Preview/PrvText.txt'] = prv.encode('utf-8')
        except UnicodeDecodeError:
            pass
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, 'w') as zout:
        for info in infos:  # mimetype을 맨 앞에, 원래 압축 방식 그대로
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, data[info.filename])
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('-o', '--output', type=Path, required=True)
    ap.add_argument('--replace', type=Path, required=True)
    args = ap.parse_args()
    try:
        counts = copy_doc(args.source, args.output, load_pairs(args.replace))
    except (ValueError, OSError, zipfile.BadZipFile) as e:
        print(f'만들지 못했어요: {e}', file=sys.stderr)
        return 1
    print(json.dumps({'file': str(args.output), 'replaced': counts}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
