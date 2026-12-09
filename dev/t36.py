"""v2.7.15: o dono — "quando o GPS está ligado o som da música fica baixo; abaixar o volume da música só quando houver notificação do
aplicativo Trilha". O Java (a música volta ao normal quando a fila de falas esvazia, sem depender do isSpeaking, com um vigia) só roda
no celular e no emulador; aqui: com o GPS andando e nada para avisar o app não fala nem bipa (nada abaixa a música), e o diagnóstico
do som (Ajustes → Som e música) mostra o que o nativo informa, com texto escapado, e é apagado em "Apagar meus dados pessoais"."""
import asyncio, re, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8765/index.html'
FAILS = []
def check(nome, ok, extra=''):
    print(('OK   ' if ok else 'FALHA'), nome, extra)
    if not ok: FAILS.append(nome)

FAKE = """
window.__calls=[];window.__ls={};localStorage.setItem('tn_updT',String(Date.now()));
window.__beeps=[];window.AudioContext=function(){this.currentTime=0;this.destination={};
  this.createOscillator=()=>{const o={frequency:{value:0},connect(){},start(){__beeps.push(o.frequency.value)},stop(){}};return o};this.createGain=()=>({gain:{value:0},connect(){}})};
window.__status={phone:true,contacts:true,mic:true,notifAccess:true,speech:true,installAllowed:true,sdk:34,voiceOn:false,notif:{connected:true}};
window.__audio={duck:true,duckMs:2500,queue:1,speaking:true,mode:0,sco:false,music:true,vol:9,volMax:15,a2dp:true,comm:'',voice:true,micBt:false,ptt:false,
  log:['14:02:31 abaixou a música para falar: Lombada em','14:02:34 música de volta ao normal depois de 2.9 s (fim da fala)','14:03:00 <img src=x onerror="window.__xss=1">']};
const rec=m=>async o=>{__calls.push([m,o||{}])};
window.Capacitor={isNativePlatform:()=>true,getPlatform:()=>'android',registerPlugin:(n)=>({
  addWatcher:async(o,cb)=>{window.__gps=cb;return 'w1'},removeWatcher:async()=>{},requestNotifications:async()=>{},speak:rec('speak'),mediaKey:rec('mediaKey'),
  addListener:(ev,cb)=>{(__ls[ev]=__ls[ev]||[]).push(cb);return Promise.resolve({remove(){}})},
  phoneStatus:async()=>__status,requestPhone:async()=>__status,listContacts:async()=>({list:[]}),voiceStart:rec('voiceStart'),voiceStop:rec('voiceStop'),
  navNotify:rec('navNotify'),volume:rec('volume'),
  audioInfo:async o=>{__calls.push(['audioInfo',o||{}]);if(window.__audioErr)throw new Error(__audioErr);return JSON.parse(JSON.stringify(__audio))},
  appInfo:async()=>({version:'2.7.15',code:20715})})};
"""

async def page(b, fake):
    ctx = await b.new_context(viewport={'width': 412, 'height': 900})
    if fake: await ctx.add_init_script(FAKE)
    reqs = []
    async def route(r):
        u = r.request.url
        if u.endswith('/lib/capacitor.js'): await r.fulfill(status=200, content_type='application/javascript', body=''); return
        if u.startswith('http://localhost') or 'cdnjs.cloudflare.com' in u or 'fonts.g' in u: await r.continue_(); return
        reqs.append(u); await r.abort()
    await ctx.route('**/*', route)
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(URL); await pg.wait_for_timeout(2200)
    return ctx, pg, errs, reqs

async def snd(pg):
    await pg.evaluate("document.querySelector('#bSnd').click()"); await pg.wait_for_timeout(300)
    return await pg.evaluate("document.querySelector('#sndInfo').innerText")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx, pg, errs, reqs = await page(b, True)
        calls = lambda m: pg.evaluate("(m)=>__calls.filter(c=>c[0]===m).map(c=>c[1])", m)

        # ---------- GPS ligado e andando, sem nada para avisar: nenhuma fala e nenhum bipe (nada abaixa a música) ----------
        ok_gps = await pg.evaluate("typeof window.__gps==='function'")
        check('o GPS do app está ligado (serviço de localização simulado)', ok_gps)
        sp0, bp0 = len(await calls('speak')), len(await pg.evaluate('__beeps'))
        await pg.evaluate("""async()=>{let lat=-19.92,lon=-43.94;const t0=Date.now();
          for(let i=0;i<40;i++){lon+=0.00015;__gps({latitude:lat,longitude:lon,accuracy:5,speed:16.7,bearing:90,altitude:850,time:t0+i*1000});await new Promise(r=>setTimeout(r,25))}}""")
        await pg.wait_for_timeout(500)
        spd = await pg.evaluate("document.querySelector('#speed').textContent")
        sp1, bp1 = await calls('speak'), await pg.evaluate('__beeps')
        check('posições chegando a 60 km/h (o app usa o GPS)', spd in ('60', '61', '59'), 'velocidade na tela: %r' % spd)
        check('GPS andando sem radar, rota ou aviso: o app não fala (a música não abaixa)', len(sp1) == sp0, str(sp1[sp0:][:3]))
        check('GPS andando sem aviso: nenhum bipe', len(bp1) == bp0, str(bp1[bp0:][:5]))
        # um aviso de verdade ainda fala (e é só aí que a música abaixa)
        await pg.evaluate("TN.cfg.voice=true;TN.say('Radar em 300 metros, limite 60')")
        sp2 = await calls('speak')
        check('um aviso fala pelo nativo (só aí a música abaixa)', len(sp2) == len(sp1) + 1 and 'Radar' in sp2[-1].get('text', ''), str(sp2[-1:]))

        # ---------- Ajustes → Som e música ----------
        await pg.evaluate("document.querySelector('#bSet').click()"); await pg.wait_for_timeout(400)
        t = await snd(pg)
        check('Som e música: diz que a música está abaixada pelo app agora, há quanto tempo e a fila',
              'Música abaixada pelo TrilhaNav agora: sim, há 2,5 s (1 fala(s) na fila)' in t, t[:200])
        check('Som e música: microfone do capacete fechado', 'Microfone do capacete (com ele aberto a música sai baixa e mono): fechado' in t, t[:400])
        check('Som e música: modo de áudio normal, música tocando, volume e fone de música',
              'Modo de áudio do celular: normal' in t and 'Música tocando: sim · volume da mídia: 9 de 15 · fone Bluetooth de música conectado' in t, t)
        check('Som e música: ajuste do microfone do capacete desligado', '"Ouvir pelo microfone do capacete o tempo todo": desligado' in t, t)
        lines = [l for l in t.split('\n') if l.startswith('·')]
        check('Som e música: eventos do mais novo para o mais antigo', len(lines) == 3 and '14:03:00' in lines[0] and 'Lombada em' in lines[2], str(lines))
        xss = await pg.evaluate("[!!window.__xss, document.querySelectorAll('#sndInfo img').length]")
        check('Som e música: texto do nativo entra escapado (sem HTML)', xss == [False, 0] and '<img src=x' in t, str(xss))

        await pg.evaluate("Object.assign(__audio,{duck:false,duckMs:0,queue:0,mode:3,sco:true,micBt:true,ptt:true,comm:'fone (ligação)',music:false,a2dp:false,log:[]});TN.cfg.voiceBt=true")
        t = await snd(pg)
        check('Som e música: música não abaixada; capacete aberto pelo botão e aparelho de ligação',
              'Música abaixada pelo TrilhaNav agora: não' in t and 'aberto pelo botão do capacete · aparelho de ligação: fone (ligação)' in t, t[:400])
        check('Som e música: modo comunicação e SCO ligado; sem eventos',
              'em comunicação (canal de ligação) · canal de ligação (SCO) ligado' in t and 'Nenhum evento do som desde que o app abriu.' in t and '"Ouvir pelo microfone do capacete o tempo todo": ligado' in t, t)
        await pg.evaluate("TN.cfg.voiceBt=false;window.__audioErr='sem áudio'")
        t = await snd(pg)
        check('Som e música: erro do nativo aparece', t.startswith('Não consegui conferir o som') and 'sem áudio' in t, t)
        await pg.evaluate("window.__audioErr=null;__audio.log=['14:05:00 abaixou a música para falar: Mensagem de']")
        t = await snd(pg)

        # ---------- Apagar meus dados pessoais também apaga os eventos do som ----------
        ac0 = len(await calls('audioInfo'))
        await pg.evaluate("document.querySelector('#bWipeP').click()"); await pg.wait_for_timeout(400)
        msg = await pg.evaluate("document.querySelector('#askMsg')&&document.querySelector('#askMsg').textContent")
        check('Apagar meus dados pessoais: a pergunta cita os eventos do diagnóstico do som', 'os eventos do diagnóstico do som' in (msg or ''), str(msg)[:300])
        await pg.evaluate("[...document.querySelectorAll('#dlgAsk button')].find(b=>b.textContent.trim()==='Apagar').click()"); await pg.wait_for_timeout(500)
        ac = (await calls('audioInfo'))[ac0:]
        info = await pg.evaluate("document.querySelector('#sndInfo').textContent")
        check('Apagar meus dados pessoais: pede ao nativo para apagar os eventos do som e limpa a tela', any(c.get('clear') is True for c in ac) and info == '', '%s / %r' % (ac, info))
        check('sem erro de JavaScript (APK simulado)', not errs, str(errs[:3]))
        ext = [u for u in reqs if not re.search(r'tile|arcgisonline|opentopomap', u)]
        check('nada saiu para a internet além do mapa online (APK simulado)', not ext, str(ext[:3]))
        await ctx.close()

        # ---------- navegador (sem o nativo) ----------
        ctx, pg, errs, reqs = await page(b, False)
        await pg.evaluate("document.querySelector('#bSet').click()"); await pg.wait_for_timeout(300)
        t = await snd(pg)
        check('navegador: Som e música diz que é só no APK', t.startswith('Só no app (APK)'), t)
        await pg.evaluate("document.querySelector('#bWipeP').click()"); await pg.wait_for_timeout(400)
        msg = await pg.evaluate("document.querySelector('#askMsg')&&document.querySelector('#askMsg').textContent")
        check('navegador: a pergunta de apagar não cita o som (não há eventos fora do APK)', msg is not None and 'diagnóstico do som' not in msg, str(msg)[:200])
        check('sem erro de JavaScript (navegador)', not errs, str(errs[:3]))
        await ctx.close()
        await b.close()
    print('\nRESULTADO:', 'tudo certo' if not FAILS else '%d falha(s): %s' % (len(FAILS), FAILS))
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
