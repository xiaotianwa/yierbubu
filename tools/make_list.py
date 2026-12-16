from pathlib import Path
import sys,re,html,collections,subprocess,shutil
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Border,Side,Alignment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.page import PageMargins
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.workbook.properties import CalcProperties
import markdown
from pypdf import PdfReader
docs=Path('docs').resolve()
work=Path('work').resolve()
work.mkdir(exist_ok=True)
base=docs/'DESIGN-BLUEPRINT-YIER-BUBU.md'
rows=[]
bears={'yier':'一二','bubu':'布布'}
# 每一行给出动作名、标题、首批关键帧和每张图的画面。
solo=[
('idle','待机',1,['正面站立，双眼睁开，双手自然下垂。它是全套站姿的对齐基准。','轻轻吸气，肩膀略上提，脚底原位，眼睛睁开。','正面半眨眼，头与第 01 张完全对齐。','完全闭眼，眼睛变短弧。其他部位与第 01 张一致。']),
('happy','摸头开心',2,['抬眼察觉，手臂微抬。','弯眼笑，双手抬到脸颊旁，保留腮红。','放下手，眼睛重新张开，仍带笑意。']),
('picked_up','被提起',1,['正面悬空，两臂张开，脚离地约 22 像素，小圆嘴。','轻轻收腿，脚再抬高约 8 像素，保持头部位置。']),
('landing','落地',1,['脚掌着地、轻屈膝，头顶比站姿低约 20 像素。','站起稳定，手臂微张，准备接回待机。']),
('working','专注',1,['坐在低矮薄荷色小电脑后，爪子搭住键盘。保留领口、眼睛和脸颊。','画面左爪轻敲，右爪略抬，电脑位置完全固定。','画面右爪轻敲，左爪略抬，电脑与第 01 张对齐。']),
('resting','歇一会',0,['坐好放松，睁眼，双手搁在腿边，不带电脑。','坐姿松肩，略微呼气，双眼仍睁开。']),
('sleep','睡眠',0,['闭眼坐卧，手放腹部，耳朵自然，身体接触基线。','闭眼轻吸气，腹部与头部稍微抬高。','呼气放松，头轻轻低下，姿势可接回第 01 张。']),
('wave','打招呼',0,['看向用户，抬起画面右侧的手。','轻摆手臂向外挥，微笑。','挥回脸侧后收手，准备回到待机。']),
('celebrate','单熊庆祝',0,['双手收到胸前，屈膝蓄力。','双手上举，弯眼笑，脚尖略抬。无文字或彩屑。','双脚放平，满足地收手。'])
]
for key,title,first,poses in solo:
    for i,desc in enumerate(poses,1):
        for bear,who in bears.items():
            rows.append(('A' if first==i else 'B',who,title,f'{i:02d}/{len(poses):02d}',f'assets/{bear}/{key}/{i:02d}.png','512 × 512',desc))
pairs=[
('highfive','E1 击掌',[('0.6','两熊站立相望，两手分开。身体位置贴合各自站姿。'),('0.6','略向内转，各自举起内侧手掌。两掌还差一小段。'),('0.8','两掌相接于约 (512, 320)，弯眼笑。注意手掌前后轮廓。'),('1.0','收掌后各自站稳，面向用户微笑。两手分开，接回站姿。')]),
('hold','E2 牵手',[('0.8','站定，互相看一眼，内侧手臂自然垂下，身体分离。'),('0.7','各自向中线伸出内侧小手，尚未碰到。'),('1.6','两手在约 (512, 386) 相牵，肩部轻晃，双脚仍在原位。'),('0.9','相视微笑，手分开，回到待机站位。')]),
('goodnight','E3 晚安',[('1.0','双熊并坐，各自揉眼或打盹。身体分开，衔接歇一会坐姿。'),('1.0','坐姿向内倾斜，头快靠在一起，眼睛半闭。'),('2.0','两侧脸颊在 x=512 附近轻贴，闭眼。头部外轮廓仍可区分。'),('1.0','慢慢坐正，轻轻道别。两熊分开，主角将独自闭眼入睡。')])
]
for action,name,poses in pairs:
    for i,(duration,desc) in enumerate(poses,1):
        rows.append(('C','双熊合绘',name,f'{i:02d}/04',f'assets/pair/{action}/{i:02d}.png','1024 × 512',desc+' 约 '+duration+' 秒。'))

extra=[
('walk_left','向左走',['左向侧立，近侧脚触地，远侧脚向后。','重心降低，近侧脚承重，另一脚离地。','远侧脚从身下经过，手臂摆回。','远侧脚向前落地，近侧脚在后。','远侧脚承重，近侧脚离地，身体微沉。','近侧脚从身下向前，与第 01 张衔接。']),
('walk_right','向右走',['右向侧立，近侧脚触地，远侧脚向后。','重心降低，近侧脚承重，另一脚离地。','远侧脚从身下经过，手臂摆回。','远侧脚向前落地，近侧脚在后。','远侧脚承重，近侧脚离地，身体微沉。','近侧脚从身下向前，与第 01 张衔接。']),
('back','背面',['正背面站姿，尾巴、耳背清楚，领口符合各自造型。']),
('drink','喝水',['两手捧小杯，杯身无字。','把杯子端到嘴边。','眯眼小口喝水。','放下小杯，露出满足表情。']),
('stretch','伸展',['小手收到胸前，准备伸展。','双手向上伸，脚跟轻抬。','呼气放松并放下手。']),
('yawn','打哈欠',['眼皮微垂，小手靠近嘴巴。','眼睛闭上，小圆嘴打哈欠。'])]
for action,name,poses in extra:
    for i,desc in enumerate(poses,1):
        for bear,who in bears.items():
            rows.append(('D',who,name,f'{i:02d}/{len(poses):02d}',f'assets/{bear}/{action}/{i:02d}.png','512 × 512',desc))
for bear,who in bears.items():
    rows.append(('D',who,'托盘头像','01/01',f'assets/ui/{bear}-tray.png','256 × 256','可选。大头正面，留 16 像素边距，缩到 16 像素检验轮廓。可直接复用待机头像。'))
rows.sort(key=lambda x:x[0])
counts=collections.Counter(r[0] for r in rows)
assert counts=={'A':10,'B':40,'C':12,'D':46} and len(set(r[4] for r in rows))==108
assert all(sum(r[0] in 'AB' and r[1]==who for r in rows)==25 for who in bears.values())
wb=Workbook()
wb.calculation=CalcProperties(calcMode='auto',fullCalcOnLoad=True)
info=wb.active
info.title='从这里开始'
ws=wb.create_sheet('逐图清单')
rules=wb.create_sheet('画法与彩蛋')
dark='283B39'
green='226D61'
brick='984E33'
mist='EFF6F3'
cream='FFFAF4'
ink='283B39'
muted='45645E'
paper='FFFFFF'
fills={'A':'CEEEE0','B':'DCEAF8','C':'FFE1C9','D':'ECE8F3'}
colors={'A':'175245','B':'265984','C':'904324','D':'62527A'}
def bg(c):return PatternFill('solid',fgColor=c)
def put(sheet,r,k,value,shade=paper,fg=ink,size=11,bold=False,center=False):
    c=sheet.cell(r,k,value)
    c.font=Font(name='Microsoft YaHei',size=size,bold=bold,color=fg)
    c.alignment=Alignment(vertical='center',horizontal='center' if center else 'left',wrap_text=True,indent=0 if center else 1)
    c.fill=bg(shade)
    c.border=Border(bottom=Side(style='hair',color='D9E3DF'))
    return c
def band(sheet,r,label,start=1,end=6,height=29,shade=dark,fg=paper,size=12,bold=True):
    sheet.merge_cells(start_row=r,end_row=r,start_column=start,end_column=end)
    put(sheet,r,start,label,shade,fg,size,bold)
    sheet.row_dimensions[r].height=height
def setup(sheet,sizes,land=False):
    for i,w in enumerate(sizes,1):sheet.column_dimensions[col(i)].width=w
    sheet.sheet_view.showGridLines=False
    sheet.sheet_view.zoomScale=85 if land else 95
    sheet.sheet_properties.pageSetUpPr=PageSetupProperties(fitToPage=True)
    sheet.page_setup.orientation='landscape' if land else 'portrait'
    sheet.page_setup.paperSize=sheet.PAPERSIZE_A3 if land else sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth=1
    sheet.page_setup.fitToHeight=0 if land else 1
    sheet.page_margins=PageMargins(left=.3,right=.3,top=.45,bottom=.5,header=.2,footer=.2)
    sheet.oddFooter.center.text='一二与布布    /    &P'
    sheet.sheet_properties.tabColor=green if not land else 'D88B5B'
setup(ws,[8,12,14,15,11,39,16,53,14,23],True)
band(ws,1,'一二与布布    /    逐图交付清单                                      62 张首版图     +     46 张按需扩展',end=10,height=40,size=16)
band(ws,2,'先筛 A 批。每行一张透明 PNG，按相对路径放置。米色区域可以填交付状态与修改备注。相同路径只交一次。',end=10,height=29,shade=mist,fg=green,size=11)
for i,t in enumerate(['编号','批次','角色','动作','帧序','项目相对路径','像素尺寸','这一张要画什么','交付状态','修改备注'],1):put(ws,3,i,t,green,paper,10,True,True)
ws.row_dimensions[3].height=31
idx=collections.Counter()
batch={'A':'起步','B':'补帧','C':'彩蛋','D':'可选'}
for r,(b,who,name,frame,path,dims,desc) in enumerate(rows,4):
    idx[b]+=1
    bandcolor=paper if r%2==0 else 'F4F8F7'
    vals=[f'{b}{idx[b]:02d}',b+' '+batch[b],who,name,frame,path,dims,desc,'待准备' if b!='D' else '暂缓',None]
    for i,v in enumerate(vals,1):
        put(ws,r,i,v,fills[b] if i<3 else ('FFF5E7' if i>=9 else bandcolor),colors[b] if i<3 else (green if i==9 else ink),10 if i in (5,6,7,8) else 11,i<3,i in (1,2,3,4,5,7,9))
    ws.row_dimensions[r].height=47
ws.freeze_panes='D4'
ws.auto_filter.ref='A3:J111'
ws.print_title_rows='1:3'
ws.print_area='A1:J111'
dv=DataValidation(type='list',formula1='"待准备,制作中,已交付,需修改,已验收,暂缓"',allow_blank=False)
dv.error='请从下拉列表选择交付状态'
dv.showErrorMessage=True
ws.add_data_validation(dv)
dv.add('I4:I111')
for n,c in [('已验收','B6E8D2'),('已交付','DCEAF8'),('需修改','FFCFC4'),('制作中','FFE0A9'),('暂缓','E9E6F0')]:
    ws.conditional_formatting.add('I4:I111',FormulaRule(formula=[f'$I4="{n}"'],fill=bg(c)))

setup(info,[16,15,14,14,14,29])
band(info,1,'一二与布布    /    图片交付清单',height=46,size=18)
band(info,2,'设计书第 2 版     ·     默认一二，可换布布。只有触发彩蛋时双熊同框。',height=34,shade=mist,fg=green)
band(info,3,'01    进度总览      已验收数根据「逐图清单」的交付状态自动计算',height=32,shade=green)
for j,v in enumerate(['批次','一二','布布','双熊合绘','计划张数','已验收张数'],1):put(info,4,j,v,'E6EFEB',green,11,True,True)
info.row_dimensions[4].height=30
def countf(b,who='',ok=False):
    s='COUNTIFS(逐图清单!$B$4:$B$111,"'+b+'*"'
    if who:s+=',逐图清单!$C$4:$C$111,"'+who+'"'
    if ok:s+=',逐图清单!$I$4:$I$111,"已验收"'
    return '='+s+')'
for r,b in enumerate(batch,5):
    vals=[b+' '+batch[b],*[countf(b,w) for w in ['一二','布布','双熊合绘']],f'=SUM(B{r}:D{r})',countf(b,ok=True)]
    for j,v in enumerate(vals,1):put(info,r,j,v,fills[b] if j==1 else (cream if r%2 else paper),colors[b],11,True,True)
    info.row_dimensions[r].height=31
for r,title,end in [(9,'首版合计',7),(10,'含可选合计',8)]:
    for j in range(1,7):put(info,r,j,title if j==1 else f'=SUM({col(j)}5:{col(j)}{end})',green if r==9 else mist,paper if r==9 else ink,11,True,True)
    info.row_dimensions[r].height=30
band(info,11,'02    制作顺序',shade=green)
for r,(k,t) in enumerate([
('第一批 · 10 张','从两张正面待机定造型，再画开心第 02 帧、提起第 01 帧、落地第 01 帧和专注第 01 帧。每熊各五张。此批用于静态接入联调，不代表完整动画。'),
('第二批 · 40 张','为两只熊各补 20 张。第一批已包含在动画中，补帧时保留原文件名。'),
('第三批 · 12 张','每张同时画一二和布布。先画击掌，再画牵手和晚安。每组四张可独立验收。'),
('可选 · 46 张','左右行走各六帧，背面一帧，喝水四帧，伸展三帧，哈欠两帧。每熊另有一张可选托盘头像。'),
('如何登记','打开「逐图清单」，按批次筛选，在 I 列下拉选择状态，在 J 列补修改意见。按目录交付，保留原文件名和透明通道。'),
('怎样验收','先看深浅壁纸下轮廓，再检查连续帧脚底与道具是否跳动。通过后将状态改为「已验收」。旧预览图不计入进度。'),
('文件根目录','路径相对于项目根目录。可直接提交完整的 assets 文件夹。具体画法与彩蛋触发见第三张工作表。')
],12):
    band(info,r,k,1,2,51,mist,green,11)
    band(info,r,t,3,6,51,paper,ink,10,False)
info.print_area='A1:F18'
setup(rules,[16,12,20,20,18,20])
band(rules,1,'绘制规范    /    双熊来访分镜',height=45,size=17)
band(rules,2,'统一交付透明 PNG     ·     一帧一个文件     ·     左上角坐标为 (0, 0)',shade=mist,fg=green)
for i,(key,val) in enumerate([
('一二','白色身体完整不透明，实心深棕耳朵、粉色圆腮、小领结、深色脚尖。'),
('布布','奶茶棕身体，深色内耳，杏黄圆腮，脚尖与身体同色。无领结。'),
('共同特征','圆方大头约占全高 62%～67%，小 W 嘴和点眼，四肢短，深棕圆润轮廓。眼睛、耳朵和腮红不要随帧变色。'),
('单熊画布','512 × 512。脚底中心 (256, 464)，站立耳尖约 y=64。坐卧不拉长，提起只改角色落点，画布不裁切。'),
('双熊画布','1024 × 512。一二左 (352, 464)，布布右 (672, 464)。接触中线 x=512。两种主角复用，不另画换位版。'),
('导出规范','sRGB、RGBA、透明 PNG，四周建议至少留 24 像素。保留道具，去掉背景、阴影、画面文字、界面和水印。'),
('复用','气泡、倒计时、菜单、地面阴影、彩蛋进出场由程序完成。站姿可复用作头像。不需要独立特效图和不同倍率副本。'),
('E1 · 击掌','当天首次自然完成至少 25 分钟专注。相望 → 抬手 → 击掌 → 收手。约 3 秒，接触中心 (512, 320)。'),
('E2 · 牵手','清醒待机时 8 秒内轻抚 3 次，间隔至少 1 秒。靠近 → 伸手 → 牵住 → 松手。约 4 秒，接触中心 (512, 386)。'),
('E3 · 晚安','21:30 至当天结束首次手动睡觉。陪坐 → 挪近 → 相靠 → 坐正。约 5 秒，主角最后独自睡着。'),
('共同规则','每种每天最多 1 次，每日合计至多 2 次，间隔至少 60 分钟。首尾身体分开，交换主角只改变哪一只来访。'),
('可选头像','若另画托盘头像，交 256 × 256 PNG。留约 16 像素边距，缩到 16 × 16 仍能辨认。无需额外交 ICO。')
],3):
    band(rules,i,key,1,2,54,'FCE4D1' if 10<=i<=12 else mist,brick if 10<=i<=12 else green,11)
    band(rules,i,val,3,6,54,paper,ink,10,False)
rules.print_area='A1:F14'
target=docs/'图片交付清单.xlsx'
wb.save(target)
check=load_workbook(target)
assert len(check.worksheets)==3 and len(check.worksheets[1].data_validations.dataValidation)==1
print('Checked',dict(counts),'total',len(rows))

import zipfile
cache={'B5':5,'C5':5,'D5':0,'E5':10,'B6':20,'C6':20,'D6':0,'E6':40,'B7':0,'C7':0,'D7':12,'E7':12,'B8':23,'C8':23,'D8':0,'E8':46,'B9':25,'C9':25,'D9':12,'E9':62,'B10':48,'C10':48,'D10':12,'E10':108,**{f'F{i}':0 for i in range(5,11)}}
with zipfile.ZipFile(target) as zin,zipfile.ZipFile(work/'cached.xlsx','w',zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        content=zin.read(item)
        if item.filename=='xl/worksheets/sheet1.xml':
            sheet=content.decode().replace('<v />','<v></v>')
            def cached(m):
                return m[1]+str(cache[m[2]])+'</v>'
            sheet,num=re.subn(r'(<c r="([B-F]\d+)"[^>]*><f>[^<]*</f><v>)</v>',cached,sheet)
            assert num==len(cache),(num,len(cache))
            content=sheet.encode()
        zout.writestr(item,content)
shutil.copyfile(work/'cached.xlsx',target)
assert load_workbook(target,data_only=True).worksheets[0]['E9'].value==62
checks=['# 图片交付清单 · 逐张核对版','','首版共 62 张。默认一二，布布可切换。仅彩蛋合绘同框。原文件按下列相对路径交付。第一批的文件直接沿用，后续补帧不重画。A 批 10 张用于静态素材接入和角色切换联调，不代表完整动画。每组单熊动画在 B 批帧数齐全后启用；彩蛋须等对应四张合绘齐全并验收后启用。D 批为可选扩展。','',
'单熊 512 × 512，脚底中心 (256, 464)。双熊合绘 1024 × 512，一二在左 (352, 464)，布布在右 (672, 464)。可选托盘头像 256 × 256。透明 sRGB RGBA PNG，每张一帧，画面不裁切，不带阴影、界面文字或背景。','']
idx.clear()
for b,who,name,frame,path,dims,desc in rows:
    if not idx[b]:
        checks.extend([f'## {b}　{batch[b]} · {counts[b]} 张',''])
    idx[b]+=1
    checks.append(f'- [ ] {b}{idx[b]:02d}　{who} · {name} {frame}　`{path}`　{desc}')
(docs/'图片交付清单.md').write_text('\n'.join(checks)+'\n',encoding='utf-8')
