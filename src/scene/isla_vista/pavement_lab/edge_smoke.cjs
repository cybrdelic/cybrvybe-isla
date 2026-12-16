// Offline functional test of tour navigation and all referenced files.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const root=path.resolve(__dirname,'../../../../renders/6570/growth/avenue',process.env.DP_MODEL || 'breaks')
const html=fs.readFileSync(path.join(root,'Del-Playa.html'),'utf8')
const items={}, all=[]
function make(tagName){
 const el={tagName,dataset:{},children:[],style:{setProperty(k,v){this[k]=v}},offsetTop:0,offsetLeft:0,
 append(x){this.children.push(x);this.firstChild=this.children[0];x.parent=this},
 setAttribute(k,v){this[k]=v},replaceChildren(){this.children=[]},
 remove(){this.parent.children=this.parent.children.filter(x=>x!==this)},
 querySelectorAll(){return this.children.slice()},querySelector(){return this.children.find(x=>x['aria-pressed'])}}
 all.push(el)
 return el
}
for(const [,id] of html.matchAll(/ id="(.*?)"/g))items[id]=make('div')
const doc={getElementById:id=>items[id],createElement:make,querySelectorAll:()=>all.filter(x=>x.dataset.key),addEventListener(k,fn){this[k]=fn}}
items.slider.value='50'
const ok=k=>assert(fs.statSync(path.join(root,k)).size>0,k)
for(const [,src] of html.matchAll(/ href="(.*?)"/g))ok(src)
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document:doc,innerWidth:1200})
const visited=new Set()
for(const [idx,len] of [12,8,20].entries()){
 items.nav.children[idx].onclick()
 assert.equal(items.list.children.length,len)
 assert.equal(items.rail.children.length,len)
 for(const b of items.list.children){
  b.onclick()
  ok(items.latest.src);visited.add(items.latest.src)
  assert.equal(items.latest.src,'after/'+b.dataset.key+'.jpg')
  if(idx===2){
   ok(items.base.src);assert(!items.base.hidden)
   items.slider.value=32;items.slider.oninput()
   assert.equal(items.scene.style['--cut'],'32%')
   items.compare.onclick();assert(items.base.hidden);items.compare.onclick()
  }
 }
 items.next.onclick();assert(items.list.children[0]['aria-pressed'])
 items.prev.onclick();assert(items.list.children[len-1]['aria-pressed'])
}
assert.equal(visited.size,20)
console.log('Offline script checks passed for 20 views, 20 comparisons and all local links')

