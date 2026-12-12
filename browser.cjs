const readline = require('node:readline')
const { chromium } = require(process.env.AGEUI_PLAYWRIGHT ||
  require.resolve('playwright', {
    paths: [__dirname, require('node:path').join(require('node:os').homedir(), '.codex', 'playwright-runtime')]
  }))

function scan() {
  const rgb = s => /^rgba?\(/.test(s) ? s.match(/[\d.]+/g).map(Number) : null
  const over = (a,b) => b.map((v,i) => v + (a[i]-v)*(a[3] ?? 1))
  function colors(el) {
    let bg = [255,255,255]
    const chain = []
    for (let e=el; e; e=e.parentElement) chain.unshift(getComputedStyle(e))
    for (const s of chain) {
      const c = rgb(s.backgroundColor)
      if (!c || s.backgroundImage !== 'none' || s.opacity !== '1') return {fg:null,bg:null}
      bg = over(c,bg)
      if (c[3] === 1 || c.length === 3) bg = c.slice(0,3)
    }
    const fg = rgb(getComputedStyle(el).color)
    return {fg:fg && over(fg,bg),bg}
  }
  function selector(e) {
    if (e.id && document.querySelectorAll('#'+CSS.escape(e.id)).length===1)
      return '#'+CSS.escape(e.id)
    const path = []
    for (;e.parentElement;e=e.parentElement)
      path.unshift(':nth-child('+ (1+[...e.parentElement.children].indexOf(e))+')')
    return 'html > '+path.join(' > ')
  }
  const candidates = document.querySelectorAll(
    'button,a[href],input,select,textarea,summary,[role=button],[role=link],[onclick],[tabindex],[contenteditable=true]')
  window.targets = [...candidates].filter(e => {
    const b=e.getBoundingClientRect()
    return !e.closest('[inert],[aria-disabled=true]') && !e.matches(':disabled,input[type=hidden]')
      && e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})
      && getComputedStyle(e).pointerEvents!=='none' && b.width>0 && b.height>0
      && b.right>0 && b.bottom>0 && b.left<innerWidth && b.top<innerHeight
  })
  return targets.map((e,id) => {
    const s=getComputedStyle(e), b=e.getBoundingClientRect(), size=parseFloat(s.fontSize)
    return {id,selector:selector(e),name:(e.getAttribute('aria-label') || e.innerText ||
      e.placeholder || e.value || e.id || e.localName).trim().slice(0,60),
      box:[b.x,b.y,b.width,b.height],inline:s.display==='inline',...colors(e),
      threshold:size>=24 || (size>=56/3 && +s.fontWeight>=700) ? 3 : 4.5}
  })
}

async function main(){
  const input=readline.createInterface({input:process.stdin,crlfDelay:Infinity})[Symbol.asyncIterator]()
  const read=async()=>JSON.parse((await input.next()).value)
  const html=await read()
  const browser=await chromium.launch({
    executablePath:process.env.AGEUI_EDGE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    args:['--disable-background-networking','--disable-sync','--disable-component-update',
          '--host-resolver-rules=MAP * ~NOTFOUND','--proxy-server=127.0.0.1:1']
  })
  try {
    const ctx=await browser.newContext({offline:true,serviceWorkers:'block',viewport:{width:1000,height:560}})
    await ctx.route('**/*',r=>r.abort())
    const page=await ctx.newPage()
    await page.setContent('<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; base-uri \'none\'; form-action \'none\'">'+html)
    await page.addStyleTag({content:'*{animation:none!important;transition:none!important}'})
    const height=await page.evaluate(()=>Math.max(document.documentElement.scrollHeight,560))
    await page.setViewportSize({width:1000,height})
    await page.evaluate(()=>document.fonts.ready)
    const controls=await page.evaluate(scan)
    const image=(await page.screenshot()).toString('base64')
    console.log(JSON.stringify({controls,image,height,edge:browser.version()}))
    const points=await read()
    const hits=await page.evaluate(rows=>rows.map(row=>row.map(([x,y])=>{
      for(let e=document.elementFromPoint(x,y);e;e=e.parentElement){
        const id=targets.indexOf(e)
        if(id>=0)return id
        if(e instanceof HTMLLabelElement && e.control)return targets.indexOf(e.control)
      }
      return -1
    })),points)
    console.log(JSON.stringify(hits))
  } finally { await browser.close() }
}
main().catch(e=>{console.error(e);process.exitCode=1})
