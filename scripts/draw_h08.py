"""PinWeave 0.7.1. Simplified PCB teaching views, no production geometry."""
from html import escape
from pathlib import Path
import xml.etree.ElementTree as ET
A='#ffb65d'; B='#71caff'; G='#6de5bf'; Y='#f4d287'; W='#edf6f8'; R='#ff927d'; D='#10232e'
def panel(n,b):
 layers=[[] for i in range(6)]
 def add(k,s):layers[k].append(s)
 def rect(x,y,w,h,f,stroke='none',k=2,r=3,extra=''):
  add(k,f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{stroke}" {extra}/>')
 def dot(x,y,r=6,f=Y,k=3):add(k,f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}"/>')
 def text(x,y,s,size=15,c=W,k=5):
  add(k,f'<text x="{x}" y="{y}" text-anchor="middle" fill="{c}" font-size="{size}" font-weight="600">{escape(s)}</text>')
 def tr(path,c=A,w=7,k=1,dash=''):
  add(k,f'<path d="M{path}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{dash or "none"}"/>')
 def via(x,y,c=Y,r=7):
  dot(x,y,r+2,D);dot(x,y,r,c);dot(x,y,r*.52,D)
 def zone(x,y,w,h,s='',c=None):
  color=c or (R if b else G)
  rect(x,y,w,h,color,color,4,6,'fill-opacity=".09" stroke-dasharray="5 4" stroke-width="2"')
  if s:text(x+w/2,y+18,s,14,color)
 def box(x,y,w,h,s,f='#18242d'):
  rect(x-w/2,y-h/2,w,h,f,'#94aeb6',3,4)
  if s:text(x,y+5,s,14)
 def sm(x,y,s='',v=False,off=-20):
  for i in [-16,16]:rect(x-7+(0 if v else i),y-8+(i if v else 0),14,16,Y)
  rect(x-(8 if v else 12),y-(12 if v else 7),16 if v else 24,24 if v else 14,'#bea786' if s.startswith('C') else '#25343e','#d6e4da',3,2)
  if s:text(x+(34 if v else 0),y+(5 if v else off),s,14)
 def ic(x,y,s='U1',quad=True):
  for i in range(-30,31,15):
   for j in [-40,40]:
    rect(x+j-8,y+i-4,16,8,Y)
    if quad:rect(x+i-4,y+j-8,8,16,Y)
  box(x,y,69,69,s);dot(x-24,y-24,3,W,4)
 def hd(x,y,num=4,dy=26,dx=0):
  for i in range(num):via(x+i*dx,y+i*dy,Y,9)
 def port(x,y,s='J1'):
  box(x,y,44,64,s,'#526773')
  for i in [-16,0,16]:rect(x+(22 if x<240 else -34),y+i-4,12,8,Y)
 def group(x,y):
  ic(x,y,'FET',False);sm(x,y-61);via(x-34,y+54);via(x+34,y+54)
 def bus(x,y,X,Y0,count=4,step=15):
  for i in range(count):tr(f'{x} {y+i*step} H{(x+X)//2-i*9} l{abs(Y0-y)} {Y0-y} H{X}',A,4)
 def plane(x,y,w,h):rect(x,y,w,h,'#207060','#319686',0)
 def hole(x,y):dot(x,y,22,Y);dot(x,y,15,'#edf3f5')
 def led(x,y):sm(x,y);rect(x-8,y-5,16,10,'#b2ef96',k=4)
 def bar(x,y,s):
  box(x,y,66,50,s,'#495d69')
  for i in [-43,43]:rect(x+i-10,y-14,20,28,Y)
 def cap(x,y):sm(x,y,'',True)
 def pair(x,y,n1,n2):
  via(x,y);via(x,y+48);text(x,y-16,n1);text(x,y+75,n2)
 def power(x,y,label):
  # SO-8 style top view. Source group at upper left, gate at lower left.
  rect(x-43,y-38,86,76,'#142e3a','#95aebc',2,5)
  rect(x+2,y-33,32,66,'#c7914b',k=3)
  for j in range(4):
   v=y-27+18*j
   for dx in [-52,37]:rect(x+dx,v-5,15,10,Y,k=3)
  rect(x-52,y-29,11,40,B,k=2)
  dot(x-29,y-26,3,W,4)
  text(x-21,y-3,'S',14,B);text(x-21,y+31,'G',14,G);text(x+19,y+5,'D',15,D)
  text(x,y-46,label,13)
 def qfn(x,y):
  rect(x-46,y-46,92,92,'#192c36','#88aab3',2)
  for i in [-30,-10,10,30]:
   for e in [-45,45]:
    rect(x+e-9,y+i-5,18,10,Y,k=3)
    rect(x+i-5,y+e-9,10,18,Y,k=3)
  rect(x-26,y-26,52,52,'#ae8049',k=3)
  dot(x-39,y-39,3,W,4)
  for i in [-17,17]:
   for j in [-17,17]:via(x+i,y+j,B,5)
  text(x,y+5,'EP',13)
 if n==67:
  qfn(234,121);bar(362,111,'L1')
  rect(277,99,44,43,'#b77d42',k=0)
  for yy in [111,131]:tr(f'279 {yy}H319',A,9)
  x=47 if b else 137
  sm(x,121,'',True)
  tr(f'{x} 105H{x+17}L{x+23} 111H189',A,9)
  tr(f'{x} 137H{x+17}L{x+23} 131H189',B,9)
  via(x-18,137,B);tr(f'{x-18} 137H{x}',B,6)
  zone(x-13,81,207-x,77)
  text(x,67,'CIN');text(158,96,'VIN',13);text(147,178,'PGND');text(305,84,'SW')
  sm(435,127,'',True);tr('405 111H435',A,10);tr('435 143V169',B);via(435,169,B)
  text(438,91,'COUT',13);text(235,206,'QFN · EP 透视',14)
 elif n==86:
  power(361,125,'Q1');x=80 if b else 157
  ic(x,137,'DRV',False)
  sm(251,152,'Rg',False,34);tr(f'{x+40} 152H235 M267 152H316',G,5)
  tr(f'{x+40} 122H152V48H286V116H316' if b else '197 122H258L264 116H316',B,6)
  tr('406 125H449',A,15);text(236,98 if not b else 34,'源极返回',14,B)
  text(250,220,'独立返回至源极端 · 仅示驱动支路',13)
 elif n==88:
  power(284,66,'');power(284,177,'')
  text(184,46,'HS');text(174,217,'LS')
  x=40 if b else 141
  sm(x,118,'',True);text(x+37,82,'CIN')
  tr(f'{x} 102V12H353V66H329',A,10)
  tr(f'{x} 134V168H239',B,11)
  tr('239 57H213V122H350V177H329 M350 122H435',G,9)
  text(409,106,'SW');text(91,35,'DC+');text(91,193,'DC−')
 elif n==104:
  ic(82,112,'RF',False)
  yy=68 if b else 112
  tr(f'122 112H181V{yy}H227 M259 {yy}H309V112H427',A,9)
  sm(243,yy,'C1')
  for j,xx in enumerate([181,309]):
   sm(xx,130,'',True);tr(f'{xx} 146V168',B);via(xx,168,B)
   text(xx,196,'L'+str(j+1),14)
  via(427,112);text(416,92,'ANT');text(238,49,'π · 并 L / 串 C / 并 L',15)
 elif n==106:
  ic(98,121,'MCU');x=344 if b else 252
  box(x,121,62,90,'XTAL','#496774')
  for y,cy in [(106,84),(136,158)]:
   rect(x-40,y-6,15,12,Y);tr(f'138 {y}H{x-33}',A,5)
   u=x-66
   sm(u,cy,'',True);tr(f'{u} {y}V{cy+(16 if cy<121 else -16)}',A,5)
   v=47 if cy<121 else 195
   tr(f'{u} {cy+(-16 if cy<121 else 16)}V{v}',B,4);via(u,v,B)
   text(u-31,cy+5,'CL',13)
  xx=222 if b else 370
  tr(f'{xx} 39V193',R,5,1,'5 6');text(xx,24,'CLK',14,R)

 elif n==68:
  ic(122,119,'REG');bar(266,104,'L');tr('162 104H223',A,12);tr('309 104H417',A,11);via(417,104)
  plane(180,74,38,62);text(200,61,'SW')
  sm(331,183,'R1',False,31);sm(236,183,'R2',False,31)
  tr('395 104V165L377 183H347',G,4);tr('315 183H252',G,4)
  tr('220 183H195',B);via(195,183,B)
  tr('162 149H247L274 176V183' if not b else '162 149H175V123H222L274 175V183',G,4,1,'5 4' if b else '')
  text(151,182,'FB');zone(173,80,62,65) if b else zone(222,136,63,33)
 elif n in (69,72,76):
  ic(240,120,'ADC' if n==76 else 'MCU')
  sm(155,119,'',True);tr('155 103H200',A)
  x=48 if b else 130;tr(f'155 135H{x}',B);via(x,135,B);text(x,163,'GND',14,B)
  if n==72:
   x=75 if b else 331
   sm(x,74,'C2',True);tr(f'{x} 58H300V90H280',A,5);via(x+22,90,B);tr(f'{x} 90h22',B,5)
   text(328,154,'VDD2')
  elif n==76:
   text(151,79,'REF');text(240,192,'AGND');tr('38 120H114L174 60H406' if b else '40 211H418',R,4,1,'5 5')
   text(377,50 if b else 196,'CLK',14,R)
  else:
   text(154,72,'VDD');text(335,119,'GND',14,B);tr('280 135H326',B);via(326,135,B)
   tr(f'{x} 135V201H326V135',B,3,0,'4 6');text(231,225,'参考层回流投影',14,B)
 elif n==70:
  ic(250,120,'REG')
  if not b:
   cap(158,120);bar(371,120,'L');tr('158 104H210');tr('158 136H210',B);tr('290 120H328',A,12)
  else:
   cap(66,120);bar(137,120,'L');tr('66 104V58H200V105H210');tr('66 136V182H200V135H210',B);tr('290 120H320V212H189V120H180',A,8,1,'5 6')
  text(124,38,'VIN / PGND',15)
 elif n==71:
  bar(94,94,'L');ic(382,109,'LOAD')
  tr('137 94H342',A,12);x=302 if b else 180
  y=175 if b else 126
  cap(x,y);tr(f'{x} 94V{y-16}');tr(f'{x} {y+16}v18',B);via(x,y+34,B)
  text(220,69,'VOUT');text(142,191,'返回端',14,B)
 elif n==73:
  for yy in [90,105,120,135]:
   for xx in [177,257]:rect(xx-8,yy-4,16,8,Y)
  box(217,113,68,64,'AMP');dot(193,90,3,W,4);text(217,56,'SOIC-8',14);port(40,105,'IN');port(433,105,'OUT')
  tr('68 105H177');tr('257 105H405')
  y=212 if b else 163;sm(217,y,'Rf',False,-19 if b else 30)
  tr(f'177 135H143V{y}H201',G,4);tr(f'233 {y}H{365 if b else 283}V105',G,4)
  zone(130,129,250 if b else 170,y-112)
 elif n==74:
  port(46,120,'IN');x=305 if b else 155
  ic(x,120,'BUF',False);port(435,120,'ADC')
  tr(f'74 120H{x-40}',G,5);tr(f'{x+40} 120H407',A)
  tr('116 210V142H242V54' if b else '100 209H384',R,4,1,'5 5')
  text(175,99,'高阻端' if b else '',14,G);text(190,168 if b else 194,'CLK',14,R)
  zone(75,96,x-116,52)
 elif n==75:
  for y in (63,176):port(42,y,'IN');ic(240,y,'AMP',False);port(437,y,'OUT');tr(f'280 {y}H409')
  if b:tr('70 63H108L189 176H200',A,4,1,'6 5');tr('70 176H102L191 63H200',B,4,1,'6 5')
  else:tr('70 63H200');tr('70 176H200',B)
  text(140,29,'A');text(140,211,'B')
 elif n==77:
  ic(235,120,'ADC');ic(386,120,'MCU');ic(91,120,'AFE',False)
  tr('131 120H195',G);bus(275,105,346,105,3)
  tr('385 80V33H122V77' if b else '386 80V36H306',R,4,1,'5 5');text(341,24,'CLK',14,R)
  zone(29,56,147,130,'模拟侧');text(240,218,'共用连续参考面',14,B)
 elif n in (78,91):
  port(43,99,'J1');ic(391,99,'AFE' if n==78 else 'IC',False)
  x=285 if b else 112
  tr('71 99H351' if n==91 else '71 99H194 M226 99H351')
  if n==78:sm(210,99,'R')
  y=158 if b else 115
  sm(x,y,'TVS',True);tr(f'{x} 99V{y-16}')
  end=103 if b else 112
  tr(f'{x} {y+16}V196H{end}',B);via(end,196,B)
  text(104,221,'GND',14,B);text(64,42,'入口')
  zone(83,70,x-42,118 if b else 86)

 elif n==79:
  ic(234,77,'DBG',False);ic(234,177,'MCU',False)
  port(40,77,'USB');tr('68 77H194')
  if b:port(40,177,'USB');tr('68 177H194');zone(12,33,102,117);zone(12,116,102,115)
  else:port(439,177,'USB');tr('411 177H274');zone(12,23,95,110);zone(371,121,94,110)
  text(339,57,'线缆包络',15)
 elif n==80:
  hd(79,50,9,0,32);hd(79,190,9,0,32);ic(190,120,'MCU')
  zone(55,27,307,186);text(209,20,'扩展板投影');x=292 if b else 413
  dot(x,120,35,'#9fadaf');dot(x,120,28,'#364552');text(x,126,'C1');text(x,176,'高件')
 elif n==81:
  box(113,120,64,64,'');dot(113,120,20,'#b8cccf')
  x=176 if b else 309
  hd(x,54,6);zone(39,43,156,154,'按压范围')
  text(x+62,122,'排针')
 elif n==82:
  port(40,127,'IN');ic(382,127,'DUT',False)
  hd(210,127,2,0,39);tr('68 127H209 M249 127H342',A,9,0)
  zone(180,30,100,130,'夹具入口')
  hd(150,72 if b else 196,6,0,32);text(234,223,'扩展排针')
 elif n==83:
  hd(105,89,6,0,52);zone(73,52,330,68,'背面焊脚投影')
  x=209;y=131 if b else 186
  ic(x,y,'U2',False);text(340,180,'BOTTOM')
 elif n==84:
  hole(122,122);zone(51,48,143,148,'工具包络')
  x=209 if b else 361
  port(x,121,'J2');text(x+28,191,'插座')
 elif n==85:
  for i,x in enumerate([102,240,378]):
   box(x,42,83,45,'UVW'[i]);group(x,158)
   if not b:tr(f'{x+41} 158h17V83H{x}V64',A,10)
   else:
    end=[378,102,240][i]
    tr(f'{x+41} 158L{end} 64',B if i else A,4,1,'6 6')
  text(240,231,'相序投影 · 非铜线' if b else '单元与端子相向',13)
 elif n==87:
  tr('45 79H188 M292 79H437',A,29)
  for x in [183,297]:
   rect(x-20,52,40,44,Y);rect(x-9,102,18,14,Y)
  box(240,85,90,64,'RSH');text(240,33,'电流 →',16,A)
  for x,to,sx in [(183,214,82),(297,266,398)]:
   if b:tr(f'{sx} 79V148H{x}L{to} 179',G,4)
   else:tr(f'{x} 110V148L{to} 179',G,4)
   dot(sx if b else x,79 if b else 110,4,G);via(to,179,G,6)
  text(214,208,'IN+',14);text(266,208,'IN−',14);zone(155,99,170,32,'',G)
 elif n==89:
  ic(387,119,'ADC',False)
  for y in [51,119,187]:sm(84,y)
  plane(171,83,112,69);text(227,104,'SW')
  for i,y in enumerate([51,119,187]):
   mid=y if b else [43,64,187][i]
   tr(f'100 {y}H117L158 {mid}H288L335 {104+i*15}H347',G,4,1,'6 4' if b else '')
  zone(160,73,133,89)
 elif n==90:
  x=76 if b else 238;ic(x,174,'CTRL',False)
  for j,u in enumerate([87,238,389]):
   box(u,49,82,42,'DRV '+str(j+1))
   tr(f'{u} 70 L{x-40+j*40} 141',G,3,1,'5 6')
  text(370,211,'控制路径投影',14)
 elif n==92:
  for x in [114,233,352]:
   hd(x,86,3,32);box(x,102,26,52,'');text(x,55,'JP')
  zone(51,125 if b else 177,370,55);text(235,201 if b else 216,'线束投影')
 elif n==93:
  ic(393,106,'DUT',False);tr('353 106H246');via(246,106,Y,11)
  x,y=(67,188) if b else (201,106)
  via(x,y,B,11);text(x,y+34,'GND',14,B);text(246,83,'TP')
  tr(f'{x} {y-19}V43H246V66',W,2,4,'4 5');text((x+246)/2,32,'探头跨度',14)
 elif n==94:
  hd(124,59,4,0,76);ic(237,179,'U1')
  for i in range(4):
   x=124+i*76;u=207+(3-i if b else i)*15
   text(x,35,str(i+1));tr(f'{x} 59L{u} 139',G,3,1,'5 6')
  text(354,205,'飞线投影',14)
 elif n==95:
  port(41,80,'TX');port(435,80,'RX');tr('69 80H407')
  x=193 if b else 382
  sm(x,142,'RT',True);tr(f'382 80 V109 H{x} V126');tr(f'{x} 158V190',B);via(x,190,B)
  text(189,54,'单端末端并联',14)
 elif n==96:
  for x in range(155,330,45):
   for y in [95,145]:via(x,y,Y,10)
  zone(57 if b else 134,61,93 if b else 224,118)
  text(237,38,'探针阵列');text(101 if b else 237,206,'背面支撑')
 elif n==97:
  port(46,110,'VIN');port(432,110,'BAT');ic(229,110,'CHG')
  tr('74 110H189',A,15)
  tr('269 110H300V184H376V110H404' if b else '269 110H404',A,6 if b else 15)
  for x in [170,287]:
   via(x,140,B);tr(f'{189 if x==170 else 269} 140H{x}',B)
  text(237,211,'充电电流路径')
 elif n in (98,99):
  ic(244,130,'CHG');zone(164,55,160,152,'热影响示意',R)
  if n==98:
   for y in range(70,178,23):rect(31,y,12,16,D)
   text(77,46,'通风侧');x=119 if b else 76
   box(x,133,54,54,'RH');dot(x,118,5,D,4)
   if not b:rect(115,85,10,94,D)
   else:plane(103,103,126,59)
  else:
   box(74,122,91,128,'CELL','#3a5661');x=325 if b else 134
   sm(x,125,'NTC');tr('341 125H397' if b else '150 125V216H377V125H397',G,4);via(397,125);text(397,103,'TS')
 elif n==100:
  led(224,140);zone(186,108,76,64);text(224,84,'透光窗')
  y=124 if b else 191
  rect(50,y,369,35,'#d5914e',k=4,extra='fill-opacity=".76"');text(118,y+23,'排线')
 elif n==101:
  plane(60,45,360,155);rect(120,78,84,84,Y)
  for x in [138,162,186]:
   for y in [96,120,144]:via(x,y,D,5);dot(x,y,2,W)
  rect(234,41,26,150 if b else 35,D);text(161,64,'EP');text(338,119,'散热铜区');text(247,223,'槽口')
 elif n==102:
  ic(122,120,'IC');sm(213,119,'R')
  x=283 if b else 390
  dot(x,118,42,'#a4aeb2');dot(x,118,37,'#41505b');text(x,123,'高件')
  zone(178,76,142,98);text(240,56,'返修工具')

 elif n==103:
  ic(135,121,'RF IC');sm(239,121,'C3',True)
  tr('175 106H239');text(202,90,'RF');tr('176 144L198 179',W,1,4,'3 4');text(198,196,'F23')
  plane(330,60,95,127);text(377,119,'GND')
  if b:tr('239 137H313L350 174',B);via(350,174,B)
  else:tr('239 137H175',B)
  zone(156,122,110,51);text(204,220,'VSS_PA',14,B)
 elif n in (105,109):
  ic(90,126,'RX' if n==109 else 'RF',False)
  x=266 if b and n==109 else 184
  y=126
  sm(x+64,y,'' if n==109 else 'L1');via(421,126);text(421,101,'PORT',13)
  tr(f'130 126H{x}V{y}H{x+48} M{x+80} {y}H{x+103}V126H421',A,9)
  leg=180 if b and n==105 else y+18
  sm(x,leg,'',True);text(x-32,leg+10,'C1',13)
  tr(f'{x} {y}V{leg-16}')
  tr(f'{x} {leg+16}v16',B);via(x,leg+32,B)
  if n==109:
   tr('140 71H392' if not b else '145 107H294',R,5);text(178,53 if not b else 84,'TX',14,R)
   if not b:
    for u in range(149,391,35):via(u,95,B,5)
 elif n in (107,115):
  left=104 if b else 16
  rect(0,0,480,240,'#eef3f6',k=0,r=0)
  rect(98,6,373,228,'#144754','#659397',0,9)
  zone(left+1,57,86,125,'',Y)
  tr(f'{left+83} 126h-18v-36h-17v64h-15v-64h-15v64', '#ba7538',6)
  box(left+147,119,117,123,'MODULE','#586c7c')
  for i in range(7):
   for y in (54,183):rect(left+100+i*15,y,9,12,Y)
  dot(left+83,126,5,A,4);text(left+101,215,'馈点',14,Y)
  tr(f'{left+83} 135V195',Y,1,4,'4 5')
  if n==107:zone(130 if b else 322,46,115,147,'电池投影',R)
  text(356,32,'主板边界');text(101,30,'◀',17,G)
 elif n==108:
  ic(247,120,'SoC')
  via(43,120);text(49,159,'ANT')
  hd(424,72,5,24)
  if b:
   tr('287 120H310V48H75L43 80V120',A)
   tr('207 120H178V196H394L424 148V120',B)
  else:tr('43 120H207',A);tr('287 120H424',B)
  text(318 if b else 175,100,'RF')
 elif n==110:
  plane(44,53,390,148);x=82 if b else 270
  rect(x,60,127,134,D,k=0);text(x+64,177,'无铜',14)
  for u,label in [(144,'BALUN'),(333,'SUB-GHz')]:
   text(u,37,label)
   for xx in [u-32,u+32]:sm(xx,117)
   tr(f'{u-16} 117h32',A,6)
   zone(u-66,80,132,70)
  text(238,224,'顶层投影  /  内层 1',14)
 elif n==111:
  for j,y in enumerate([97,145]):
   x=293 if b and j else 219
   via(71,y);via(410,y);text(41,y+5,'PN'[j]);sm(x,y)
   tr(f'71 {y}H{x-16} M{x+16} {y}H410' if not b or not j else '71 145H134L167 178H244L277 145 M309 145H410',A if not j else G,5)
  zone(179,60,163 if b else 85,133)
 elif n==112:
  plane(57,48,366,145)
  tr('72 102H209',A);tr('209 102H404',B)
  for x in [72,209,404]:via(x,102,Y,9)
  x=392 if b else 209
  via(x,152,G,9);text(x,190,'GND',14,G)
  text(206,78,'信号孔');text(94,83,'L1');text(380,83,'L4')
  zone(185,86,x-161,80)
  text(242,223,'两孔绝缘 · GND 仅缝合同网地层',14)
 elif n==113:
  plane(36,30,407,180);rect(209,26,59,122,D,k=0);text(238,65,'缺口')
  tr('74 105H406' if b else '74 105H130L202 177H278L350 105H406')
  via(74,105);via(406,105);text(122,53,'GND')
 elif n==114:
  ic(103,119,'RF IC',False)
  for i in [-1,1]:
   y=119+i*(15 if b else 61);sm(295,y)
   tr(f'143 {119+i*15}H171L217 {y}H279 M311 {y}H416',A if i==-1 else G)
   via(416,y)
  text(315,33,'RX1');text(315,214,'RX2')
  if not b:
   for x in range(207,425,34):via(x,119,B,5)
 elif n==116:
  dot(368,123,34,Y);dot(368,123,24,D);dot(368,123,8,Y)
  tr('368 123H310Q260 123 260 173T200 223H29' if b else '368 123H29','#97bed1',14)
  hole(223,136 if b else 57);zone(183,95 if b else 17,80,80)
  text(64,93 if not b else 198,'出口');text(365,58,'同轴座')
 elif n in (117,118,120):
  ic(94,115,'MCU')
  if n==118:
   rect(330,68,82,94,'#102633','#88abae')
   for col in range(5):
    for row in range(5):dot(341+15*col,85+row*15,5,Y,3)
   text(371,188,'BGA 焊盘投影',13)
  else:ic(381,115,'MEM',False)
  if n==118 and b:
   for j in range(3):tr(f'54 {100+j*15}L{401} {100+j*15}',G,3,1,'4 5');dot(54,100+j*15,4,G,4);dot(401,100+j*15,4,G,4)
   text(238,52,'背向焊盘 · 飞线')
  else:
   bus(134,85,341,85,5) if n!=117 or not b else [tr(f'134 {85+15*i}H341',A,3,1,'5 4') for i in range(5)]
   if n==117:
    x=218
    for i in range(3):sm(x+i*49,114 if b else 46)
    zone(156,68,167,94)
   if n==120:
    port(435,192,'J');via(63 if b else 359,192);tr('63 192H407' if b else '359 192H407',B)
    text(91 if b else 358,218,'IO')
   if n==118:text(238,52,'相向焊盘')
 elif n==119:
  for i,x in enumerate([95,183,271,359]):
   y=[52,111,64,128][i] if b else 102
   sm(x,y,'R'+str(i+1));tr(f'{x+16} {y}V185',A,5);via(x+16,185)
  text(235,220,'同组无极性器件')
 elif n==121:
  port(51,83,'IN');sm(222,83,'FB')
  tr('79 83H206')
  if b:port(51,151,'OUT');tr('238 83H307V151H79',G)
  else:port(421,83,'OUT');tr('238 83H393',G)
  zone(87,57,104,123 if b else 63)
 elif n==122:
  port(45,72,'IN');port(433,72,'OUT');tr('73 72H405')
  y=149 if b else 90
  cap(226,y);tr(f'226 72V{y-16}');tr(f'226 {y+16}v22'+('H374' if b else ''),B)
  via(374 if b else 226,y+38,B)
  text(226,45,'TAP')
 elif n==123:
  ic(375,95,'LOAD',False);sm(208,80,'FB')
  tr('54 80H192 M224 80H335');via(54,80)
  x=137 if b else 282
  cap(x,126);tr(f'{x} 80V110');tr(f'{x} 142V167',B);via(x,167,B)
  text(207,213,'检查电容所在电源域',14)
 elif n in (124,126):
  for j,y in enumerate([63,176]):
   port(46,y,'IN');port(431,y,'OUT')
   x=138 if b and j and n==126 else 240
   if n==124 and not j:tr('74 63H403')
   else:
    sm(x,y,'DUT' if n==124 else 'AB'[j],False,34)
    tr(f'74 {y}H{x-16} M{x+16} {y}H403' if not b or not j else f'74 {y}H{x-16} M{x+16} {y}H306L336 206H373L403 176')
  text(240,33,'直通' if n==124 else '夹具 A')
 elif n==125:
  for i,y in enumerate([85,155]):
   via(69,y);via(412,y)
   for x in [191,289]:rect(x-11,y-9,22,18,Y)
   tr(f'69 {y}H191 M289 {y}H412' if not b else f'69 {y}L191 {240-y} M289 {240-y}H412',A if not i else B,5,1,'6 5' if b else '')
  box(240,120,84,110,'CMC');dot(210,84,4,Y,4)
  text(236,208,'交叉飞线 · 核对端号' if b else '核对绕组配对')
 else:raise ValueError(n)
 bg='<rect width="480" height="240" rx="11" fill="#114653" stroke="#32757d"/>'
 return bg+''.join(f'<g class="l{i}">'+''.join(v)+'</g>' for i,v in enumerate(layers))

caps="""CIN 紧靠 VIN 与 PGND|电容远离开关对
从输出侧安静取样|反馈贴近 SW
电源与回地一起缩短|正向短，回地远
优先保留输入通道|电感占用输入侧
输出电容靠近电感出口|支路拉长，另查远端储能
每个电源域就近旁路|电容集中，第二路绕远
反馈元件贴近反相端|反馈延伸到输出端口
缓冲前先缩短高阻段|时钟与输入长距离并行
两路就近进入各自通道|通道登记颠倒，需交叉
参考支路避开时钟|数字边沿侵入基准区
数字活动集中在右侧|时钟绕回前端
保护节点靠近入口|保护节点落在串阻后
线缆从不同边缘进入|两处操作空间重叠
高件留在叠板外|高件需复核净空
按压区无阻挡|排针靠近操作区
上方保留探头入口|排针挡住夹具
背贴件避开焊脚投影|本体侵入焊脚投影
工具回转不受限|插座挤入工具区
桥臂与端子顺序一致|相序导致跨区飞线
驱动与源极返回相邻|源极返回绕远
独立内侧采样焊盘|取样含大电流铜压降
局部储能靠近半桥|仅在远端供电
模拟采样绕开开关铜|中路穿过噪声区
关注最远一路|控制器偏向一相
先到钳位点再到芯片|长支路叠加长泄放路径
线束与跳帽分开|线束覆盖跳帽
测点旁有独立地触点|长接地附件增加环路
按焊盘顺序扇出|飞线交叉，需重选朝向
并联端接紧靠接收端|端接支路回折
支撑覆盖阵列受力区|阵列中心悬空
输出侧宽而直接|颈缩并绕行
传感区靠通风侧|铜面把热量带到感测区
感温头贴近电芯|感温头偏向热源
保留出光窗口|排线遮挡光路
散热铜面连通|槽口限制热扩散
预留返修操作空间|高件挡住工具
按示例返回 VSS_PA|绕开专用脚接地
匹配元件沿馈线展开|串联路径回折
支路贴近连接点|并联支路过长
振荡支路短而独立|邻层时钟穿过回路
金属远离辐射端|电池投影覆盖天线
两侧各有直接出口|旋转后两组回绕
接收匹配就近并隔离|接收走远，发射路径贴近
按指定区域处理内层|开窗与目标区域错位
两侧焊盘过渡一致|负线绕行，局部不对称
信号孔旁有独立地孔|同网地孔远离换层点
顺着连续参考面走|直接跨越开窗
两路分开并核实隔离地|长距离相邻需查耦合
天线悬出，馈点临板边|主板延伸至天线下
线缆平直引出|弯折区与支架冲突
通道可连续通过|阻容挡住预定通道
引脚朝向通道|出线需绕过本体
同组阻容对齐|高低错落，复核装配
接口与内存通道兼顾|接口引出路径被拉长
输入与输出分区|输出贴着输入折回
支路与地端都短|支路与返回都长
就近服务负载端|电容留在磁珠源端
直通与测试路径可比|测试支路额外转折
绕组与端口次序一致|入口交叉需查绕组极性
同一装夹条件比较|器件位置与路径同时变化""".splitlines()
def create(n,title,note):
 s='<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="346" viewBox="0 0 1040 346" font-family="Microsoft YaHei,Noto Sans CJK SC,sans-serif"><title>'+escape(title)+'</title><desc>'+escape(note)+'</desc>'
 for i,label in enumerate(caps[n-67].split('|')):
  color=['#087a68','#ae492c'][i]
  s+=f'<g transform="translate({520*i+20} 0)"><text x="0" y="31" font-size="18" font-weight="bold" fill="{color}">'+['A   /   优先评估','B   /   风险复核'][i]+f'</text><text x="480" y="30" font-size="14" fill="#617787" text-anchor="end">H08    ·    {n:03}</text><g transform="translate(0 47)">'+panel(n,i)+f'</g><text x="240" y="322" font-size="19" fill="#183449" font-weight="bold" text-anchor="middle">{label}</text></g>'
 return s+'</svg>'
if __name__=='__main__':
 assert len(caps)==60
 root=Path(__file__).resolve().parent/'atlas-source/pinweave-placement/references/gallery'
 for i in range(67,127):
  f=root/f'p{i}.svg'
  old=ET.parse(f).getroot()
  f.write_bytes(create(i,old.findtext('{*}title'),old.findtext('{*}desc')).encode())

