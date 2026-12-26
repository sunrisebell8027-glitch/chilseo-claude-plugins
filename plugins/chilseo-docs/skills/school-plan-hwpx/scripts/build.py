#!/usr/bin/env python3
"""Build an internal approval HWPX from a school template and reviewed JSON.

The template must be shaped by clean_template.py: masthead (children 0..2),
a sample paragraph (child 3) and a sample table (child 4) in section0.
"""
from __future__ import annotations
import argparse, copy, datetime, hashlib, json, math, os, re, shutil, subprocess, sys, zipfile
from pathlib import Path


def _venv_python(folder):
    return folder / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def _python_candidates():
    configured = os.environ.get('CHILSEO_PYTHON')
    home = Path(os.environ.get('CHILSEO_HOME') or Path.home() / '.chilseo').expanduser()
    return ([configured] if configured else []) + [
        _venv_python(home / 'venv'), _venv_python(Path(__file__).resolve().parent.parent / '.venv'),
        _venv_python(Path.cwd() / '.venv')]


def _bootstrap():
    if 'CHILSEO_BOOTSTRAPPED' not in os.environ:
        for candidate in _python_candidates():
            executable = shutil.which(str(candidate))
            if not executable or os.path.normcase(os.path.abspath(executable)) == os.path.normcase(os.path.abspath(sys.executable)):
                continue
            try:
                check = subprocess.run([executable, '-c', 'import lxml'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if check.returncode == 0:
                    env = os.environ.copy()
                    env['CHILSEO_BOOTSTRAPPED'] = '1'
                    sys.exit(subprocess.run([executable, *sys.argv], env=env).returncode)
            except OSError:
                continue
    requirements = Path(__file__).resolve().parent.parent / 'requirements.txt'
    requirements_arg = f'"{requirements}"' if ' ' in str(requirements) else str(requirements)
    print('문서를 만들려면 lxml과 python-hwpx가 필요해요.\n'
          "Claude Code에서 먼저 '시작하기'(school-start)를 실행해 주세요.\n"
          f'직접 설치하려면 다음 명령을 실행해 주세요: python3 -m pip install -r {requirements_arg}\n'
          'externally-managed-environment(시스템 설치 제한) 오류가 나면 '
          "'시작하기'로 별도 설치 폴더를 만들어 주세요.", file=sys.stderr)
    sys.exit(2)


try:
    from lxml import etree as E
except ImportError:
    _bootstrap()
SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
from import_fragment import Importer
import forms, table_text
from fixed_forms import fixed_form
DEFAULT_TEMPLATE = SKILL/'templates'/'chilseo_plan_template.hwpx'
NS = {k: f'http://www.hancom.co.kr/hwpml/2011/{v}' for k,v in [('hp','paragraph'),('hh','head'),('hc','core')]}
NS['opf']='http://www.idpf.org/2007/opf/'
def q(k):
    a,b=k.split(':'); return '{'+NS[a]+'}'+b

def resolve_source(name, base=None):
    """견본 한글 파일은 입력 JSON 옆에서 먼저 찾는다."""
    p=Path(name).expanduser()
    for c in ([p] if p.is_absolute() else [Path(base or '.')/p, Path.cwd()/p]):
        if c.exists():return c
    raise FileNotFoundError(f'견본 한글 파일을 찾지 못했어요: {name}')

def resolve_template(name=None, base=None):
    """A template name is looked up next to the input JSON, then in templates/."""
    if not name:return DEFAULT_TEMPLATE
    p=Path(name).expanduser()
    for c in ([p] if p.is_absolute() else [Path(base or '.')/p, SKILL/'templates'/p]):
        if c.exists():return c
    raise FileNotFoundError(f'Template not found: {name}')

def budget_items(b):
    """Return (items, total). Accepts {items, total} or the older {unit_price, headcount, total}."""
    if 'items' in b:return b['items'],b.get('total')
    return [{'formula':f"{b['unit_price']:,}원 × {b['headcount']}명",'amount':b['total'],
             'factors':[b['unit_price'],b['headcount']]}],b['total']

def products(formula):
    """곱하는 자리마다 숫자를 하나씩 골라 나올 수 있는 값. '1명당 3,000원 × 120명'은 360,000도, '2대 2일 × 450,000원'은 1,800,000도 된다.
    센 수가 괄호 밖에 있으면 괄호 안은 설명이라 고르지 않는다: '2,000원 × 58명(재적 60명)'은 116,000뿐이다."""
    text=forms.join_counts(formula).split('=')[0]
    terms=[t for t in re.split(rf'(?:{forms.TERMS})(?![^()]*\))',text) if re.search(r'\d',t)]
    if len(terms)>1 and all(re.search(rf'{forms.PRICE}|[×*]',t) for t in terms):      # 더한 산출식은 항마다 셈해서 더한다. '교원 제외', '원고료 포함'은 항이 아니다
        out={0}
        for t in terms:out={a+b for a in out for b in products(t)}
        return out
    if not re.search(forms.PRICE,re.sub(r'\([^()]*\)',' ',text)):      # 값이 괄호 안에만 있으면 설명이 아니다: '1학기(50,000원 × 4회)'
        text=re.sub(rf'(?:{forms.LABEL}\s*)?\(([^()]*{forms.PRICE}[^()]*)\)',r' × \1 ',text)
    out={1}
    for part in re.split(r'(?:[×*]|(?<![A-Za-z])[xX](?![A-Za-z]))(?![^()]*\))',text):
        bare=re.sub(r'\([^()]*\)|\[[^\[\]]*\]',' ',part)
        if re.search(r'\d',re.sub(forms.LABEL,' ',bare)):part=bare
        found=[int(n.replace(',','')) for n in re.findall(r'\d[\d,]*',part)]
        if found:out={a*n for a in out for n in {*found,math.prod(found)}}
    return out

def validate_shape(data):
    """입력의 꼴만 본다. annexes.py도 같은 말로 알려 주려고 나누어 둔다."""
    if not isinstance(data,dict): raise ValueError('입력 JSON은 객체로 작성해 주세요')
    for key in ('title','pages'):
        if not data.get(key): raise ValueError(f'{key} 항목을 입력해 주세요')
    if not isinstance(data['title'],str): raise ValueError('title은 글자로 입력해 주세요')
    if not isinstance(data['pages'],list) or any(not isinstance(p,list) or not p for p in data['pages']):
        raise ValueError('pages에는 비어 있지 않은 쪽 목록을 입력해 주세요')
    for page in data['pages']:
        for bi,block in enumerate(page):
            if not isinstance(block,dict) or block.get('kind') not in ('heading','subheading','text','note','table','copy','form'):
                raise ValueError('각 블록의 kind를 확인해 주세요')
            if block['kind']=='form':
                forms.validate(block)
            if 'variant' in block:
                v=block['variant']
                if bi!=0:
                    raise ValueError('variant(판)는 그 쪽의 첫 블록에 적어 주세요')
                if not isinstance(v,dict) or not all(isinstance(v.get(k),str) and v[k].strip() for k in ('group','name','title')):
                    raise ValueError('variant에는 group(예: "가정통신문")·name(예: "가")·title(예: "작년 양식 그대로")을 글자로 적어 주세요')
                if 'default' in v and not isinstance(v['default'],bool):
                    raise ValueError('variant의 default는 true 또는 false로 적어 주세요')
            if block['kind']=='copy':
                if not isinstance(block.get('source'),str) or not block['source']:
                    raise ValueError('copy 블록에 견본 한글 파일(source)을 적어 주세요')
                if block.get('from') is not None and (not isinstance(block['from'],str) or not block['from'].strip()):
                    raise ValueError('copy 블록의 from은 옮길 첫 문단의 글로 적어 주세요. 예: "[붙임1]" (견본 처음부터 옮기면 from을 빼요)')
                if block.get('to') is not None and not isinstance(block['to'],str):
                    raise ValueError('copy 블록의 to는 글자로 적어 주세요')
                if not isinstance(block.get('replace',[]),list) or not isinstance(block.get('clear',[]),list):
                    raise ValueError('copy 블록의 replace와 clear는 목록으로 적어 주세요')
                if not all(isinstance(r,list) and len(r)==2 and all(isinstance(x,str) for x in r) for r in block.get('replace',[])):
                    raise ValueError('replace는 ["바꿀 글", "새 글"] 쌍의 목록으로 적어 주세요')
            elif block['kind']=='table':
                rows=block.get('rows'); widths=block.get('widths'); align=block.get('align')
                if not isinstance(rows,list) or not rows or not isinstance(widths,list) or not widths or any(type(w) not in (int,float) or not math.isfinite(w) or w<=0 for w in widths):
                    raise ValueError('표의 rows와 양수 widths를 확인해 주세요')
                if any(not isinstance(row,list) or len(row)!=len(widths) for row in rows): raise ValueError('Nonrectangular table: 표의 칸 수를 맞춰 주세요')
                if align is not None and (not isinstance(align,list) or len(align)!=len(widths) or any(a not in ALIGN for a in align)):
                    raise ValueError('Invalid table column alignment: 표의 align을 확인해 주세요')
                if 'group' in block:
                    if not isinstance(block['group'],bool):raise ValueError('표의 group은 true 또는 false로 적어 주세요')
                    names=[r[0] for r in rows[1:]];seen=[n for i,n in enumerate(names) if i==0 or names[i-1]!=n]
                    if block['group'] and len(seen)!=len(set(seen)):raise ValueError('같은 묶음은 이어서 적어 주세요. 떨어져 있으면 한 칸으로 묶을 수 없어요')
            elif block['kind']=='form': pass
            elif not isinstance(block.get('text'),str): raise ValueError('각 글 블록에 text를 입력해 주세요')
    if 'budget' in data:
        budget=data['budget']
        if not isinstance(budget,dict) or not budget:
            raise ValueError('budget에 예산 항목과 합계를 입력해 주세요')
        if 'items' in budget and (not isinstance(budget['items'],list) or not all(isinstance(i,dict) for i in budget['items'])):
            raise ValueError('budget의 items를 예산 항목 목록으로 입력해 주세요')

def validate(data, masthead_text=None):
    validate_shape(data)
    if data.get('title_lines') not in (None,1,2):
        raise ValueError('title_lines는 1(한 줄) 또는 2(두 줄)로 적어 주세요. 빼면 길이를 보고 정해요')
    style=data.get('section_style','box')
    if style not in SECTION_STYLES:
        raise ValueError('section_style은 "box"(근거형 제목 상자) 또는 "line"(글 한 줄) 가운데 하나로 써 주세요')
    headings=sum(1 for page in data['pages'] for block in page if block['kind']=='heading')
    if style=='box' and headings>len(ROMAN):
        raise ValueError(f'제목 상자는 절 {len(ROMAN)}개(Ⅰ~Ⅹ)까지 만들 수 있어요. 절을 줄이거나 section_style을 "line"으로 써 주세요')
    if data.get('school') and masthead_text is not None and data['school'] not in masthead_text:
        raise ValueError('School name not found in the template masthead')
    if data.get('event_date'):datetime.date.fromisoformat(data['event_date'])
    if 'budget' in data:
        budget=data['budget']
        if 'items' not in budget and any(type(budget.get(k)) is not int for k in ('unit_price','headcount','total')):
            raise ValueError('budget의 unit_price, headcount, total을 정수로 입력해 주세요')
        items,total=budget_items(budget)
        if not items or type(total) is not int or total<=0: raise ValueError('Budget values must be positive integers')
        for item in items:
            if type(item.get('amount')) is not int or item['amount']<=0: raise ValueError('Budget values must be positive integers')
            if item.get('formula') and (not isinstance(item['formula'],str) or item['amount'] not in products(item['formula'])|{forms.formula_value(item['formula'])}): raise ValueError('Budget calculation mismatch')
        if sum(i['amount'] for i in items)!=total: raise ValueError('Budget calculation mismatch')
        budget_tables=[block for page in data['pages'] for block in page
                       if block['kind']=='table' and any('금액' in str(c) for c in block['rows'][0])]
        if not budget_tables: raise ValueError('A budget table is required')
        cells=[str(c) for table in budget_tables for row in table['rows'][1:] for c in row]
        for amount in [total]+[i['amount'] for i in items]:
            if not any(re.search(r'(?<![\d,])'+re.escape(f'{amount:,}')+r'(?![\d,])',c) for c in cells): raise ValueError('Budget metadata and displayed amount differ')
        for item in items:
            if item.get('formula') and not any(item['formula'] in c for c in cells):
                raise ValueError('Budget metadata and displayed formula differ')
            if item.get('formula') and not any(
                    any(item['formula'] in str(c) for c in row) and
                    any(re.search(r'(?<![\d,])'+re.escape(f"{item['amount']:,}")+r'(?![\d,])',str(c)) for c in row)
                    for table in budget_tables for row in table['rows'][1:]):
                raise ValueError('Budget formula and amount displayed in different rows: 예산 표의 산출식과 금액을 같은 행에 입력해 주세요')
    if 'slots' in data and (not isinstance(data['slots'],list) or any(
            not isinstance(slot,dict) or not isinstance(slot.get('periods'),str) or
            not isinstance(slot.get('classes'),list) or
            any(not isinstance(c,str) for c in slot['classes']) for slot in data['slots'])):
        raise ValueError('slots의 periods와 classes 목록을 확인해 주세요')
    if data.get('slots'):
        classes=[c for slot in data['slots'] for c in slot['classes']]
        if len(set(classes))!=len(classes): raise ValueError('Duplicate class in timetable')
        schedule=[block for page in data['pages'] for block in page
                  if block['kind']=='table' and block['rows'][0][:2]==['시간','학급']]
        expected=[(slot['periods'],c) for slot in data['slots'] for c in slot['classes']]
        if len(schedule)!=1 or [(r[0],r[1]) for r in schedule[0]['rows'][1:]]!=expected:
            raise ValueError('Timetable metadata and rows differ')
    for page in data['pages']:
        for block in page:
            if block['kind']=='table':
                rows=block['rows'];widths=block['widths']
                if not rows or not widths or any(w<=0 for w in widths): raise ValueError('Invalid table geometry')
                if any(len(row)!=len(widths) for row in rows): raise ValueError('Nonrectangular table')
                align=block.get('align')
                if align is not None and (len(align)!=len(widths) or any(a not in ALIGN for a in align)):
                    raise ValueError('Invalid table column alignment')
            elif block['kind'] not in ('heading','subheading','text','note','copy','form'): raise ValueError('Unknown content block')
    check_allowance_docs(data)
    check_meeting_docs(data)

# 수당을 주는 계획(외부 강사료·교내 지도수당 등)은 지도일지·출석부가 정산 근거라 붙임으로 꼭 넣고,
# 두 붙임은 붙임 1·2처럼 이어서 둔다(2026-12-08 선생님 요청). 수당을 주지 않으면 "allowance": false.
# 결과 보고에는 빈 양식을 넣지 않는다. 내용을 적은 것을 챙기라고 annexes.py가 알린다. 협의회비도 같다.
ALLOWANCE_WORDS=re.compile(r'수당|강사료|강사비')
LOG_ATT_NAMES={'log':'지도일지','attendance':'출석부'}
ROLL_ALIKE={'club_roll':'attendance'}   # 동아리활동 출석부도 수당 정산의 출석부로 본다

def plan_text(data):
    """예산 항목 이름·표 칸·글 블록을 한데 모은 글(붙임 검사가 낱말을 찾는 곳)."""
    parts=[]
    if isinstance(data.get('budget'),dict):
        parts+=[str(i.get('name','')) for i in budget_items(data['budget'])[0]]
    for page in data['pages']:
        for b in page:
            if b['kind']=='table':parts+=[str(c) for row in b['rows'] for c in row]
            elif isinstance(b.get('text'),str):parts.append(b['text'])
    return ' '.join(parts)

def allowance_words(data):
    return sorted(set(ALLOWANCE_WORDS.findall(plan_text(data))))

def check_allowance_docs(data):
    flag=data.get('allowance')
    if flag is not None and not isinstance(flag,bool):
        raise ValueError('allowance는 true(수당을 줌) 또는 false(수당 없음)로 적어 주세요')
    if flag is None and table_text.is_result(data):return
    words=allowance_words(data)
    if not (flag if flag is not None else bool(words)):return
    pages=[(i,ROLL_ALIKE.get(k,k)) for i,k in form_pages(data) if ROLL_ALIKE.get(k,k) in LOG_ATT_NAMES]
    why=f"('{'·'.join(words)}'가 있어요)" if words else ''
    missing=[n for k,n in LOG_ATT_NAMES.items() if k not in {k2 for _,k2 in pages}]
    if missing:
        raise ValueError(f"강사·지도교사에게 수당을 주는 계획이에요{why}. 수당 정산 근거가 되도록 {'·'.join(missing)}를 붙임으로 꼭 넣어 주세요. "
                         '지도일지·출석부는 form 블록으로 붙임 1·2에 이어서 둡니다. 수당을 주지 않는 계획이면 맨 위에 "allowance": false를 적어 주세요.')
    idx=[i for i,_ in pages]
    if idx!=list(range(idx[0],idx[0]+len(idx))):
        raise ValueError('지도일지와 출석부는 붙임 1·2처럼 이어서 두어 주세요. 두 쪽 사이에 다른 붙임(가정통신문·설문 등)이 있어요. 다른 붙임은 그 뒤로 옮겨 주세요.')
    nums=[re.search(r'붙임\s*(\d+)',str(data['pages'][i][0].get('label',''))) for i in idx]
    if all(nums):
        nums=[int(m.group(1)) for m in nums]
        if nums!=list(range(nums[0],nums[0]+len(nums))):
            raise ValueError(f"지도일지·출석부 붙임 번호가 이어지지 않아요({', '.join('붙임 '+str(n) for n in nums)}). 붙임 1·2처럼 이어서 매겨 주세요.")

def form_pages(data):
    """(쪽 번호, form 종류) — 첫 블록이 form인 쪽."""
    return [(i,forms.form_key(p[0].get('form'))) for i,p in enumerate(data['pages']) if p[0].get('kind')=='form']

def label_no(block):
    m=re.search(r'붙임\s*(\d+)',str(block.get('label','')))
    return int(m.group(1)) if m else None

# 협의회비를 쓰는 계획은 협의록과 참석자 명부를 붙임으로 꼭 넣는다. 협의회비 집행에는 명부가 늘 필요하다
# (2026-12-15 칠서초 선생님). 명부는 협의록 바로 다음 쪽에 둔다(협의록의 "붙임 N 참석자 명부 참고"가
# 그 명부를 가리킨다). 협의회비를 쓰지 않으면 "meeting_fee": false.
MEETING_WORDS=re.compile(r'협의회비')
MEETING_NAMES={'minutes':'협의록','roster':'참석자 명부'}

def check_meeting_docs(data):
    flag=data.get('meeting_fee')
    if flag is not None and not isinstance(flag,bool):
        raise ValueError('meeting_fee는 true(협의회비를 씀) 또는 false(협의회비 없음)로 적어 주세요')
    if flag is None and table_text.is_result(data):return
    found=bool(MEETING_WORDS.search(plan_text(data)))
    if not (flag if flag is not None else found):return
    pages=[(i,k) for i,k in form_pages(data) if k in MEETING_NAMES]
    missing=[n for k,n in MEETING_NAMES.items() if k not in {k2 for _,k2 in pages}]
    why="('협의회비'가 있어요)" if found else ''
    if missing:
        raise ValueError(f"협의회비를 쓰는 계획이에요{why}. 협의회비 집행에는 협의록과 참석자 명부가 늘 필요해요. "
                         f"{'·'.join(missing)}를 form 블록(\"form\": \"minutes\"·\"roster\")으로 붙임에 넣어 주세요. 명부는 협의록 바로 뒤에 둡니다. "
                         '협의회비를 쓰지 않는 계획이면 맨 위에 "meeting_fee": false를 적어 주세요.')
    kinds=dict(pages)
    for i,k in pages:
        if k=='minutes' and kinds.get(i+1)!='roster':
            raise ValueError('협의록 바로 다음 쪽에 참석자 명부를 두어 주세요. 협의록의 참석 인원 칸이 "붙임 N 참석자 명부 참고"로 그 명부를 가리켜요.')
        if k=='minutes':
            a,b=label_no(data['pages'][i][0]),label_no(data['pages'][i+1][0])
            if a and b and b!=a+1:
                raise ValueError(f'협의록(붙임 {a})과 참석자 명부(붙임 {b})의 붙임 번호가 이어지지 않아요. 붙임 {a}·{a+1}처럼 이어서 매겨 주세요.')

# 절 제목 — 기본은 칠서초 근거형 양식의 제목 상자다: 짙은 회색 탭 안의 흰 로마숫자(Ⅰ)와
# 회색 그러데이션 밑줄 위의 제목. 학교 계획서는 절 제목 자리가 두 갈래(로마숫자형은 표 안,
# 아라비아형은 글 줄)인데, 선생님이 근거형을 기본으로 정했다. "line"은 예전의 14pt 글 한 줄.
SECTION_STYLES=('box','line')
ROMAN='ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ'
HEAD_NUMBER=re.compile(r'^\s*(?:\d{1,2}\s*[.)]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]\s*[.)]?)\s*')
# 근거형 양식의 탭·밑줄 그림(칠서초 양식에 들어 있다). 그림 지문으로 알아본다 — 다른 학교
# 양식에는 없으므로, 없으면 같은 모양을 단색 바탕과 굵은 밑줄로 그린다.
BOX_TAB_SHA='b86bfff3f82fe6693b9d3551f2e9a0a9be4be37928a85a2d619d6dbddee534e3'
BOX_RULE_SHA='a46d5034906d3673152c7cc03801488d6da2d1b5a3aade9ab522a289a56624bd'
BOX_TAB_GRAY='#707070'
BOX_WIDTHS=(3488,30548); BOX_HEIGHT=1982   # 근거형 양식의 칸 크기(HWPUNIT) 그대로
BOX_NUMBER_FONT='HY수평선B'; BOX_TITLE_FONT='HY헤드라인M'

def heading_title(text):
    """'1. 근거' · 'Ⅰ 근거' · '근거' → '근거'. 번호는 상자가 차례대로 단다."""
    return HEAD_NUMBER.sub('',text,count=1).strip() or text.strip()

# Body-table style: achromatic, to match the gray section-title box.
# One template for every body table — each cell gets all four sides.
TABLE_HEAD_FILL='#E7E7E7'                      # 머리행 바탕 — 연회색
TABLE_OUTER=('SOLID','0.4 mm','#000000')       # 표 바깥 네 면
TABLE_HEAD_RULE=('DOUBLE_SLIM','0.5 mm','#000000')  # 머리행 아래
TABLE_INNER=('SOLID','0.12 mm','#808080')      # 안쪽 선
# 칸 안 여백(HWPUNIT, 1mm≈283) — 한/글 기본값. 좌우 0.5mm면 글이 선에 붙어 빽빽하다.
TABLE_CELL_MARGIN={'left':510,'right':510,'top':141,'bottom':141}  # 좌우 1.8mm, 위아래 0.5mm
ALIGN={'center':'CENTER','justify':'JUSTIFY','left':'LEFT','right':'RIGHT'}
# 본문 자간 0 · 줄 간격 160%(한/글 기본값). 학교 양식 글자 모양의 자간 -12를 그대로 쓰면
# 글이 빽빽하고 내어쓰기가 어긋난다(2026-12-08 선생님 요청). 표 안 줄 간격은 130%로 둔다.
BODY_SPACING='0'
BODY_LINE_SPACING='160'
CELL_LINE_SPACING='130'
# Wrapped "가. …" lines start under the text, not under the marker.
# 표지 뒤 빈칸은 고정폭 빈칸(양쪽 정렬에도 늘지 않는다)으로 쓰고, 내어쓰기는 표지 글자 폭 +
# 고정폭 빈칸 폭으로 잰다. 보통 빈칸은 양쪽 정렬 때 줄마다 늘어나서 둘째 줄과 어긋난다.
SPACE_EM=0.5   # 보통 빈칸 폭(em): 한/글 2022 쪽 그림 300dpi에서 가) 앞 네 칸 = 92px = 4×0.5em
HANG_MARK=re.compile(r'^(?P<mark>[가-하]\.|\d+\)|\(\d+\)|[가-하]\))\s+')
# 글자 폭(글자 크기 대비). 한컴산뜻돋움은 글꼴 파일에서 잰 값, 나머지는 보통 값.
# 고정폭 빈칸(' ')은 그 글꼴 빈칸 폭과 같다 — 한/글 2022로 쪽 그림을 뽑아 둘째 줄과 첫 줄
# 글 시작이 같은 픽셀에 서는 것을 확인했다(2026-12-08).
# ' ': 고정폭 빈칸(글머리 뒤), 'space': 보통 빈칸(1) 앞 들여쓰기). 한/글 쪽 그림에서 잰 값.
FONT_ADVANCE={'한컴산뜻돋움':{'hangul':0.932,'.':0.297,')':0.446,'(':0.446,'digit':0.583,' ':0.264,'space':SPACE_EM}}
DEFAULT_ADVANCE={'hangul':1.0,'.':0.3,')':0.4,'(':0.4,'digit':0.55,' ':0.3,'space':0.5}
NOTE_LEAD='  ' # ※ 줄은 앞에 빈칸 두 개(2026-12-08 선생님 요청)

FORM_OUTER='0.5 mm'      # 지도일지·출석부 큰 표 바깥 테두리
TITLE_ONE_PT=18          # 한 줄 제목 글자 크기(두 줄일 때는 16pt)
TITLE_BOX_WIDTH=47622-2*141   # 제목 칸 너비 - 안쪽 여백(HWPUNIT)
TITLE_FIT=0.92                # 글자 폭 어림의 오차를 생각해 칸의 92%까지만 한 줄로 본다
CELL_FIT=0.97                 # 표 칸 글자 폭 어림의 여유
LATIN_ADVANCE={'upper':0.64,'lower':0.52,'·':0.30,'~':0.60,'-':0.36,',':0.28}

def text_width(text,face,size_pt,bold=False):
    """글 한 줄의 어림 폭(HWPUNIT). 한글·숫자·빈칸은 FONT_ADVANCE, 영문은 LATIN_ADVANCE."""
    adv=FONT_ADVANCE.get(face,DEFAULT_ADVANCE);em=0.0
    for ch in text:
        if '가'<=ch<='힣':em+=adv['hangul']
        elif ch.isdigit():em+=adv['digit']
        elif ch in adv:em+=adv[ch]
        elif ch.isascii() and ch.isupper():em+=LATIN_ADVANCE['upper']
        elif ch.isascii() and ch.islower():em+=LATIN_ADVANCE['lower']
        else:em+=LATIN_ADVANCE.get(ch,0.5)
    return round(em*size_pt*100*(1.03 if bold else 1))

def cell_lines(text,width,face,size_pt=10,bold=False):
    """표 칸에서 글이 차지하는 줄 수. 낱말 단위로 줄을 바꾸고, 칸보다 긴 낱말은 글자 단위로 나눈다."""
    # 어림 폭이 칸의 98.8%여도 한/글은 줄을 바꾼다(2026-12-26 확인). 97%까지만 한 줄로 본다
    room=(width-TABLE_CELL_MARGIN['left']-TABLE_CELL_MARGIN['right'])*CELL_FIT;total=0
    for line in str(text).split('\n'):
        n=1;x=0
        for word in re.findall(r'\S+\s*',line):
            w=text_width(word.rstrip(),face,size_pt,bold)
            if x and x+w>room:n+=1;x=0
            if w>room:n+=math.ceil(w/room)-1;x=w%room
            else:x+=w
            x+=text_width(word[len(word.rstrip()):],face,size_pt,bold)
        total+=n
    return max(1,total)

def title_lines(title,face,force=None):
    """제목 줄 목록. 한 줄(18pt)이 칸에 들면 한 줄, 아니면 두 줄(16pt).
    두 줄로 나눌 자리는 원고의 줄바꿈(\\n), 없으면 가운데에 가까운 빈칸.
    force: 1 또는 2로 줄 수를 정한다(JSON의 title_lines)."""
    parts=[x.strip() for x in title.split('\n') if x.strip()]
    one=' '.join(parts)
    if force==1:return [one]
    if force!=2 and text_width(one,face,TITLE_ONE_PT,bold=True)<=TITLE_BOX_WIDTH*TITLE_FIT:return [one]
    if len(parts)>=2:return [' '.join(parts[:-1]),parts[-1]] if len(parts)>2 else parts
    spaces=[i for i,ch in enumerate(one) if ch==' ']
    if not spaces:return [one]
    cut=min(spaces,key=lambda i:abs(i-len(one)/2))
    return [one[:cut],one[cut+1:]]

def mark_lead(mark):
    """글머리 앞 빈칸 수: 가. 0, 1) 2, 가) 4, (1) 6."""
    if re.fullmatch(r'\d+\)',mark):return 2
    if re.fullmatch(r'[가-하]\)',mark):return 4
    if re.fullmatch(r'\(\d+\)',mark):return 6
    return 0

def mark_width(mark,face,size_pt,lead=0):
    """앞 보통 빈칸(lead개) + '가.' 같은 표지 + 고정폭 빈칸의 폭(HWPUNIT, 1pt=100)."""
    adv=FONT_ADVANCE.get(face,DEFAULT_ADVANCE)
    em=sum(adv['hangul'] if '가'<=ch<='힣' else adv['digit'] if ch.isdigit() else adv.get(ch,0.5) for ch in mark)
    return round((em+adv[' ']+lead*adv.get('space',0.5))*size_pt*100)
def group_spans(block):
    """묶음 표("group": true)의 첫 칸: 줄 번호 → 아래로 묶을 줄 수. 위 칸에 묶인 줄은 0. 묶지 않으면 빈 사전."""
    if not block.get('group'):return {}
    rows=block['rows'];spans={};ri=1
    while ri<len(rows):
        n=1
        while ri+n<len(rows) and rows[ri+n][0]==rows[ri][0]:n+=1
        spans[ri]=n
        for k in range(1,n):spans[ri+k]=0
        ri+=n
    return spans

def cell_border(ri,ci,ncols,nrows=None,span=1):
    """Return (left, right, top, bottom, fill) for a cell by its position.
    Each side is (type, width, color). nrows=None: the last row is unknown."""
    left=TABLE_OUTER if ci==0 else TABLE_INNER
    right=TABLE_OUTER if ci==ncols-1 else TABLE_INNER
    top=TABLE_OUTER if ri==0 else TABLE_HEAD_RULE if ri==1 else TABLE_INNER
    bottom=TABLE_HEAD_RULE if ri==0 else TABLE_OUTER if nrows is not None and ri+span==nrows else TABLE_INNER
    return (left,right,top,bottom,TABLE_HEAD_FILL if ri==0 else None)

def load_template(template):
    with zipfile.ZipFile(template) as z: parts={i.filename:z.read(i.filename) for i in z.infolist()}
    sec=E.fromstring(parts['Contents/section0.xml'])
    t=sec[4].find('.//hp:tbl',NS) if len(sec)>=5 else None
    if t is None or len(sec[1].findall('.//hp:tr',NS))<2 or len(t.findall('hp:tr',NS))<2 or int(t.get('colCnt'))<2:
        raise ValueError('Template is not prepared; run clean_template.py on the school plan first')
    masthead=''.join(''.join(c.itertext()) for c in list(sec)[:3])
    return parts,sec,masthead

def build(data, target, base=None):
    if not isinstance(data,dict): raise ValueError('입력 JSON은 객체로 작성해 주세요')
    template=resolve_template(data.get('template'),base)
    parts,sec,masthead=load_template(template)
    validate(data,masthead)
    head=E.fromstring(parts['Contents/header.xml'])
    para_template=copy.deepcopy(sec[3]);table_template=copy.deepcopy(sec[4])
    run0=para_template.find('.//hp:run',NS);base_char=run0.get('charPrIDRef') if run0 is not None else '0'
    styles=head.find('.//hh:charProperties',NS);paras=head.find('.//hh:paraProperties',NS)
    def char(size,bold=False):
        el=copy.deepcopy(styles.find(f"hh:charPr[@id='{base_char}']",NS));i=str(max(int(x.get('id')) for x in styles)+1)
        el.set('id',i);el.set('height',str(int(size*100)))
        for sp in el.findall('hh:spacing',NS):
            for k in sp.attrib:sp.set(k,BODY_SPACING)
        for c in el.findall('hh:bold',NS):el.remove(c)
        if bold:E.SubElement(el,q('hh:bold'))
        styles.append(el);styles.set('itemCnt',str(len(styles)));return i
    chars={k:char(s,b) for k,s,b in [('heading',14,True),('subheading',12,False),('text',11,False),('note',10,False),('cell',10,False),('cellhead',10,True),('title',16,True),('title1',TITLE_ONE_PT,True),('formlabel',11,True),('formtitle',16,True)]}
    def para_style(base='0',center=False,heading=False):
        el=copy.deepcopy(paras.find(f"hh:paraPr[@id='{base}']",NS));i=str(max(int(x.get('id')) for x in paras)+1);el.set('id',i)
        el.find('hh:align',NS).set('horizontal','CENTER' if center else 'JUSTIFY')
        for line in el.findall('.//hh:lineSpacing',NS):line.set('value',BODY_LINE_SPACING if not center else CELL_LINE_SPACING)
        for margin in el.findall('.//hh:margin',NS):
            for child in margin:
                local=E.QName(child).localname
                child.set('value','500' if local=='prev' and heading else '0')
        br=el.find('hh:breakSetting',NS)
        if br is not None:br.set('keepWithNext','1' if heading else '0');br.set('keepLines','0')
        paras.append(el);paras.set('itemCnt',str(len(paras)));return i
    pst={k:para_style(center=(k=='cell'),heading=(k=='heading')) for k in ['heading','text','cell']}
    # 본문 글꼴 이름(내어쓰기 폭을 잴 때 쓴다)
    def body_face():
        ref=styles.find(f"hh:charPr[@id='{base_char}']",NS).find('hh:fontRef',NS)
        ff=head.find(".//hh:fontface[@lang='HANGUL']",NS)
        hit=ff.find(f"hh:font[@id='{ref.get('hangul')}']",NS) if ref is not None and ff is not None else None
        return hit.get('face') if hit is not None else ''
    face=body_face();hangs={}
    def hang_style(mark):
        width=mark_width(mark,face,11,lead=mark_lead(mark))
        if width not in hangs:
            i=para_style()
            for margin in paras.find(f"hh:paraPr[@id='{i}']",NS).findall('.//hh:margin',NS):
                for child in margin:
                    if E.QName(child).localname=='intent':child.set('value',str(-width))
            hangs[width]=i
        return hangs[width]
    # Table cells: line spacing 130% with a per-column horizontal alignment.
    cellpst={'CENTER':pst['cell']}
    for a in ('JUSTIFY','LEFT','RIGHT'):
        i=para_style(center=True);el=paras.find(f"hh:paraPr[@id='{i}']",NS);el.find('hh:align',NS).set('horizontal',a);cellpst[a]=i
    fills=head.find('.//hh:borderFills',NS);borders={}
    def border_fill(spec):
        if spec in borders:return borders[spec]
        left,right,top,bottom,fill=spec;i=str(max(int(x.get('id')) for x in fills)+1)
        el=E.SubElement(fills,q('hh:borderFill'),id=i,threeD='0',shadow='0',centerLine='NONE',breakCellSeparateLine='0')
        for tag in ('slash','backSlash'):E.SubElement(el,q('hh:'+tag),type='NONE',Crooked='0',isCounter='0')
        for tag,(kind,width,color) in zip(('leftBorder','rightBorder','topBorder','bottomBorder'),(left,right,top,bottom)):
            E.SubElement(el,q('hh:'+tag),type=kind,width=width,color=color)
        E.SubElement(el,q('hh:diagonal'),type='SOLID',width='0.12 mm',color='#000000')
        if fill:
            brush=E.SubElement(el,q('hc:fillBrush'));E.SubElement(brush,q('hc:winBrush'),faceColor=fill,hatchColor='#000000',alpha='0')
        fills.set('itemCnt',str(len(fills)));borders[spec]=i;return i
    counter=100000
    def pid():
        nonlocal counter
        counter+=1;return str(counter)
    def ptext(text,kind='text',pagebreak=False,cell=False,align='CENTER'):
        p=copy.deepcopy(para_template)
        hang=HANG_MARK.match(text) if kind=='text' and not cell else None
        if kind=='note' and not cell and text.lstrip().startswith('※'):text=NOTE_LEAD+text.lstrip()
        p.set('id',pid());p.set('pageBreak','1' if pagebreak else '0')
        p.set('paraPrIDRef',cellpst[align] if cell else hang_style(hang['mark']) if hang else pst['heading' if kind=='heading' else 'text'])
        for child in list(p):p.remove(child)
        run=E.SubElement(p,q('hp:run'),charPrIDRef=chars[kind])
        t=E.SubElement(run,q('hp:t'))
        if hang:
            # 1)부터는 앞에 빈칸 두 개씩 더 들인다(가. → 1) 두 칸 → 가) 네 칸 → (1) 여섯 칸). 2026-12-09 선생님 요청.
            # ※ 줄과 같은 보통 빈칸이다. 내어쓰기 폭(hang_style)에 함께 들어가 둘째 줄이 글 첫머리에 맞는다.
            t.text=' '*mark_lead(hang['mark'])+hang['mark'];E.SubElement(t,q('hp:fwSpace')).tail=text[hang.end():]
        else:t.text=text
        return p
    # Preserve school masthead, decorative title table and emblem; discard the samples.
    for child in list(sec)[3:]:sec.remove(child)
    titlep=sec[1].findall('.//hp:tr',NS)[1].find('hp:tc/hp:subList/hp:p',NS)
    for child in list(titlep):titlep.remove(child)
    # 제목은 한 줄(18pt)이 기본이고, 칸에 다 들지 않을 때만 두 줄(16pt)로 쓴다(2026-12-09 선생님 요청).
    lines=title_lines(data['title'],face,data.get('title_lines'))
    r=E.SubElement(titlep,q('hp:run'),charPrIDRef=chars['title1' if len(lines)==1 else 'title']);tt=E.SubElement(r,q('hp:t'))
    tt.text=lines[0]
    for line in lines[1:]:E.SubElement(tt,q('hp:lineBreak')).tail=line
    edges={}
    def edge_fill(bf,sides):
        """borderFill bf를 본떠 sides 면만 FORM_OUTER(0.5mm 검정 실선)로 바꾼 새 borderFill id."""
        key=(bf,sides)
        if key in edges:return edges[key]
        src=fills.find(f"hh:borderFill[@id='{bf}']",NS)
        el=copy.deepcopy(src);i=str(max(int(x.get('id')) for x in fills)+1);el.set('id',i)
        for tag in ('leftBorder','rightBorder','topBorder','bottomBorder'):
            side=el.find('hh:'+tag,NS)
            if tag in sides:
                side.set('type','SOLID');side.set('width',FORM_OUTER);side.set('color','#000000')
        fills.append(el);fills.set('itemCnt',str(len(fills)));edges[key]=i;return i
    def unify_form(moved):
        """지도일지·출석부의 글꼴·크기·색을 계획서 본문 표와 같게 맞춘다(2026-12-09 선생님 요청).
        견본은 함초롬바탕·한양중고딕·맑은 고딕, 파란 기울임 글씨가 섞여 있었다. 칸 크기·선은 그대로 둔다.
        붙임 줄은 11pt 굵게, 제목은 16pt 굵게, 큰 표 머리 줄은 10pt 굵게, 나머지 칸은 10pt."""
        for p in moved:
            if p.find('.//hp:tbl',NS) is None:
                txt=''.join(p.itertext()).strip()
                if not txt:continue
                cid=chars['formlabel'] if txt.startswith('[붙임') or txt.startswith('붙임') else chars['formtitle']
                for r in p.iter(q('hp:run')):r.set('charPrIDRef',cid)
                continue
            for tbl in p.iter(q('hp:tbl')):
                main=any(w in ''.join(tbl.itertext()).replace(' ','') for w in ('지도내용','출석확인란'))
                nrows,ncols=int(tbl.get('rowCnt')),int(tbl.get('colCnt'))
                for tc in tbl.iter(q('hp:tc')):
                    head=main and tc.find('hp:cellAddr',NS).get('rowAddr')=='0'
                    for r in tc.iter(q('hp:run')):r.set('charPrIDRef',chars['cellhead' if head else 'cell'])
                    if main and tc.getparent().getparent() is tbl:
                        # 바깥 테두리는 네 면 모두 0.5mm(2026-12-09 선생님 수정본). 줄을 늘이면 가운데 줄을
                        # 복제해 맨 아래 선이 0.12mm로 남던 것을 고친다.
                        a=tc.find('hp:cellAddr',NS);sp=tc.find('hp:cellSpan',NS)
                        r0,c0=int(a.get('rowAddr')),int(a.get('colAddr'))
                        sides={k for k,on in (('leftBorder',c0==0),('rightBorder',c0+int(sp.get('colSpan'))==ncols),
                                              ('topBorder',r0==0),('bottomBorder',r0+int(sp.get('rowSpan'))==nrows)) if on}
                        tc.set('borderFillIDRef',edge_fill(tc.get('borderFillIDRef'),frozenset(sides)))
    # The template has a reusable table shell; reproduce its borders/margins.
    def table(block):
        p=copy.deepcopy(table_template);p.set('id',pid());p.set('paraPrIDRef',pst['text'])
        t=p.find('.//hp:tbl',NS);t.set('id',pid());t.set('rowCnt',str(len(block['rows'])));t.set('colCnt',str(len(block['widths'])));t.set('pageBreak','CELL')
        samples=t.findall('hp:tr',NS);headercell=copy.deepcopy(samples[0][1]);bodycell=copy.deepcopy(samples[1][1])
        for row in t.findall('hp:tr',NS):t.remove(row)
        cell_face=body_face();fullwidth=47622;weights=block['widths'];widths=[round(fullwidth*w/sum(weights)) for w in weights];widths[-1]=fullwidth-sum(widths[:-1])
        totalheight=0;align=[ALIGN[a] for a in block.get('align',['center']*len(widths))]
        spans=group_spans(block);nrows=len(block['rows']);heights=[]
        for ri,values in enumerate(block['rows']):
            row=E.SubElement(t,q('hp:tr'))
            # 줄 높이는 실제 글자 폭으로 센 줄 수에 맞춘다. 글자 수로 어림하면 날짜처럼 숫자가 많은
            # 한 줄 칸이 두 줄 높이가 되어 표가 들쭉날쭉해진다. 모자라면 한/글이 알아서 늘린다.
            height=max(cell_lines(v,w,cell_face,bold=ri==0) for ci,(v,w) in enumerate(zip(values,widths)) if ci or spans.get(ri,1)==1)*1300+700
            totalheight+=height;heights.append(height)
            for ci,(value,width) in enumerate(zip(values,widths)):
                if ci==0 and spans.get(ri)==0:continue      # 위 칸과 묶인 자리
                span=spans.get(ri,1) if ci==0 else 1
                cell=copy.deepcopy(headercell if ri==0 else bodycell);cell.set('header','1' if ri==0 else '0')
                cell.set('borderFillIDRef',border_fill(cell_border(ri,ci,len(widths),nrows,span)))
                sub=cell.find('hp:subList',NS);sub.set('vertAlign','CENTER')
                for child in list(sub):sub.remove(child)
                for line in str(value).split('\n'):sub.append(ptext(line,'cellhead' if ri==0 else 'cell',cell=True,align='CENTER' if ri==0 else align[ci]))
                # hasMargin="1"이어야 한/글이 표 기본값(inMargin) 대신 칸 여백을 쓴다
                cell.set('hasMargin','1')
                cell.find('hp:cellMargin',NS).attrib.update({k:str(v) for k,v in TABLE_CELL_MARGIN.items()})
                cell.find('hp:cellAddr',NS).attrib.update({'colAddr':str(ci),'rowAddr':str(ri)})
                cell.find('hp:cellSpan',NS).attrib.update({'colSpan':'1','rowSpan':str(span)})
                cell.find('hp:cellSz',NS).attrib.update({'width':str(width),'height':str(height)})
                row.append(cell)
        for ri,n in spans.items():
            if n>1:t.findall('hp:tr',NS)[ri].find('hp:tc',NS).find('hp:cellSz',NS).set('height',str(sum(heights[ri:ri+n])))
        t.find('hp:sz',NS).attrib.update({'width':str(fullwidth),'height':str(totalheight)})
        inm=t.find('hp:inMargin',NS)
        if inm is not None:inm.attrib.update({k:str(v) for k,v in TABLE_CELL_MARGIN.items()})
        return p
    # ---- 근거형 절 제목 상자 ----
    def font_ids(face):
        """글꼴 이름 → 언어별 id. 양식에 없으면 언어마다 덧붙인다."""
        ids={}
        for ff in head.iterfind('.//hh:fontface',NS):
            fonts=ff.findall('hh:font',NS);hit=next((f for f in fonts if f.get('face')==face),None)
            if hit is None:
                hit=copy.deepcopy(fonts[0]);hit.set('id',str(len(fonts)));hit.set('face',face)
                for sub in list(hit):hit.remove(sub)
                ff.append(hit);ff.set('fontCnt',str(len(fonts)+1))
            ids[ff.get('lang').lower()]=hit.get('id')
        return ids
    def box_char(size,bold,color,face):
        i=char(size,bold);el=styles.find(f"hh:charPr[@id='{i}']",NS);el.set('textColor',color)
        ref=el.find('hh:fontRef',NS)
        if ref is not None:ref.attrib.update({k:v for k,v in font_ids(face).items() if k in ref.attrib})
        return i
    def image_fill_ids():
        """양식에 든 근거형 탭·밑줄 그림의 binaryItem id. 둘 다 있어야 그림으로 그린다."""
        manifest=E.fromstring(parts['Contents/content.hpf']);found={}
        for item in manifest.iterfind('.//opf:item',NS):
            href=item.get('href') or ''
            if href in parts and href.startswith('BinData/'):
                digest=hashlib.sha256(parts[href]).hexdigest()
                if digest in (BOX_TAB_SHA,BOX_RULE_SHA):found[digest]=item.get('id')
        return (found[BOX_TAB_SHA],found[BOX_RULE_SHA]) if len(found)==2 else None
    def box_fill(image=None,solid=None,bottom=None):
        i=str(max(int(x.get('id')) for x in fills)+1)
        el=E.SubElement(fills,q('hh:borderFill'),id=i,threeD='0',shadow='0',centerLine='NONE',breakCellSeparateLine='0')
        for tag in ('slash','backSlash'):E.SubElement(el,q('hh:'+tag),type='NONE',Crooked='0',isCounter='0')
        for tag in ('leftBorder','rightBorder','topBorder','bottomBorder'):
            kind,width,color=bottom if (tag=='bottomBorder' and bottom) else ('NONE','0.12 mm','#000000')
            E.SubElement(el,q('hh:'+tag),type=kind,width=width,color=color)
        E.SubElement(el,q('hh:diagonal'),type='SOLID',width='0.12 mm',color='#000000')
        if image:
            brush=E.SubElement(el,q('hc:fillBrush'));ib=E.SubElement(brush,q('hc:imgBrush'),mode='TOTAL')
            E.SubElement(ib,q('hc:img'),binaryItemIDRef=image,bright='0',contrast='0',effect='REAL_PIC',alpha='0')
        elif solid:
            brush=E.SubElement(el,q('hc:fillBrush'));E.SubElement(brush,q('hc:winBrush'),faceColor=solid,hatchColor='#000000',alpha='0')
        fills.set('itemCnt',str(len(fills)));return i
    box={}
    if data.get('section_style','box')=='box':
        pics=image_fill_ids()
        box['fills']=((box_fill(image=pics[0]),box_fill(image=pics[1])) if pics else
                      (box_fill(solid=BOX_TAB_GRAY),box_fill(bottom=('SOLID','0.7 mm',BOX_TAB_GRAY))))
        box['table_fill']=box_fill()
        box['chars']=(box_char(15,True,'#FFFFFF',BOX_NUMBER_FONT),box_char(16,False,'#000000',BOX_TITLE_FONT))
    def section_box(text,n,pagebreak=False):
        p=copy.deepcopy(table_template);p.set('id',pid());p.set('paraPrIDRef',pst['heading'])
        p.set('pageBreak','1' if pagebreak else '0')
        t=p.find('.//hp:tbl',NS);t.set('id',pid());t.attrib.update({'rowCnt':'1','colCnt':'2','repeatHeader':'0','borderFillIDRef':box['table_fill']})
        cell_tpl=copy.deepcopy(t.findall('hp:tr',NS)[1][1])
        for row in t.findall('hp:tr',NS):t.remove(row)
        row=E.SubElement(t,q('hp:tr'))
        for ci,(value,width) in enumerate(zip((ROMAN[n-1],heading_title(text)),BOX_WIDTHS)):
            cell=copy.deepcopy(cell_tpl);cell.set('header','0');cell.set('borderFillIDRef',box['fills'][ci])
            sub=cell.find('hp:subList',NS);sub.set('vertAlign','CENTER')
            for child in list(sub):sub.remove(child)
            para=ptext(value,'text',cell=True,align='CENTER' if ci==0 else 'LEFT')
            para.find('hp:run',NS).set('charPrIDRef',box['chars'][ci]);sub.append(para)
            cell.find('hp:cellMargin',NS).attrib.update({k:'141' for k in ('left','right','top','bottom')})
            cell.find('hp:cellAddr',NS).attrib.update({'colAddr':str(ci),'rowAddr':'0'})
            cell.find('hp:cellSpan',NS).attrib.update({'colSpan':'1','rowSpan':'1'})
            cell.find('hp:cellSz',NS).attrib.update({'width':str(width),'height':str(BOX_HEIGHT)})
            row.append(cell)
        t.find('hp:sz',NS).attrib.update({'width':str(sum(BOX_WIDTHS)),'height':str(BOX_HEIGHT)})
        # 상자 아래 2mm — 근거형 양식의 바깥 여백
        t.find('hp:outMargin',NS).attrib.update({'left':'0','right':'0','top':'0','bottom':'567'})
        return p
    # ---- 견본 붙임 옮기기 ----
    manifest=E.fromstring(parts['Contents/content.hpf'])
    importer=Importer(head,parts,manifest,pid);copied=[]
    sections=0
    for pi,page in enumerate(data['pages']):
        for bi,block in enumerate(page):
            # One empty line before each big number (after the first) and before 붙임.
            if bi>0 and (block['kind']=='heading' or (block['kind']=='text' and block['text'].startswith('붙임'))):
                sec.append(ptext('','text'))
            if block['kind'] in ('copy','form'):
                if block['kind']=='form':
                    key=forms.form_key(block['form'])
                    if key=='minutes':
                        # 참석 인원 칸이 가리킬 명부 붙임 번호(바로 다음 쪽의 명부)
                        nxt=data['pages'][pi+1][0] if pi+1<len(data['pages']) else {}
                        roster=nxt.get('kind')=='form' and forms.form_key(nxt.get('form'))=='roster'
                        block={**block,'_roster_no':label_no(nxt) if roster else None}
                    moved,summary=forms.bring_form(importer,block)
                    # 지도일지·출석부만 계획서 글꼴로 맞춘다. 협의록·명부 양식은 선생님이 계획서 안에서
                    # 고친 것이라 글꼴·선이 이미 계획서와 같다.
                    if key in LOG_ATT_NAMES:unify_form(moved)
                else:
                    found=resolve_source(block['source'],base)
                    moved,summary=importer.bring({**block,'_path':found,'_strict':False})
                if moved and pi>0 and bi==0:moved[0].set('pageBreak','1')
                # 결과보고 스킬이 붙임 자리의 숫자를 가려 볼 수 있게 문단 자리와 근거를 남긴다
                start=len(sec.findall('hp:p',NS))
                for p in moved:sec.append(p)
                copied.append({**summary,'at':[start,len(sec.findall('hp:p',NS))],'label':block.get('label'),'why':block.get('_why'),'year_ok':block.get('_year_ok'),'given':has_values(block)})
            elif block['kind']=='table':
                p=table(block)
                if pi>0 and bi==0:p.set('pageBreak','1')
                sec.append(p)
            elif block['kind']=='heading' and box:
                sections+=1;sec.append(section_box(block['text'],sections,pagebreak=pi>0 and bi==0))
            else:sec.append(ptext(block['text'],block['kind'],pagebreak=pi>0 and bi==0))
    # 바꿀 글은 같은 견본에서 옮긴 블록 중 어디에서든 한 번은 찾아야 한다(옛 날짜가 남지 않게).
    totals={}
    for c in copied:
        for r in c['replaced']:
            key=(c['source'],r['old']);totals[key]=totals.get(key,0)+r['count']
    missing=[old for (src,old),n in totals.items() if n==0]
    if missing:
        raise ValueError('견본 붙임에서 바꿀 글 '+', '.join(f'"{m}"' for m in missing)+'을(를) 찾지 못했어요. 견본의 글자를 그대로 적어 주세요')
    # Remove stale line-layout caches and any extra section, including manifest entries.
    for el in sec.findall('.//hp:linesegarray',NS):el.getparent().remove(el)
    for i,el in enumerate(sec.findall('.//hp:p',NS)):el.set('id',str(200000+i))
    head.set('secCnt','1')
    for el in manifest.xpath('//*[starts-with(@id,"section") and @id!="section0"] | //*[starts-with(@idref,"section") and @idref!="section0"]'):el.getparent().remove(el)
    manifest.find('.//opf:title',NS).text=data['title'].replace('\n',' ')
    for el in manifest.findall('.//opf:meta',NS):
        if el.get('name') in ('description','subject'):el.text=data.get('subject') or data['title'].split('\n')[-1]
        if el.get('name') in ('date','ModifiedDate'):el.text=data.get('doc_date') or datetime.date.today().isoformat()
    for name,root in [('Contents/header.xml',head),('Contents/section0.xml',sec),('Contents/content.hpf',manifest)]:parts[name]=E.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
    for name in [n for n in parts if re.fullmatch(r'Contents/section[1-9]\d*\.xml',n)]:parts.pop(name)
    parts.pop('Preview/PrvImage.png',None)
    def t_text(x):
        out=x.text or ''
        for b in x:
            local=E.QName(b).localname
            out+=('\n' if local=='lineBreak' else '\t' if local=='tab' else ' ' if local in ('fwSpace','nbSpace') else '')+(b.tail or '')
        return out
    texts=[t_text(x) for x in sec.findall('.//hp:t',NS)]
    parts['Preview/PrvText.txt']='\n'.join(texts).encode('utf-8')
    # Standard namespace prefixes are preserved by lxml. Run mandatory namespace fixer too.
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('mimetype',parts.pop('mimetype'),compress_type=zipfile.ZIP_STORED)
        for name,value in parts.items():z.writestr(name,value)
    subprocess.run([sys.executable,str(SCRIPTS/'fix_namespaces.py'),str(target)],check=True,stdout=subprocess.DEVNULL)
    sys.path.insert(0,str(SCRIPTS))
    import gate
    required=data.get('required_sections') or ['근거','목적']+(['예산'] if data.get('budget') else [])
    fs,blocked=gate.run(target,required=required)
    report={'copied':copied,'file':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'template':template.name,'template_sha256':hashlib.sha256(template.read_bytes()).hexdigest(),'checks':[f.__dict__ for f in fs],'blocked':bool(blocked),'visual_review':'pending','source_urls':data.get('source_urls',[])}
    target.with_suffix('.validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    target.with_suffix('.txt').write_text('\n'.join(texts))
    if blocked:raise ValueError('Output validation failed: '+str([f.detail for f in blocked]))
    return report

def variant_groups(data):
    """{그룹: [(쪽 번호, variant)]} — 가정통신문처럼 두 판을 함께 만드는 쪽."""
    groups={}
    for i,page in enumerate(data.get('pages') or []):
        v=page[0].get('variant') if page and isinstance(page[0],dict) else None
        if isinstance(v,dict) and v.get('group'):groups.setdefault(v['group'],[]).append((i,v))
    return groups

def pick_variants(data,compare=False):
    """compare=False: 그룹마다 default(없으면 첫 판)만 남긴 결재용 원고.
    compare=True: 모든 판을 남기고 판마다 맨 위에 '비교' 줄을 단 원고."""
    groups=variant_groups(data)
    if not groups:return data
    for g,opts in groups.items():
        if len(opts)<2:raise ValueError(f'"{g}" 판이 하나뿐이에요. 두 판 이상 적거나 variant를 빼 주세요')
        if len({v['name'] for _,v in opts})!=len(opts):raise ValueError(f'"{g}" 판 이름(name)이 겹쳐요')
        if sum(1 for _,v in opts if v.get('default'))>1:raise ValueError(f'"{g}"에 default가 둘 이상이에요')
    keep={};chosen=set()
    for g,opts in groups.items():
        c=next((i for i,v in opts if v.get('default')),opts[0][0]);chosen.add(c)
        for i,v in opts:keep[i]=compare or i==c
    out=copy.deepcopy(data);pages=[]
    for i,page in enumerate(out['pages']):
        if not keep.get(i,True):continue
        page=[{k:v for k,v in b.items() if k!='variant'} for b in page]
        if compare and i in keep:
            v=data['pages'][i][0]['variant']
            mark=' (결재본에 들어간 판)' if i in chosen else ''
            page.insert(0,{'kind':'note','text':f"◇ {v['group']} {v['name']} 판: {v['title']}{mark} — 비교용 줄이에요."})
        pages.append(page)
    out['pages']=pages
    return out

def compare_path(target,data):
    n=max(len(o) for o in variant_groups(data).values())
    word={2:'두',3:'세',4:'네'}.get(n,str(n))
    target=Path(target);return target.with_name(f'{target.stem}_{word} 판 비교{target.suffix}')

def has_values(block):
    """붙임에 값을 적었나. 칸 이름이나 문항만 바꾼 빈 양식은 아니다."""
    plain={'kind','form','label','title','variant','fields','areas','stay','average_only'}
    fields=block.get('fields') or {}
    names=json.dumps([{k:v for k,v in fields.items() if not k.endswith('이름')},block.get('areas')],ensure_ascii=False)
    return any(k not in plain and not k.startswith('_') for k in block) or bool(re.search(r'\d',re.sub(r'20\d\d|'+forms.LABEL,'',names)))

DATE=re.compile(r'(?:(?<!\d)(20\d\d)\.\s?)?(?<!\d)(\d{1,2})\.\s?(\d{1,2})\.\s?\(([월화수목금토일])\)|~\s?(\d{1,2})\.\s?\(([월화수목금토일])\)')

def weekday_notices(data):
    """연도 없이 적은 날짜의 요일이 맞는지(연도까지 적은 날짜는 gate.py가 막는다). 작년 글을 옮기다 남은 날짜가 여기서 드러난다."""
    texts=[line for page in data['pages'] for b in page for t in ([b['text']] if isinstance(b.get('text'),str) else [str(c) for r in b.get('rows') or [] for c in r]) for line in t.split('\n')]
    first=re.search(r'(20\d\d)\s?(?:학년도|년|\.)',data['title']) or next((m for t in texts if (m:=re.search(r'(20\d\d)\.\s?\d',t))),None)
    out=[];base=int(first[1]) if first else 0
    winter=any(m[2] and int(m[2])<3 for t in texts for m in DATE.finditer(t))      # 겨울방학 보고서는 11·12월에 준비한 날이 앞 해일 수 있다
    for text in texts if first else []:
        year,month,sure=base,0,False      # sure: 이 줄에서 연도를 읽었다
        for m in DATE.finditer(text):
            if m[1]:year,month,sure=int(m[1]),int(m[2]),True;continue
            if m[5] and not month:continue
            mon,day,name=(month,int(m[5]),m[6]) if m[5] else (int(m[2]),int(m[3]),m[4])
            days={}
            # '작년(2026. 10. 16.(금))보다 빠른 10. 8.(금)'처럼 앞 날짜와 해가 다를 수 있어 제목의 해도 본다
            for y in dict.fromkeys([year]+([year+1] if (mon<month if sure else mon<3) else [])+[base]+([base-1] if winter and mon>10 else [])):
                try:days.setdefault('월화수목금토일'[datetime.date(y,mon,day).weekday()],y)
                except ValueError:pass
            if name in days:year=days[name] if days[name]>=year else year
            else:
                note=f'날짜 확인: {mon}. {day}.({name})은 '+(f"{next(iter(days.values()))}년에 {next(iter(days))}요일이에요" if days else '없는 날이에요')+'. 작년 날짜가 남았는지 확인해 주세요'
                if note not in out:out.append(note)
            month=mon
    return out

def check_fixed_form(data):
    """정해진 양식이 있는 사업의 결과 보고는 학교 양식으로 만들지 않는다(2026-12-26 선생님 확인)."""
    name=fixed_form(data.get('title'))
    if name and table_text.is_result(data) and not str(data.get('school_form_ok') or '').strip():
        raise ValueError(f'정해진 양식이 있는 사업이에요({name}). 올해 공문에 붙은 서식을 먼저 찾고, 없으면 작년 파일의 양식을 그대로 써요(school-report-hwpx). '
                         '선생님이 학교 양식을 원하시면 school_form_ok에 그 말을 적어 주세요')

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('input',type=Path);ap.add_argument('-o','--output',type=Path,required=True)
    ap.add_argument('--school-form-ok',help='정해진 양식이 있는 사업을 학교 양식으로 만들 때 선생님이 하신 말');args=ap.parse_args()
    try:
        data=json.loads(args.input.read_text())
        validate(data)
        if args.school_form_ok:data['school_form_ok']=args.school_form_ok
        check_fixed_form(data)
        import annexes
        advice=annexes.public(annexes.recommend(data))
        report=build(pick_variants(data),args.output,base=args.input.parent)
        result={'file':report['file'],'package_checks':'passed','visual_review':'pending'}
        # 빠진 붙임 추천 — 선생님께 이유와 함께 보여 주고, 뺀 것은 annex_skip에 적는다
        if advice:result['recommended_annexes']=advice
        done=table_text.is_result(data)
        if annexes.checks(data):result['check_in_report' if done else 'check_in_plan']=annexes.checks(data)
        # 결과 보고 본문에서 표로 쓸 것과 글로 쓸 것(알리기만 한다)
        if done and table_text.notices(data):result['table_or_text']=table_text.notices(data)
        # 붙임에서 선생님께 확인할 것([확인 필요]로 둔 칸, 토·일요일인 활동 날짜)
        to_check=[f"{forms.form_name(c['form'])}: {x}" for c in report['copied'] if c.get('form') for x in c.get('to_check') or []]
        if done:to_check+=weekday_notices(data)
        if to_check:result['to_check']=to_check
        if variant_groups(data):
            cmp=build(pick_variants(data,compare=True),compare_path(args.output,data),base=args.input.parent)
            result['compare']=cmp['file']
            result['variants']={g:[f"{v['name']}: {v['title']}" for _,v in o] for g,o in variant_groups(data).items()}
        print(json.dumps(result,ensure_ascii=False))
    except (ValueError,KeyError,TypeError,IndexError,OSError,zipfile.BadZipFile) as e:
        print(f'만들지 못했어요. 입력 파일과 항목을 확인해 주세요: {e}',file=sys.stderr);return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
