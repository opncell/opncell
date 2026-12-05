const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
let prefilter;
const element={ready:fn=>fn(),selectpicker(){return this;},UIBootgrid(){return this;},on(){return this;},val(){return 'registered';}};
function $(arg){return element;}
$.ajaxPrefilter=fn=>{prefilter=fn;};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../../opncell/src/www/js/opncell/active-subscribers.js'),'utf8'),{
    $,document:{},window:{},location:{origin:'https://192.0.2.1'},URL,setInterval:()=>1,clearInterval:()=>{}
});
for (const xhr of [{status:200,responseText:'<!DOCTYPE html><html>Login</html>'},{status:401},{status:0,responseText:''}]) {
    let response=null;
    const options={url:'/api/opncell/active_subscribers/search',success:value=>{response=value;}};
    prefilter(options,{data:'{"rowCount":25}'},{});
    options.error(xhr,'parsererror');
    assert.equal(response.status,'unavailable');
    assert.equal(response.rows.length,0);
    assert.equal(response.total,0);
    assert.equal(response.rowCount,25);
    assert.equal(options.timeout,10000);
    assert.match(response.message,xhr.status===0 ? /retry/:/Sign in/);
}
const unrelated={url:'/api/opncell/user/searchSub'};
prefilter(unrelated,{},{});
assert.equal(unrelated.error,undefined);
console.log('PASS: login HTML, expired sessions and network errors resolve the active grid without a stuck spinner; other requests untouched');
