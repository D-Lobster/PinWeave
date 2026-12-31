// EasyEDA Pro invoke body. Standalone use is read-only and returns a pin census.
const opts = typeof captureOptions === 'undefined' ? {} : captureOptions;
const doc = () => eda.dmt_SelectControl.getCurrentDocumentInfo();
const page = await doc();
if (!page?.uuid || !page.parentProjectUuid || !page.tabId) throw Error('No active page');
const project = page.parentProjectUuid;
const board = (await eda.dmt_Board.getCurrentBoardInfo())?.uuid;
const guard = async () => {
  const d = await doc();
  if (d?.uuid !== page.uuid || d.tabId !== page.tabId || d.parentProjectUuid !== project)
    throw Error('Page changed');
  if ((await eda.dmt_Project.getCurrentProjectInfo())?.uuid !== project ||
      !board || (await eda.dmt_Board.getCurrentBoardInfo())?.uuid !== board)
    throw Error('Project or board changed');
};
const stable = async () => {
  await guard();
  if ((await eda.sch_Document.waitForAllDocsConsistent())?.ok !== true)
    throw Error('Document not ready');
  await guard();
};
const source = async () => {
  const raw = await eda.sys_FileManager.getDocumentSource();
  const match = raw?.match(/^(\{[^\n]+?\})\|\|(\{[^\n]+\})\|(\r?\n)/);
  if (!match || JSON.parse(match[1]).type !== 'DOCHEAD') throw Error('Missing DOCHEAD');
  const header = JSON.parse(match[2]);
  if (header.docType !== 'SCH_PAGE' || header.uuid !== page.uuid) throw Error('Wrong source page');
  for (const k of ['client','updateTime','version']) delete header[k];
  return {raw, key:match[1]+'||'+JSON.stringify(header)+'|'+match[3]+raw.slice(match[0].length)};
};
const byId = (a,b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
const xy = p => ({id:p.getState_PrimitiveId(),x:p.getState_X(),y:p.getState_Y()});
const census = async () => {
  const parts = [];
  for (const c of await eda.sch_PrimitiveComponent.getAll('part',false)) {
    const id = c.getState_PrimitiveId();
    const ps = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
    if (!id || !Array.isArray(ps)) throw Error('Invalid component');
    const pins = ps.map(p => {
      if (typeof p.noConnected !== 'boolean' || !Number.isFinite(p.x) || !Number.isFinite(p.y) ||
          typeof p.pinNumber !== 'string' || !p.pinNumber.trim()) throw Error('Invalid pin or NC on '+id);
      return {number:p.pinNumber,name:p.pinName,x:p.x,y:p.y,nc:p.noConnected};
    }).sort((a,b) => a.number.localeCompare(b.number));
    parts.push({...xy(c),ref:c.getState_Designator(),value:c.getState_Name(),pins});
    await guard();
  }
  return parts.sort(byId);
};
const encode = async f => {
  if (!f?.size) throw Error('Empty native export');
  const bytes = new Uint8Array(await f.arrayBuffer());
  let raw = '';
  for (let i=0;i<bytes.length;i+=24576)
    raw += String.fromCharCode(...bytes.subarray(i,i+24576));
  return btoa(raw);
};
await stable();
const initial = await source();
const parts = await census();
const result = {project,board,page:page.uuid,tab:page.tabId,parts};
if (opts.full) {
  const md = eda.sch_ManufactureData;
  const wires = await eda.sch_PrimitiveWire.getAll();
  result.wires = wires.map(w => ({id:w.getState_PrimitiveId(),net:w.getState_Net(),line:w.getState_Line()})).sort(byId);
  result.texts = (await eda.sch_PrimitiveText.getAll()).map(t => ({...xy(t),text:t.getState_Content()})).sort(byId);
  result.attributes = [];
  for (const parent of [...parts,...result.wires]) {
    for (const a of await eda.sch_PrimitiveAttribute.getAll(parent.id)) {
      if (a.getState_KeyVisible() || a.getState_ValueVisible())
        result.attributes.push({...xy(a),parent:parent.id,key:a.getState_Key(),value:a.getState_Value()});
    }
  }
  result.attributes.sort(byId);
  await guard();
  result.enetText = await (await md.getNetlistFile('board','JLCEDA')).text();
  result.png = await encode(await md.getPngFile('page',{width:opts.width}));
  if (result.png.startsWith('UEsD')) {
    const pages = (await eda.dmt_Board.getCurrentBoardInfo())?.schematic?.page;
    const matches = pages?.filter(p => p.uuid === page.uuid);
    if (matches?.length !== 1 || !matches[0].name) throw Error('Ambiguous image page');
    result.pageImage = {index:pages.indexOf(matches[0])+1, name:matches[0].name};
  }
  if (opts.drc) {
    await guard();
    result.drc = await eda.sch_Drc.check(true,false,true);
    if (!Array.isArray(result.drc)) throw Error('Missing native DRC report');
  }
  if (opts.region) {
    const sch = await eda.dmt_Schematic.getCurrentSchematicInfo();
    const item = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    if (item.uuid !== page.uuid || item.parentSchematicUuid !== sch.uuid) throw Error('Wrong region target');
    const r = await eda.sch_Document.renderRegion({projectId:project,schematicName:sch.name,
      pageName:item.name,region:opts.region,width:opts.width,format:'png'});
    if (!r.ok) throw Error('Native region export failed');
    result.detail = await encode(r.value);
  }
  if (opts.backup)
    result.backup = await encode(await eda.sys_FileManager.getProjectFile('backup',undefined,'epro2'));
}
await stable();
if (JSON.stringify(parts) !== JSON.stringify(await census()) || (await source()).key !== initial.key)
  throw Error('Page content changed during capture');
await guard();
// An absent lock property is unknown, not an assertion that the part is unlocked.
const byPart = new Map(parts.map(p=>[p.id,p]));
for (const row of initial.raw.split(/\r?\n/)) {
  const split = row.indexOf('||');
  if (split < 0) continue;
  const h = JSON.parse(row.slice(0,split));
  if (h.type !== 'COMPONENT' || !byPart.has(h.id)) continue;
  const b = JSON.parse(row.slice(split+2).replace(/\|$/,''));
  const flag = b.locked ?? b.isLocked ?? h.locked;
  if (typeof flag === 'boolean') byPart.get(h.id).locked = flag;
}
if (opts.full) result.source = initial.raw;
if (opts.key) result.key = initial.key;
return result;
