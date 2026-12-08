import copy,json,re,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
from lxml import etree as E
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'scripts'))
import build,gate,fix_namespaces
EXAMPLE=R/'examples/sample_reading_week.json'


def body_example():
    """예시 계획서의 본문만(지도일지·출석부 쪽을 빼고 수당 검사를 끔) — 본문·표 모양 시험용."""
    data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
    data['pages'] = [p for p in data['pages'] if p[0]['kind'] != 'form']
    data['allowance'] = False
    return data
class BuildTests(unittest.TestCase):
 def setUp(self):self.data=body_example()
 def test_non_object_input_has_korean_error(self):
  with tempfile.TemporaryDirectory() as tmp:
   source=Path(tmp)/'입력.json';source.write_text('[]')
   result=subprocess.run([sys.executable,str(R/'scripts/build.py'),str(source),'-o',str(Path(tmp)/'결과.hwpx')],capture_output=True,text=True)
   self.assertEqual(result.returncode,1)
   self.assertIn('입력 JSON은 객체로 작성해 주세요',result.stderr)
   self.assertNotIn('Traceback',result.stderr)
 def test_invalid_budget_and_slots_show_korean_error(self):
  cases=[('budget',{}),('budget',{'items':[1],'total':1}),
         ('budget',{'items':[{'amount':1,'formula':123}],'total':1}),
         ('slots',[{}]),('slots',[{'periods':'1교시','classes':[{}]}])]
  with tempfile.TemporaryDirectory() as tmp:
   for key,value in cases:
    with self.subTest(key=key,value=value):
     data=copy.deepcopy(self.data);data[key]=value
     source=Path(tmp)/'입력.json';source.write_text(json.dumps(data,ensure_ascii=False))
     result=subprocess.run([sys.executable,str(R/'scripts/build.py'),str(source),'-o',str(Path(tmp)/'결과.hwpx')],capture_output=True,text=True)
     self.assertEqual(result.returncode,1)
     self.assertIn('확인해 주세요',result.stderr)
     self.assertNotIn('Traceback',result.stderr)
 def test_budget_bad_math_rejected(self):
  self.data['budget']['total']=400000
  with self.assertRaisesRegex(ValueError,'calculation'):build.validate(self.data)
 def test_budget_bad_formula_rejected(self):
  self.data['budget']['items'][1]['formula']='2,000원 × 61명'
  with self.assertRaisesRegex(ValueError,'calculation'):build.validate(self.data)
 def test_budget_stale_display_rejected(self):
  self.data['pages'][1][1]['rows'][2][2]='100,000'
  with self.assertRaisesRegex(ValueError,'displayed'):build.validate(self.data)
 def test_budget_amount_is_not_matched_inside_larger_number(self):
  self.data['pages'][1][1]['rows'][2][2]='1,120,000'
  self.data['pages'][1][1]['rows'][3][2]='1,420,000'
  with self.assertRaisesRegex(ValueError,'displayed'):build.validate(self.data)
 def test_budget_formula_and_amount_must_share_row(self):
  rows=self.data['pages'][1][1]['rows']
  rows[1][2],rows[2][2]=rows[2][2],rows[1][2]
  with self.assertRaisesRegex(ValueError,'같은 행'):build.validate(self.data)
 def test_older_budget_form_accepted(self):
  self.data['budget']={'unit_price':2000,'headcount':60,'total':120000}
  self.data['pages'][1][1]['rows'][3][2]='120,000'
  build.validate(self.data)
 def test_budget_and_slots_are_optional(self):
  for key in ('budget','slots','event_date','school','source_urls'):self.data.pop(key)
  build.validate(self.data)
 def test_school_must_match_template(self):
  with self.assertRaisesRegex(ValueError,'School'):build.validate(dict(self.data,school='다른초등학교'),'칠서초등학교')
 def test_duplicate_class_rejected(self):
  self.data['slots'][1]['classes'].append('1-1')
  with self.assertRaisesRegex(ValueError,'Duplicate'):build.validate(self.data)
 def test_timetable_stale_display_rejected(self):
  self.data['slots'][0]['classes'][0]='1-2'
  with self.assertRaisesRegex(ValueError,'Timetable'):build.validate(self.data)
 def test_table_shape_rejected(self):
  self.data['pages'][0][11]['rows'][1].pop()
  with self.assertRaisesRegex(ValueError,'Nonrectangular'):build.validate(self.data)
 def test_invalid_column_alignment_rejected(self):
  self.data['pages'][0][11]['align']=['center','middle','justify','justify']
  with self.assertRaisesRegex(ValueError,'alignment'):build.validate(self.data)
  self.data['pages'][0][11]['align']=['center','center']
  with self.assertRaisesRegex(ValueError,'alignment'):build.validate(self.data)
 def test_missing_template_reported(self):
  with self.assertRaises(FileNotFoundError):build.resolve_template('없는양식.hwpx',R)
 def test_template_has_no_earlier_plan(self):
  with zipfile.ZipFile(build.DEFAULT_TEMPLATE) as z:
   names=z.namelist();text=z.read('Preview/PrvText.txt').decode();sec=z.read('Contents/section0.xml').decode()
   meta=z.read('Contents/content.hpf').decode()
  body=''.join(E.fromstring(sec.encode()).itertext())
  self.assertEqual([n for n in names if n.startswith('Contents/section')],['Contents/section0.xml'])
  self.assertNotIn('Preview/PrvImage.png',names)
  self.assertIn('칠서초등학교',text)
  for word in ('두드림','google','http','000','학생','강사'):self.assertNotIn(word,body)
  self.assertNotIn('fieldBegin',sec)  # formula fields keep earlier values
  self.assertEqual(body.count('칠서초등학교'),2)  # masthead school name and emblem caption
  self.assertNotIn('lastsaveby" content="text">',meta)
 def test_build_preserves_school_and_writes_content(self):
  self.data['pages'][-1].append({'kind':'note','text':'검사: A & B < C'})
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'검증.hwpx';result=build.build(self.data,out)
   self.assertFalse(result['blocked'])
   self.assertTrue(out.with_suffix('.validation.json').exists())
   with zipfile.ZipFile(out) as z:
    text=z.read('Preview/PrvText.txt').decode();root=E.fromstring(z.read('Contents/section0.xml'))
    self.assertIn('칠서초등학교',text);self.assertIn('420,000',text);self.assertIn('검사: A & B < C',text)
    self.assertNotIn('제목',text.split('\n')[:20])
    self.assertEqual(len(root.findall('.//hp:pic',build.NS)),1)
    for t in root.findall('.//hp:tbl',build.NS):
     self.assertEqual(len(t.findall('hp:tr',build.NS)),int(t.get('rowCnt')))
 def test_cell_border_by_position(self):
  O=('SOLID','0.4 mm','#000000');D=('DOUBLE_SLIM','0.5 mm','#000000');I=('SOLID','0.12 mm','#808080')
  head=build.cell_border(0,1,4,5);first=build.cell_border(1,0,4,5);mid=build.cell_border(2,1,4,5);last=build.cell_border(4,3,4,5)
  self.assertEqual(head,(I,I,O,D,'#E7E7E7'))
  self.assertEqual(first,(O,I,D,I,None))
  self.assertEqual(mid,(I,I,I,I,None))
  self.assertEqual(last,(I,O,I,O,None))
  # 한 줄짜리 머리행만 있는 표도 바깥은 검정이다
  self.assertEqual(build.cell_border(0,0,1,1),(O,O,O,D,'#E7E7E7'))
 def test_body_cells_have_room_inside(self):
  # 칸 안 여백: 좌우 1.8mm(510), 위아래 0.5mm(141). hasMargin=1이어야 한/글이 칸 값을 쓴다
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'여백.hwpx';self.assertFalse(build.build(self.data,out)['blocked'])
   with zipfile.ZipFile(out) as z:root=E.fromstring(z.read('Contents/section0.xml'))
  want={'left':'510','right':'510','top':'141','bottom':'141'}
  tables=[t for t in root.findall('.//hp:tbl',build.NS)[1:] if not (t.get('rowCnt')=='1' and t.get('colCnt')=='2')]
  self.assertEqual(len(tables),2)
  for t in tables:
   self.assertEqual(dict(t.find('hp:inMargin',build.NS).attrib),want)
   for tc in t.iter(build.q('hp:tc')):
    self.assertEqual(tc.get('hasMargin'),'1')
    self.assertEqual(dict(tc.find('hp:cellMargin',build.NS).attrib),want)
 def test_table_lines_are_achromatic(self):
  for ri in range(4):
   for ci in range(3):
    for side in build.cell_border(ri,ci,3,4)[:4]:
     r,g,b=(int(side[2][i:i+2],16) for i in (1,3,5));self.assertTrue(r==g==b,side)
  fill=build.TABLE_HEAD_FILL;self.assertTrue(fill[1:3]==fill[3:5]==fill[5:7],fill)
 def test_blank_line_before_heading_and_hanging_indent(self):
  # 글 한 줄 제목("1. 근거")일 때의 빈 줄 규칙. 제목 상자(기본)는 아래 시험이 본다.
  data=copy.deepcopy(self.data);data['section_style']='line'
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'빈줄.hwpx';build.build(data,out)
   with zipfile.ZipFile(out) as z:head=E.fromstring(z.read('Contents/header.xml'));root=E.fromstring(z.read('Contents/section0.xml'))
  ns=dict(build.NS,hc='http://www.hancom.co.kr/hwpml/2011/core')
  intent={p.get('id'):p.find('.//hh:margin/hc:intent',ns).get('value') for p in head.find('.//hh:paraProperties',ns)}
  body=[p for p in root.findall('hp:p',ns)][3:]
  text=lambda p:''.join(p.xpath('./hp:run/hp:t//text()',namespaces=ns))
  heads=[i for i,b in enumerate(body) if re.match(r'^\d+\. ',text(b))]
  self.assertGreater(len(heads),1)
  for i in heads[1:]:
   if body[i].get('pageBreak')=='1':continue
   self.assertEqual(text(body[i-1]),'',text(body[i]))
  # 표지 뒤는 고정폭 빈칸, 내어쓰기는 표지+고정폭 빈칸 폭(양쪽 정렬에도 둘째 줄이 맞는다)
  marks=[p for p in body if re.match(r'^[가-하]\.\S',text(p)) and p.find('./hp:run/hp:t/hp:fwSpace',ns) is not None]
  self.assertTrue(marks)
  want=str(-build.mark_width('가.','한컴산뜻돋움',11))
  for p in marks:self.assertEqual(intent[p.get('paraPrIDRef')],want)
 def test_blank_line_before_section_box(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'상자빈줄.hwpx';build.build(copy.deepcopy(self.data),out)
   with zipfile.ZipFile(out) as z:root=E.fromstring(z.read('Contents/section0.xml'))
  ns=build.NS
  body=[p for p in root.findall('hp:p',ns)][3:]
  text=lambda p:''.join(p.xpath('./hp:run/hp:t//text()',namespaces=ns))
  boxes=[i for i,b in enumerate(body) if b.find('.//hp:tbl',ns) is not None and b.find('.//hp:tbl',ns).get('rowCnt')=='1' and b.find('.//hp:tbl',ns).get('colCnt')=='2']
  self.assertGreater(len(boxes),1)
  for i in boxes[1:]:
   if body[i].get('pageBreak')=='1':continue
   self.assertEqual(text(body[i-1]),'');self.assertIsNone(body[i-1].find('.//hp:tbl',ns))
 def test_table_style_in_output(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'표양식.hwpx';self.assertFalse(build.build(self.data,out)['blocked'])
   with zipfile.ZipFile(out) as z:head=E.fromstring(z.read('Contents/header.xml'));root=E.fromstring(z.read('Contents/section0.xml'))
  ns=dict(build.NS,hc='http://www.hancom.co.kr/hwpml/2011/core')
  fills={b.get('id'):b for b in head.find('.//hh:borderFills',ns)}
  self.assertEqual(int(head.find('.//hh:borderFills',ns).get('itemCnt')),len(fills))
  aligns={p.get('id'):p.find('hh:align',ns).get('horizontal') for p in head.find('.//hh:paraProperties',ns)}
  side=lambda tc,k:(lambda b:(b.get('type'),b.get('width'),b.get('color')))(fills[tc.get('borderFillIDRef')].find('hh:'+k,ns))
  # 본문 표만 센다 — 절 제목 상자(1행 2칸)와 머리말 제목 상자는 뺀다
  tables=[t for t in root.findall('.//hp:tbl',ns)[1:] if not (t.get('rowCnt')=='1' and t.get('colCnt')=='2')]
  self.assertEqual(len(tables),2)
  O=('SOLID','0.4 mm','#000000');D=('DOUBLE_SLIM','0.5 mm','#000000');I=('SOLID','0.12 mm','#808080')
  for t in tables:
   rows=[r.findall('hp:tc',ns) for r in t.findall('hp:tr',ns)];n=len(rows[0]);m=len(rows)
   for tc in rows[0]:
    self.assertEqual(fills[tc.get('borderFillIDRef')].find('.//hc:winBrush',ns).get('faceColor'),'#E7E7E7')
    self.assertEqual(side(tc,'topBorder'),O)
    self.assertEqual(side(tc,'bottomBorder'),D)
   for ri,row in enumerate(rows[1:],1):
    for ci,tc in enumerate(row):
     self.assertEqual(side(tc,'topBorder'),D if ri==1 else I)
     self.assertEqual(side(tc,'bottomBorder'),O if ri==m-1 else I)
     self.assertEqual(side(tc,'leftBorder'),O if ci==0 else I)
     self.assertEqual(side(tc,'rightBorder'),O if ci==n-1 else I)
     self.assertIsNone(fills[tc.get('borderFillIDRef')].find('.//hc:winBrush',ns))
  for t in tables:
   self.assertEqual(dict(t.find('hp:inMargin',ns).attrib),{k:str(v) for k,v in build.TABLE_CELL_MARGIN.items()})
   for tc in t.findall('.//hp:tc',ns):self.assertEqual(dict(tc.find('hp:cellMargin',ns).attrib),{k:str(v) for k,v in build.TABLE_CELL_MARGIN.items()})
  schedule=next(t for t in tables if t.find('.//hp:t',ns).text=='시간')
  body=schedule.findall('hp:tr',ns)[1].findall('hp:tc',ns)
  self.assertEqual([aligns[tc.find('.//hp:p',ns).get('paraPrIDRef')] for tc in body],['CENTER','CENTER','JUSTIFY','JUSTIFY'])
 def test_bad_weekday_blocked(self):
  result=gate.check_weekday(['2026. 12. 15.(월)'],[])
  self.assertFalse(result.ok);self.assertTrue(result.blocking)
 def test_output_budget_mismatch_blocked(self):
  tab={'rows':3,'cols':2,'cells':[{'row':0,'col':0,'text':'내용'},{'row':0,'col':1,'text':'금액'}, {'row':1,'col':0,'text':'체험비'},{'row':1,'col':1,'text':'530,000'}, {'row':2,'col':0,'text':'합계'},{'row':2,'col':1,'text':'500,000'}]}
  self.assertFalse(gate.check_budget([tab]).ok)
 def test_empty_table_rejected_before_budget_check(self):
  self.data['pages'][0][11]['rows']=[]
  with self.assertRaisesRegex(ValueError,'rows'):build.validate(self.data)
 def test_invalid_block_rejected(self):
  self.data['pages'][0][0]={}
  with self.assertRaisesRegex(ValueError,'kind'):build.validate(self.data)
 def test_attendance_column_mismatch_blocks(self):
  tab={'rows':2,'cols':4,'cells':[{'row':0,'col':0,'text':'출석'},{'row':1,'col':1,'text':'성명'}]}
  result=gate.check_attend([tab]);self.assertFalse(result.ok);self.assertTrue(result.blocking)
 def test_bad_package_is_reported_as_blocked(self):
  with tempfile.TemporaryDirectory() as tmp:
   findings,blocked=gate.run(Path(tmp)/'없음.hwpx')
   self.assertEqual(findings,blocked);self.assertEqual(blocked[0].check,'open')
 def test_mimetype_package_rules(self):
  with tempfile.TemporaryDirectory() as tmp:
   original=Path(tmp)/'원본.hwpx';build.build(self.data,original)
   self.assertTrue(gate.check_open(original).ok)
   with zipfile.ZipFile(original) as z:
    entries=[(info,z.read(info)) for info in z.infolist()]
   cases={'순서':entries[1:2]+entries[:1]+entries[2:],
          '압축':[(entries[0][0],entries[0][1])]+entries[1:],
          '내용':[(entries[0][0],b'application/hwp+zip\n')]+entries[1:]}
   for name,items in cases.items():
    with self.subTest(name=name):
     path=Path(tmp)/(name+'.hwpx')
     with zipfile.ZipFile(path,'w') as z:
      for info,data in items:
       info=copy.copy(info)
       if name=='압축' and info.filename=='mimetype':info.compress_type=zipfile.ZIP_DEFLATED
       z.writestr(info,data)
     result=gate.check_open(path)
     self.assertFalse(result.ok);self.assertTrue(result.blocking)
     self.assertIn('mimetype',result.detail)
 def test_namespace_fix_preserves_namespaced_attributes(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=str(Path(tmp)/'문서.hwpx')
   with zipfile.ZipFile(path,'w') as z:z.writestr('Contents/section0.xml',b'<ns0:p xmlns:ns0="http://www.hancom.co.kr/hwpml/2011/paragraph" ns0:id="1"/>')
   fix_namespaces.fix_hwpx_namespaces(path)
   with zipfile.ZipFile(path) as z:root=E.fromstring(z.read('Contents/section0.xml'))
   self.assertEqual(root.get('{http://www.hancom.co.kr/hwpml/2011/paragraph}id'),'1')
 def test_page_starting_with_table_breaks_page(self):
  self.data['pages'][1].insert(0,self.data['pages'][1].pop(1))
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'계획.hwpx';build.build(self.data,out)
   with zipfile.ZipFile(out) as z:root=E.fromstring(z.read('Contents/section0.xml'))
   table=next(p for p in root.findall('hp:p',build.NS) if '산출 내역' in ''.join(p.itertext()))
   self.assertEqual(table.get('pageBreak'),'1')

class SectionBoxTests(unittest.TestCase):
 """절 제목은 기본으로 칠서초 근거형 제목 상자(회색 탭 Ⅰ │ 밑줄 위 제목)다."""
 def setUp(self):self.data=body_example()
 def boxes(self,out):
  with zipfile.ZipFile(out) as z:
   sec=E.fromstring(z.read('Contents/section0.xml'));head=E.fromstring(z.read('Contents/header.xml'))
  found=[]
  for t in sec.iter(build.q('hp:tbl')):
   if t.get('rowCnt')=='1' and t.get('colCnt')=='2':
    cells=t.findall('.//hp:tc',build.NS)
    found.append(([''.join(c.itertext()).strip() for c in cells],cells))
  return found,head
 def test_title_drops_any_number(self):
  for text in ('1. 근거','Ⅰ 근거','Ⅰ. 근거','2) 목적','근거','  12. 기대 효과'):
   with self.subTest(text=text):self.assertIn(build.heading_title(text),('근거','목적','기대 효과'))
 def test_box_is_default_and_numbers_in_order(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'계획.hwpx';report=build.build(self.data,out)
   found,head=self.boxes(out)
  self.assertFalse(report['blocked'])
  self.assertEqual([texts for texts,_ in found],[['Ⅰ','근거'],['Ⅱ','목적'],['Ⅲ','운영 방침'],['Ⅳ','세부 운영 내용'],['Ⅴ','예산'],['Ⅵ','기대 효과']])
  checks={c['check']:c for c in report['checks']}
  self.assertTrue(checks['secnum']['ok']);self.assertIn('ⅠⅡⅢⅣⅤⅥ',checks['secnum']['detail'])
  self.assertTrue(checks['empty']['ok'])        # 표 안의 '근거'·'목적'을 필수 절로 읽는다
 def test_box_uses_the_school_tab_and_rule_pictures(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'계획.hwpx';build.build(self.data,out)
   found,head=self.boxes(out)
  _,cells=found[0];pics=[]
  for c in cells:
   fill=head.find(f".//hh:borderFill[@id='{c.get('borderFillIDRef')}']",build.NS)
   img=fill.find('.//hc:img',build.NS);pics.append(img.get('binaryItemIDRef') if img is not None else None)
  self.assertEqual(pics,['image1','image2'])
  run=cells[0].find('.//hp:run',build.NS);char=head.find(f".//hh:charPr[@id='{run.get('charPrIDRef')}']",build.NS)
  self.assertEqual((char.get('height'),char.get('textColor')),('1500','#FFFFFF'))
  self.assertIsNotNone(char.find('hh:bold',build.NS))
 def test_without_school_pictures_draws_solid_box(self):
  # 다른 학교 양식에는 근거형 그림이 없다 — 단색 탭과 굵은 밑줄로 같은 모양을 그린다
  original=build.BOX_TAB_SHA;build.BOX_TAB_SHA='0'*64
  try:
   with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)/'계획.hwpx';report=build.build(self.data,out)
    found,head=self.boxes(out)
  finally:build.BOX_TAB_SHA=original
  self.assertFalse(report['blocked'])
  _,cells=found[0]
  tab=head.find(f".//hh:borderFill[@id='{cells[0].get('borderFillIDRef')}']",build.NS)
  rule=head.find(f".//hh:borderFill[@id='{cells[1].get('borderFillIDRef')}']",build.NS)
  self.assertEqual(tab.find('.//hc:winBrush',build.NS).get('faceColor'),build.BOX_TAB_GRAY)
  self.assertEqual(rule.find('hh:bottomBorder',build.NS).get('type'),'SOLID')
 def test_line_style_keeps_old_headings(self):
  self.data['section_style']='line'
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'계획.hwpx';report=build.build(self.data,out)
   found,_=self.boxes(out)
   text=out.with_suffix('.txt').read_text()
  self.assertFalse(report['blocked']);self.assertEqual(found,[])
  self.assertIn('1. 근거',text)
 def test_bad_style_and_too_many_sections_rejected(self):
  with self.assertRaisesRegex(ValueError,'section_style'):build.validate(dict(self.data,section_style='round'))
  data=copy.deepcopy(self.data)
  data['pages'][0]+=[{'kind':'heading','text':f'{n}. 절'} for n in range(7,12)]
  with self.assertRaisesRegex(ValueError,'Ⅰ~Ⅹ'):build.validate(data)
if __name__=='__main__':unittest.main()
