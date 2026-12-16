"""Build a portable Power BI project from the redacted table."""
from clean import ROOT
from pathlib import Path
import json, base64, zlib, csv, io

folder = ROOT/'dashboard'/'Banking'
report = folder/'churn.Report'
model = folder/'churn.SemanticModel'


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf8')


save(folder/'churn.pbip', dict(version='1.0', artifacts=[dict(report=dict(path='churn.Report'))],
                              settings=dict(enableAutoRecovery=True)))
save(report/'definition.pbir', dict(version='4.0', datasetReference=dict(byPath=dict(path='../churn.SemanticModel'))))
save(model/'definition.pbism', dict(version='1.0', settings={}))
rows = list(csv.reader(io.StringIO((ROOT/'data/processed/customers.csv').read_text())))
cols = rows.pop(0)
payload = base64.b64encode(zlib.compress(json.dumps(rows).encode())[2:-4]).decode()
types = {c: ('type text' if c in ['Activity','Geography'] else 'Int64.Type') for c in cols}
expr = 'let Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("'+payload+'", BinaryEncoding.Base64), Compression.Deflate)), {' + ','.join('"'+c+'"' for c in cols) + '}), Typed = Table.TransformColumnTypes(Source, {' + ','.join('{"'+c+'", '+types[c]+'}' for c in cols)+'}) in Typed'
measures = {
    'Customers': ('DISTINCTCOUNT(Customers[CustomerKey])', '#,0'),
    'Departures': ('SUM(Customers[Exited])', '#,0'),
    'Retained': ('[Customers] - [Departures]', '#,0'),
    'Churn': ('DIVIDE([Departures], [Customers])', '0.00%'),
    'Gap pp': ('VAR I = CALCULATE([Churn], Customers[Activity] = "Inactive") VAR A = CALCULATE([Churn], Customers[Activity] = "Active") RETURN IF(NOT ISBLANK(I) && NOT ISBLANK(A), 100 * (I - A))', '0.00'),
    'Contribution': ('DIVIDE([Departures], CALCULATE([Departures], ALLSELECTED(Customers)))','0.00%'),
    'Sample size': ('IF([Customers] > 0 && [Customers] < 30, "Kichik guruh")', ''),
    'Group profile': ('IF([Customers] > 0, FORMAT([Customers], "#,0") & "   /   " & FORMAT([Churn], "0.00%") & IF([Customers] < 30, "   Kichik guruh", ""))','')
}
(folder.parent/'measures.dax').write_text('DEFINE\n'+'\n'.join("    MEASURE 'Customers'["+k+'] = '+v[0] for k,v in measures.items())+'\nEVALUATE SUMMARIZECOLUMNS(Customers[NumOfProducts], Customers[Activity], "N", [Customers], "Left", [Departures], "Rate", [Churn])\n')
table = dict(name='Customers', columns=[dict(name=c, sourceColumn=c, dataType='string' if t=='type text' else 'int64', summarizeBy='none', isHidden=c in ['CustomerKey','Exited']) for c,t in types.items()],
             measures=[dict(name=k,expression=v,formatString=f) for k,(v,f) in measures.items()],
             partitions=[dict(name='Customers',mode='import',source=dict(type='m',expression=expr))])
save(model/'model.bim', dict(compatibilityLevel=1567,model=dict(culture='en-US',tables=[table], defaultPowerBIDataSourceVersion='powerBI_V3')))
literal = lambda s: dict(expr=dict(Literal=dict(Value=s)))
color = lambda c: dict(solid=dict(color=literal("'"+c+"'")))
pages = []


def visual(kind,x,y,w,h,title='',**roles):
    i = len(items)
    name = f'{len(pages)+1:04}{i+1:016}'
    pos = dict(x=x,y=y,width=w,height=h,z=i*1000,tabOrder=i*1000)
    obj = dict(visualType=kind,drillFilterOtherVisuals=True)
    if kind=='textbox':
        obj['objects'] = dict(general=[dict(properties=dict(paragraphs=[dict(textRuns=[dict(value=line,textStyle=dict(fontFamily='Segoe UI',fontSize='22pt' if y<50 else '15pt',fontWeight='bold' if y<50 else 'normal',color='#10365A'))]) for line in title.split('|')]))])
    else:
        projections, select = {}, []
        for role, fields in roles.items():
            projections[role] = []
            for field in fields.split(','):
                ref = 'Customers.'+field
                projections[role].append(dict(queryRef=ref))
                select.append({'Measure' if field in measures else 'Column':dict(Expression=dict(SourceRef=dict(Source='c')),Property=field),'Name':ref})
        obj.update(projections=projections,prototypeQuery=dict(Version=2,From=[dict(Name='c',Entity='Customers',Type=0)],Select=select))
        obj['vcObjects'] = dict(title=[dict(properties=dict(show=literal('true'),text=literal("'"+title+"'"),fontColor=color('#10365A'),fontSize=literal('12D')))],
                                border=[dict(properties=dict(show=literal('true'),color=color('#D6E3EC'),radius=literal('9D')))])
        if kind=='card':
            obj['objects']=dict(labels=[dict(properties=dict(fontSize=literal('28D'),color=color('#007F78'),labelDisplayUnits=literal('0D')))],categoryLabels=[dict(properties=dict(show=literal('false')))])
        if kind=='slicer':
            obj['objects']=dict(data=[dict(properties=dict(mode=literal("'Dropdown'")))],header=[dict(properties=dict(show=literal('false')))])
            obj['syncGroup']=dict(groupName=field,fieldChanges=True,filterChanges=True)
        if kind=='barChart':
            obj['objects']=dict(dataPoint=[dict(properties=dict(defaultColor=color('#008984')))],labels=[dict(properties=dict(show=literal('true')))])
    items.append(dict(**pos,config=json.dumps(dict(name=name,layouts=[dict(id=0,position=pos)],singleVisual=obj)),filters='[]'))


for page, title in enumerate(['Overview','Activity & products','Retention pilot']):
    items=[]
    visual('textbox',26,12,960,60,'BANK   /   0'+str(page+1)+'     '+title)
    for j,(field,label) in enumerate(zip(['Geography','Activity','NumOfProducts','Tenure'],['Region','Activity','Products','Years with bank'])):
        visual('slicer',32+306*j,80,292,90,label,Values=field)
    for j,k in enumerate(['Customers','Departures','Retained','Churn'] if not page else ['Customers','Departures','Churn','Gap pp']):
        visual('card',32+306*j,188,292,128,k if k!='Gap pp' else 'Inactive minus active (pp)',Values=k)
    if page==0:
        visual('barChart',32,338,584,350,'Churn by region (%)',Category='Geography',Y='Churn')
        visual('tableEx',634,338,608,350,'Regional totals',Values='Geography,Customers,Departures,Retained,Churn')
    elif page==1:
        visual('pivotTable',32,338,714,350,'Products by activity   /   customers and churn (%)',Rows='NumOfProducts',Columns='Activity',Values='Group profile')
        visual('barChart',764,338,478,350,'Churn by product count (%)',Category='NumOfProducts',Y='Churn')
    else:
        visual('tableEx',32,338,682,350,'Departures by segment   /   share of selected exits',Values='NumOfProducts,Activity,Customers,Departures,Contribution,Sample size')
        visual('textbox',732,340,510,360,'30 DAYS    /    Guided introduction||Target inactive single-product customers.|924 of 2,037 exits in the full extract.||Randomly invite half to a voluntary tour.|Keep usual service for the other half.||Goal   +5 pp in 30-day active share.|Review complaints before scaling.')
    pages.append(dict(name=f'ReportSection{page}',displayName=title,ordinal=page,width=1280,height=720,displayOption=1,filters='[]',visualContainers=items,config='{}'))

def schema(part, version='1.0.0'):
    return {'$schema':f'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/{part}/{version}/schema.json'}


base = report/'definition'
save(base/'version.json',{**schema('versionMetadata'),'version':'2.0.0'})
save(base/'report.json',{**schema('report','2.0.0'),'themeCollection':{'baseTheme':{'name':'CY24SU06','reportVersionAtImport':'5.55','type':'SharedResources'}},'resourcePackages':[{'name':'SharedResources','type':'SharedResources','items':[{'name':'CY24SU06','path':'BaseThemes/CY24SU06.json','type':'BaseTheme'}]}]})
save(base/'pages/pages.json',{**schema('pagesMetadata'),'pageOrder':[p['name'] for p in pages],'activePageName':pages[0]['name']})
for page in pages:
    dest=base/'pages'/page['name']
    save(dest/'page.json',{**schema('page','2.0.0'),'name':page['name'],'displayName':page['displayName'],'displayOption':'FitToPage','height':720,'width':1280})
    for item in page['visualContainers']:
        config=json.loads(item['config'])
        v=config['singleVisual']
        name=config['name']
        if 'prototypeQuery' in v:
            fields={}
            for val in v.pop('prototypeQuery')['Select']:
                ref=val.pop('Name')
                next(iter(val.values()))['Expression']['SourceRef']={'Entity':'Customers'}
                fields[ref]=val
            v['query']={'queryState':{role:{'projections':[dict(field=fields[p['queryRef']],queryRef=p['queryRef']) for p in refs]} for role,refs in v.pop('projections').items()}}
            v['visualContainerObjects']=v.pop('vcObjects')
        save(dest/'visuals'/name/'visual.json',{**schema('visualContainer','2.1.0'),'name':name,'position':config['layouts'][0]['position'],'visual':v})

    button = dict(visualType='actionButton',objects={
        'text':[dict(properties=dict(show=literal('true'),text=literal("'Clear filters'"),fontSize=literal('13D')))],
        'icon':[dict(properties=dict(show=literal('false')))]},
        visualContainerObjects={'visualLink':[dict(properties=dict(show=literal('true'),type=literal("'ClearAllSlicers'")))]})
    save(dest/'visuals/resetfilters/visual.json',{**schema('visualContainer','2.1.0'),'name':'resetfilters','position':dict(x=1030,y=15,width=210,height=50,z=20000,tabOrder=20000),'visual':button})

theme = Path('C:/Program Files/Microsoft Power BI Desktop/bin/WebView2Resources/minerva/SharedResources/BaseThemes/CY24SU06.json')
if theme.exists():
    target = report/'StaticResources/SharedResources/BaseThemes/CY24SU06.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(theme.read_bytes())

