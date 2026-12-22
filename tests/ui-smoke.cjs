// Dependency-free rendering smoke test. Does not substitute for a browser test.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const path = require('node:path')
const store = {}
const app = fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8')
const document = {
  getElementById(id){
    return store[id] ||= {innerHTML:'',close(){this.open=false},showModal(){this.open=true},
      elements:{runtime:{},entry:{}},insertAdjacentHTML(_,s){this.innerHTML+=s}}
  },
  addEventListener(){}
}
vm.runInNewContext(app.slice(0,app.lastIndexOf('load().catch('))+`
loginScreen()
assert.match($('main').innerHTML,/Sign in/)
ws={user:{role:'reviewer',email:'a@example.com',name:'Test Admin'},projects:[],members:[{name:'Team',email:'t@example.com'}],settings:{}}
render()
assert.match($('main').innerHTML,/first review/)
createProject()
assert.match($('pop').innerHTML,/Add acceptance check/)
p={id:1,name:'<script>unsafe</script>',ownerName:'Team',status:'Revision required',version:1,repo:'https://github.com/example/invoice',runtime:'python',checks:[{requirement:'Tax'}]}
ws.projects=[p]
d={version:1,created:1,status:p.status,events:[],versions:[{version:1}],submission:{shots:[],tests:[],expected:'Tax'},mail:[],report:{status:p.status,issues:[{area:'Test',problem:'Wrong gross',fix:'Correct tax'}],holds:[],summary:'Review needed',score:42}}
render()
assert.doesNotMatch($('detail').innerHTML,/<script>/)
assert.match($('detail').innerHTML,/Request changes/)
for(tab=0;tab<6;tab++){
  detail()
  if(tab===1)assert.match($('detail').innerHTML,/Wrong gross/)
}
decision(6)
assert.match($('pop').innerHTML,/Manual approval/)
mode='insights'
render()
assert.match($('main').innerHTML,/Mean complete score/)
mode='reviews'
tab=0
ws.user.role='submitter'
render()
assert.doesNotMatch($('detail').innerHTML,/<button[^>]*>Request changes/)
assert.match($('main').innerHTML,/New project/)
assert.match($('detail').innerHTML,/Submit revision/)
createProject()
assert.doesNotMatch($('pop').innerHTML,/Assigned submitter/)
submitProject()
assert.match($('pop').innerHTML,/Testing and validation/)
console.log('UI render smoke passed')
`,{document,assert,setInterval(){},console})
