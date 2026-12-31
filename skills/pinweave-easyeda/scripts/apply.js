// Composed by editor.py. Only prevalidated operations on the reviewed page.
const {base,plan,save} = request;
const check = async () => {
  const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (doc?.uuid !== base.page || doc.parentProjectUuid !== base.project ||
      doc.tabId !== base.tab || (await eda.dmt_Board.getCurrentBoardInfo())?.uuid !== base.board)
    throw Error('Page changed before operation');
};
const compare = async () => {
  await check();
  const live = await readPage({key:true});
  if (live.key !== base.key || JSON.stringify(live.parts) !== JSON.stringify(base.parts))
    throw Error('Stale baseline: read the page again');
  await check();
};
await compare();
const done = [];
if (save) {
  if (await eda.sch_Document.save() !== true) throw Error('Save unconfirmed');
  await compare();
  const editor = eda.dmt_EditorControl;
  if (await editor.closeDocument(base.tab) !== true) throw Error('Close unconfirmed');
  const tab = await editor.openDocument(base.page);
  if (!tab) throw Error('Reopen unconfirmed');
  await editor.activateDocument(tab);
  if (await editor.waitForDocumentReady(tab,15000) !== true) throw Error('Reopen timeout');
} else {
  for (const op of plan) {
    await check();
    let result;
    if (op.op === 'wire') {
      result = op.id ? await eda.sch_PrimitiveWire.modify(op.id,{line:op.line}) :
        await eda.sch_PrimitiveWire.create(op.line,op.net);
    } else if (op.op === 'text') {
      result = await eda.sch_PrimitiveText.create(op.x,op.y,op.text,0,null,null,op.size);
    } else if (op.op === 'place') {
      result = await eda.sch_PrimitiveComponent.create({libraryUuid:op.libraryUuid,uuid:op.uuid},
        op.x,op.y,op.subPartName,op.rotation);
    } else if (op.op === 'move') {
      const api = {part:eda.sch_PrimitiveComponent,text:eda.sch_PrimitiveText,
        attribute:eda.sch_PrimitiveAttribute}[op.kind];
      result = await api.modify(op.id,{x:op.x,y:op.y});
    } else throw Error('Unsupported operation');
    const id = result?.getState_PrimitiveId();
    if (!id || (op.id && op.id !== id)) throw Error('Unconfirmed operation '+done.length);
    done.push(id);
  }
}
// Editing can leave deferred net labels. Materialize them before collecting evidence.
if (!save && plan.some(op => op.op === 'wire' || op.op === 'place')) {
  await check();
  if ((await eda.sch_Document.waitForAllDocsConsistent())?.ok !== true) throw Error('Pending changes');
  await eda.sch_ManufactureData.getNetlistFile('settle','JLCEDA');
  await check();
}
const after = await readPage(request.options);
if (after.page !== base.page || after.project !== base.project || after.board !== base.board)
  throw Error('Capture target changed');
return {after,done};
