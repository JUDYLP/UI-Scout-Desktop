/* DOM logic check, no browser or graphics context needed. */
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync('office-tests/v24/review.html','utf8');
const code=html.match(/<script>([\s\S]+)<\/script>/)[1];
const nodes={};
class Element{
  constructor(){this.value='';this.style={};this.children=[]}
  replaceChildren(...items){this.children=items;this.value=items[0]?.value||''}
  get selectedIndex(){return this.children.findIndex(e=>e.value===this.value)}
  set selectedIndex(i){this.value=this.children[i]?.value||''}
  add(x){this.children.push(x)}
  append(...items){this.children.push(...items)}
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]??=new Element(),createElement:()=>new Element()},
  Option:class{constructor(text,value){this.text=text;this.value=value}},Image:class{}});
vm.runInContext(code,ctx);
assert.equal(nodes.case.children.length,52);
nodes.win.value='10';nodes.win.onchange();assert.equal(nodes.case.children.length,5);
nodes.win.value='';nodes.arm.value='E';nodes.arm.onchange();
assert(nodes.case.children.length>0);
assert.equal(nodes.cards.children.length,2);
assert(fs.existsSync(decodeURIComponent(nodes.src.href.replace('../../',''))));
console.log('OK: baseline, paired wins, partial review, screenshot path, cards');
