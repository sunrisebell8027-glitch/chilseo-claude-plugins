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
DEFAULT_TEMPLATE = SKILL/'templates'/'chilseo_plan_template.hwpx'
NS = {k: f'http://www.hancom.co.kr/hwpml/2011/{v}' for k,v in [('hp','paragraph'),('hh','head'),('hc','core')]}
NS['opf']='http://www.idpf.org/2007/opf/'
def q(k):
    a,b=k.split(':'); return '{'+NS[a]+'}'+b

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

def formula_product(formula):
    """'5,000원 × 106명 × 2회' -> 1060000; None if a factor has no number."""
    product=1
    for part in re.split(r'[×xX*]',formula):
        m=re.search(r'\d[\d,]*',part)
        if not m:return None
        product*=int(m.group().replace(',',''))
    return product

def validate(data, masthead_text=None):
    if not isinstance(data,dict): raise ValueError('입력 JSON은 객체로 작성해 주세요')
    for key in ('title','pages'):
        if not data.get(key): raise ValueError(f'{key} 항목을 입력해 주세요')
    if not isinstance(data['title'],str): raise ValueError('title은 글자로 입력해 주세요')
    if not isinstance(data['pages'],list) or any(not isinstance(p,list) or not p for p in data['pages']):
        raise ValueError('pages에는 비어 있지 않은 쪽 목록을 입력해 주세요')
    for page in data['pages']:
        for block in page:
            if not isinstance(block,dict) or block.get('kind') not in ('heading','subheading','text','note','table'):
                raise ValueError('각 블록의 kind를 확인해 주세요')
            if block['kind']=='table':
                rows=block.get('rows'); widths=block.get('widths'); align=block.get('align')
                if not isinstance(rows,list) or not rows or not isinstance(widths,list) or not widths or any(type(w) not in (int,float) or not math.isfinite(w) or w<=0 for w in widths):
                    raise ValueError('표의 rows와 양수 widths를 확인해 주세요')
                if any(not isinstance(row,list) or len(row)!=len(widths) for row in rows): raise ValueError('Nonrectangular table: 표의 칸 수를 맞춰 주세요')
                if align is not None and (not isinstance(align,list) or len(align)!=len(widths) or any(a not in ALIGN for a in align)):
                    raise ValueError('Invalid table column alignment: 표의 align을 확인해 주세요')
            elif not isinstance(block.get('text'),str): raise ValueError('각 글 블록에 text를 입력해 주세요')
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
        if not isinstance(budget,dict) or not budget:
            raise ValueError('budget에 예산 항목과 합계를 입력해 주세요')
        if 'items' in budget:
            if not isinstance(budget['items'],list) or not all(isinstance(i,dict) for i in budget['items']):
                raise ValueError('budget의 items를 예산 항목 목록으로 입력해 주세요')
        elif any(type(budget.get(k)) is not int for k in ('unit_price','headcount','total')):
            raise ValueError('budget의 unit_price, headcount, total을 정수로 입력해 주세요')
        items,total=budget_items(budget)
        if not items or type(total) is not int or total<=0: raise ValueError('Budget values must be positive integers')
        for item in items:
            if type(item.get('amount')) is not int or item['amount']<=0: raise ValueError('Budget values must be positive integers')
            if item.get('formula') and (not isinstance(item['formula'],str) or formula_product(item['formula'])!=item['amount']): raise ValueError('Budget calculation mismatch')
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
            elif block['kind'] not in ('heading','subheading','text','note'): raise ValueError('Unknown content block')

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
# Wrapped "가. …" lines start under the text, not under the marker (내어쓰기 16 pt).
HANG_INDENT='-1600'
HANG_MARK=re.compile(r'^(?:[가-하]\.|\d+\)|\(\d+\)|[가-하]\))\s')
def cell_border(ri,ci,ncols,nrows=None):
    """Return (left, right, top, bottom, fill) for a cell by its position.
    Each side is (type, width, color). nrows=None: the last row is unknown."""
    left=TABLE_OUTER if ci==0 else TABLE_INNER
    right=TABLE_OUTER if ci==ncols-1 else TABLE_INNER
    top=TABLE_OUTER if ri==0 else TABLE_HEAD_RULE if ri==1 else TABLE_INNER
    bottom=TABLE_HEAD_RULE if ri==0 else TABLE_OUTER if nrows is not None and ri==nrows-1 else TABLE_INNER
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
        for c in el.findall('hh:bold',NS):el.remove(c)
        if bold:E.SubElement(el,q('hh:bold'))
        styles.append(el);styles.set('itemCnt',str(len(styles)));return i
    chars={k:char(s,b) for k,s,b in [('heading',14,True),('subheading',12,False),('text',11,False),('note',10,False),('cell',10,False),('cellhead',10,True),('title',16,True)]}
    def para_style(base='0',center=False,heading=False):
        el=copy.deepcopy(paras.find(f"hh:paraPr[@id='{base}']",NS));i=str(max(int(x.get('id')) for x in paras)+1);el.set('id',i)
        el.find('hh:align',NS).set('horizontal','CENTER' if center else 'JUSTIFY')
        for line in el.findall('.//hh:lineSpacing',NS):line.set('value','150' if not center else '130')
        for margin in el.findall('.//hh:margin',NS):
            for child in margin:
                local=E.QName(child).localname
                child.set('value','500' if local=='prev' and heading else '0')
        br=el.find('hh:breakSetting',NS)
        if br is not None:br.set('keepWithNext','1' if heading else '0');br.set('keepLines','0')
        paras.append(el);paras.set('itemCnt',str(len(paras)));return i
    pst={k:para_style(center=(k=='cell'),heading=(k=='heading')) for k in ['heading','text','cell']}
    pst['hang']=para_style()
    for margin in paras.find(f"hh:paraPr[@id='{pst['hang']}']",NS).findall('.//hh:margin',NS):
        for child in margin:
            if E.QName(child).localname=='intent':child.set('value',HANG_INDENT)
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
        style='heading' if kind=='heading' else ('hang' if kind=='text' and HANG_MARK.match(text) else 'text')
        p.set('id',pid());p.set('pageBreak','1' if pagebreak else '0');p.set('paraPrIDRef',cellpst[align] if cell else pst[style])
        for child in list(p):p.remove(child)
        run=E.SubElement(p,q('hp:run'),charPrIDRef=chars[kind])
        E.SubElement(run,q('hp:t')).text=text
        return p
    # Preserve school masthead, decorative title table and emblem; discard the samples.
    for child in list(sec)[3:]:sec.remove(child)
    titlep=sec[1].findall('.//hp:tr',NS)[1].find('hp:tc/hp:subList/hp:p',NS)
    for child in list(titlep):titlep.remove(child)
    r=E.SubElement(titlep,q('hp:run'),charPrIDRef=chars['title']);tt=E.SubElement(r,q('hp:t'))
    # A newline in the title becomes a Hangul line break.
    first,*rest=data['title'].split('\n');tt.text=first
    for line in rest:E.SubElement(tt,q('hp:lineBreak')).tail=line
    # The template has a reusable table shell; reproduce its borders/margins.
    def table(block):
        p=copy.deepcopy(table_template);p.set('id',pid());p.set('paraPrIDRef',pst['text'])
        t=p.find('.//hp:tbl',NS);t.set('id',pid());t.set('rowCnt',str(len(block['rows'])));t.set('colCnt',str(len(block['widths'])));t.set('pageBreak','CELL')
        samples=t.findall('hp:tr',NS);headercell=copy.deepcopy(samples[0][1]);bodycell=copy.deepcopy(samples[1][1])
        for row in t.findall('hp:tr',NS):t.remove(row)
        fullwidth=47622;weights=block['widths'];widths=[round(fullwidth*w/sum(weights)) for w in weights];widths[-1]=fullwidth-sum(widths[:-1])
        totalheight=0;align=[ALIGN[a] for a in block.get('align',['center']*len(widths))]
        for ri,values in enumerate(block['rows']):
            row=E.SubElement(t,q('hp:tr'))
            # Conservative heights; Hangul reflows long cell text automatically.
            height=max(2000,max(math.ceil(max(1,len(str(v)))/(max(1,w/1000)))*1400+500 for v,w in zip(values,widths)))
            totalheight+=height
            for ci,(value,width) in enumerate(zip(values,widths)):
                cell=copy.deepcopy(headercell if ri==0 else bodycell);cell.set('header','1' if ri==0 else '0')
                cell.set('borderFillIDRef',border_fill(cell_border(ri,ci,len(widths),len(block['rows']))))
                sub=cell.find('hp:subList',NS);sub.set('vertAlign','CENTER')
                for child in list(sub):sub.remove(child)
                for line in str(value).split('\n'):sub.append(ptext(line,'cellhead' if ri==0 else 'cell',cell=True,align='CENTER' if ri==0 else align[ci]))
                # hasMargin="1"이어야 한/글이 표 기본값(inMargin) 대신 칸 여백을 쓴다
                cell.set('hasMargin','1')
                cell.find('hp:cellMargin',NS).attrib.update({k:str(v) for k,v in TABLE_CELL_MARGIN.items()})
                cell.find('hp:cellAddr',NS).attrib.update({'colAddr':str(ci),'rowAddr':str(ri)})
                cell.find('hp:cellSpan',NS).attrib.update({'colSpan':'1','rowSpan':'1'})
                cell.find('hp:cellSz',NS).attrib.update({'width':str(width),'height':str(height)})
                row.append(cell)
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
    sections=0
    for pi,page in enumerate(data['pages']):
        for bi,block in enumerate(page):
            # One empty line before each big number (after the first) and before 붙임.
            if bi>0 and (block['kind']=='heading' or (block['kind']=='text' and block['text'].startswith('붙임'))):
                sec.append(ptext('','text'))
            if block['kind']=='table':
                p=table(block)
                if pi>0 and bi==0:p.set('pageBreak','1')
                sec.append(p)
            elif block['kind']=='heading' and box:
                sections+=1;sec.append(section_box(block['text'],sections,pagebreak=pi>0 and bi==0))
            else:sec.append(ptext(block['text'],block['kind'],pagebreak=pi>0 and bi==0))
    # Remove stale line-layout caches and any extra section, including manifest entries.
    for el in sec.findall('.//hp:linesegarray',NS):el.getparent().remove(el)
    for i,el in enumerate(sec.findall('.//hp:p',NS)):el.set('id',str(200000+i))
    head.set('secCnt','1')
    manifest=E.fromstring(parts['Contents/content.hpf'])
    for el in manifest.xpath('//*[starts-with(@id,"section") and @id!="section0"] | //*[starts-with(@idref,"section") and @idref!="section0"]'):el.getparent().remove(el)
    manifest.find('.//opf:title',NS).text=data['title'].replace('\n',' ')
    for el in manifest.findall('.//opf:meta',NS):
        if el.get('name') in ('description','subject'):el.text=data.get('subject') or data['title'].split('\n')[-1]
        if el.get('name') in ('date','ModifiedDate'):el.text=data.get('doc_date') or datetime.date.today().isoformat()
    for name,root in [('Contents/header.xml',head),('Contents/section0.xml',sec),('Contents/content.hpf',manifest)]:parts[name]=E.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
    for name in [n for n in parts if re.fullmatch(r'Contents/section[1-9]\d*\.xml',n)]:parts.pop(name)
    parts.pop('Preview/PrvImage.png',None)
    texts=[(x.text or '')+''.join('\n'+(b.tail or '') for b in x.findall('hp:lineBreak',NS)) for x in sec.findall('.//hp:t',NS)]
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
    report={'file':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'template':template.name,'template_sha256':hashlib.sha256(template.read_bytes()).hexdigest(),'checks':[f.__dict__ for f in fs],'blocked':bool(blocked),'visual_review':'pending','source_urls':data.get('source_urls',[])}
    target.with_suffix('.validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    target.with_suffix('.txt').write_text('\n'.join(texts))
    if blocked:raise ValueError('Output validation failed: '+str([f.detail for f in blocked]))
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('input',type=Path);ap.add_argument('-o','--output',type=Path,required=True);args=ap.parse_args()
    try:
        report=build(json.loads(args.input.read_text()),args.output,base=args.input.parent)
        print(json.dumps({'file':report['file'],'package_checks':'passed','visual_review':'pending'},ensure_ascii=False))
    except (ValueError,KeyError,TypeError,IndexError,OSError,zipfile.BadZipFile) as e:
        print(f'만들지 못했어요. 입력 파일과 항목을 확인해 주세요: {e}',file=sys.stderr);return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
