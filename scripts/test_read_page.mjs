import fs from 'node:fs';
import assert from 'node:assert/strict';
const script = name => fs.readFileSync(new URL('../skills/pinweave-easyeda/scripts/'+name,import.meta.url),'utf8');
const Async = Object.getPrototypeOf(async function () {}).constructor;
const read = new Async('eda','captureOptions',script('read_page.js'));
const write = new Async('eda','request','readPage',script('apply.js'));

function mock(fault='') {
  let checks=0, reads=0, scans=0;
  const part = {getState_PrimitiveId:()=>'dev',getState_Designator:()=>'U1',
    getState_X:()=>15,getState_Y:()=>10,getState_Name:()=>'Demo'};
  return {
    dmt_SelectControl:{getCurrentDocumentInfo:async()=>({
      uuid:(++checks>1 && fault==='page')?'p2':'p1', parentProjectUuid:'project', tabId:'tab'
    })},
    dmt_Project:{getCurrentProjectInfo:async()=>({uuid:'project'})},
    dmt_Board:{getCurrentBoardInfo:async()=>({uuid:checks>2 && fault==='board'?'other':'b'})},
    sch_Document:{waitForAllDocsConsistent:async()=>({ok:fault!=='wait'})},
    sys_FileManager:{getDocumentSource:async()=>{
      const header={docType:'SCH_PAGE',uuid:'p1',version:++reads,updateTime:reads,client:String(reads),
                    editVersion:fault==='header'?reads:4};
      const body={locked:true,x:fault==='same-page'?reads:1};
      return '{"type":"DOCHEAD"}||'+JSON.stringify(header)+'|\n'+
             '{"type":"COMPONENT","id":"dev"}||'+JSON.stringify(body)+'|\n';
    }},
    sch_PrimitiveComponent:{
      getAll:async()=>[part],
      getAllPinsByPrimitiveId:async()=>[{pinNumber:'01',pinName:'NC',x:20,y:10,
        noConnected:fault==='nc'?undefined:!(++scans>1 && fault==='pins')}]
    }
  };
}
const base=await read(mock(),{key:true});
assert.equal(base.parts[0].pins[0].number,'01');
assert.equal(base.parts[0].pins[0].nc,true);
assert.equal(base.parts[0].locked,true);
for (const [fault,re] of [['page',/Page changed/],['wait',/Document not ready/],['board',/board changed/],
  ['same-page',/content changed/],['pins',/content changed/],['nc',/Invalid pin/],['header',/content changed/]])
  await assert.rejects(read(mock(fault)),re);

let calls=0, closed=0;
const eda=mock();
eda.sch_PrimitiveText={modify:async(id)=>{calls++; return {getState_PrimitiveId:()=>id};}};
eda.sch_Document.save=async()=>false;
eda.dmt_EditorControl={closeDocument:async()=>{closed++;return true;}};
const plan=[{op:'move',id:'a',kind:'text',x:10,y:20}];
const refresh=opts=>read(eda,opts);
await assert.rejects(write(eda,{base:{...base,key:'stale'},plan},refresh),/Stale/);
assert.equal(calls,0);
const result=await write(eda,{base,plan},refresh);
assert.deepEqual(result.done,['a']);
assert.equal(calls,1);
await assert.rejects(write(eda,{base,save:true},refresh),/Save unconfirmed/);
assert.equal(closed,0);

const capture=mock();
const empty={getAll:async()=>[]};
capture.sch_PrimitiveWire=capture.sch_PrimitiveText=capture.sch_PrimitiveAttribute=empty;
capture.sch_ManufactureData={
  getNetlistFile:async()=>new Blob(['{}']),
  getPngFile:async()=>new Blob([new Uint8Array([80,75,3,4])])
};
capture.dmt_Board.getCurrentBoardInfo=async()=>({uuid:base.board,schematic:{
  page:[{uuid:'other'},{uuid:'p1',name:'测量'}]}});
const image=await read(capture,{full:true});
assert.deepEqual(image.pageImage,{index:2,name:'测量'});
assert.equal('drc' in image,false);
capture.sch_Drc={check:async()=>[{rule:'SAMPLE'}]};
assert.deepEqual((await read(capture,{full:true,drc:true})).drc,[{rule:'SAMPLE'}]);
capture.sch_Drc.check=async()=>false;
await assert.rejects(read(capture,{full:true,drc:true}),/Missing native DRC/);
