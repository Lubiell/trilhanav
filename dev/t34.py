"""v2.7.13: o dono — "o som do Spotify continua baixo; o app não pode sobrepor a música, somente na notificação". Escolheu
"música normal + botão do capacete": o microfone do capacete (canal de ligação) sai de fábrica desligado e o comando vem pelo
botão do capacete (VOICE_COMMAND → TrilhaVoiceCmdActivity → nativo abre o capacete só para um comando: voice state "ptt").
Aqui: o lado do app (nativo simulado). O Java e o Bluetooth só no celular; o emulador confere que o VOICE_COMMAND chega no app."""
import asyncio, json, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8765/index.html'
FAILS = []
def check(nome, ok, extra=''):
    print(('OK   ' if ok else 'FALHA'), nome, extra)
    if not ok: FAILS.append(nome)

FAKE = """
window.__calls=[];window.__ls={};window.__listenQ=[];localStorage.setItem('tn_updT',String(Date.now()));
window.__beeps=[];window.AudioContext=function(){this.currentTime=0;this.destination={};
  this.createOscillator=()=>{const o={frequency:{value:0},connect(){},start(){__beeps.push(o.frequency.value)},stop(){}};return o};this.createGain=()=>({gain:{value:0},connect(){}})};
localStorage.setItem('tn_phFav',JSON.stringify([{name:'Emiliane Souza',number:'31988887777'}]));
window.__status={phone:true,contacts:true,mic:true,notifAccess:true,speech:true,installAllowed:true,sdk:34,voiceOn:true,notif:{connected:true}};
window.__emit=(ev,d)=>(window.__ls[ev]||[]).forEach(f=>f(d));
const rec=m=>async o=>{__calls.push([m,o||{}])};
window.Capacitor={isNativePlatform:()=>true,getPlatform:()=>'android',registerPlugin:(n)=>({
  addWatcher:async()=>'w1',removeWatcher:async()=>{},requestNotifications:async()=>{},speak:rec('speak'),mediaKey:rec('mediaKey'),
  addListener:(ev,cb)=>{(__ls[ev]=__ls[ev]||[]).push(cb);return Promise.resolve({remove(){}})},
  answerCall:rec('answerCall'),endCall:rec('endCall'),placeCall:rec('placeCall'),volume:rec('volume'),spotifyPlay:rec('spotifyPlay'),
  phoneStatus:async()=>__status,requestPhone:async()=>__status,listContacts:async()=>({list:[]}),
  voiceStart:async o=>{__calls.push(['voiceStart',o]);setTimeout(()=>__emit('voice',{state:'on',msg:'celular'}),50)},voiceStop:rec('voiceStop'),
  voiceWords:rec('voiceWords'),voiceBt:rec('voiceBt'),voiceSens:rec('voiceSens'),voiceKeep:rec('voiceKeep'),navNotify:rec('navNotify'),
  listen:async o=>{__calls.push(['listen',o]);const t=__listenQ.shift();if(!t)throw new Error('não entendi');return {texts:t}},
  appInfo:async()=>({version:'2.7.13',code:20713})})};
"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx = await b.new_context(viewport={'width': 412, 'height': 900})
        await ctx.add_init_script(FAKE)
        reqs = []
        async def route(r):
            u = r.request.url; reqs.append(u)
            if u.endswith('/lib/capacitor.js'): await r.fulfill(status=200, content_type='application/javascript', body=''); return
            if u.startswith('http://localhost') or 'cdnjs.cloudflare.com' in u or 'fonts.g' in u: await r.continue_(); return
            await r.abort()
        await ctx.route('**/*', route)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(2200)
        calls = lambda m: pg.evaluate("(m)=>__calls.filter(c=>c[0]===m).map(c=>c[1])", m)
        heard = lambda t: pg.evaluate("(t)=>TN.onHeard({text:t})", t)
        ptt = lambda m: pg.evaluate("(m)=>__emit('voice',{state:'ptt',msg:m})", m)
        spoken = lambda: pg.evaluate("TN.spoken.slice()")
        beeps = lambda: pg.evaluate("window.__beeps.slice()")
        last_log = lambda: pg.evaluate("TN.vLog[0]&&[TN.vLog[0].text,TN.vLog[0].res]")

        vs = await calls('voiceStart')
        check('assistente começa pelo microfone do celular: o Bluetooth não fica no canal de ligação (música normal)', vs and vs[0].get('bt') is False and await pg.evaluate('TN.cfg.voiceBt') is False, str(vs[:1]))

        # ---------- botão do capacete ----------
        b0 = len(await beeps())
        await ptt('fone'); await pg.wait_for_timeout(150)
        st = await pg.evaluate("[TN.voiceSt,vArmedT-Date.now()]")
        b1 = (await beeps())[b0:]
        await pg.wait_for_timeout(800)
        check('botão do capacete: espera o comando por 9 s sem "Trilha" e o bipe de "fale" espera o capacete abrir (~0,7 s; o estado do assistente não muda)', b1 == [] and (await beeps())[b0:] == [1000] and st[0] == 'on' and 7000 < st[1] <= 9000, str(st) + str(b1))
        check('… e aparece no Diagnóstico da voz', (await last_log()) == ['(botão do capacete)', 'esperando o comando pelo microfone do capacete'], str(await last_log()))
        await heard('próxima'); await pg.wait_for_timeout(150)
        check('… "próxima" sem "Trilha" vale', (await calls('mediaKey')) == [{'key': 'next'}], str(await calls('mediaKey')))
        await heard('pausar'); await pg.wait_for_timeout(150)
        check('… um comando por aperto (o seguinte sem "Trilha" não vale)', len(await calls('mediaKey')) == 1)
        await ptt('fim'); await pg.wait_for_timeout(100)
        check('nativo fechou o microfone do capacete: o app sai do modo botão', not await pg.evaluate("vPtt"))

        await ptt('fone'); await ptt('fim'); await pg.wait_for_timeout(100)
        await heard('próxima'); await pg.wait_for_timeout(150)
        check('fechou sem comando: a espera acaba (conversa depois não vira comando)', len(await calls('mediaKey')) == 1 and await pg.evaluate("vArmedT") == 0)

        n0 = len(await spoken()); await ptt('off'); await pg.wait_for_timeout(150)
        check('botão com o assistente desligado: avisa para ligar (tela e voz)', (await spoken())[n0:] == ['Ligue o assistente de voz no Telefone'], str((await spoken())[n0:]))
        n0 = len(await spoken()); await ptt('carregando'); await pg.wait_for_timeout(150)
        check('botão com o assistente ainda carregando: pede para tentar de novo (não manda ligar)', (await spoken())[n0:] == ['Assistente carregando, tente de novo'], str((await spoken())[n0:]))
        await ptt('fone'); await heard('trilha'); await ptt('fim'); await pg.wait_for_timeout(100)
        k0 = len(await calls('mediaKey')); await heard('próxima'); await pg.wait_for_timeout(150)
        check('"Trilha" sozinho dito no botão: o fim do botão não apaga a espera de 8 s do "Trilha"', len(await calls('mediaKey')) == k0 + 1, str(await calls('mediaKey')))

        await ptt('celular'); await pg.wait_for_timeout(150)
        t = await pg.evaluate("document.querySelector('#toast')&&document.querySelector('#toast').textContent")
        check('capacete não conectado: avisa que ouve pelo celular', t and 'capacete não conectado' in t, str(t))
        await ptt('fim')

        # ---------- ligar para pelo botão: o microfone do capacete fica aberto na contagem do "cancelar" ----------
        await pg.evaluate("__listenQ.push(['Emiliane'])")
        await ptt('fone'); await heard('ligar para'); await pg.wait_for_timeout(700)
        kp = await calls('voiceKeep')
        check('"ligar para" pelo botão: pede ao nativo para segurar o capacete aberto durante a contagem', len(kp) == 1 and kp[0]['ms'] >= 4500, str(kp))
        await heard('cancelar'); await pg.wait_for_timeout(6500)
        check('… e o "cancelar" dito nesse tempo cancela', not await calls('placeCall') and 'Ligação cancelada' in await spoken())
        await ptt('fim')
        n_keep = len(await calls('voiceKeep'))
        await pg.evaluate("__listenQ.push(['Emiliane'])")
        await heard('trilha ligar para'); await pg.wait_for_timeout(700)
        check('pelo "Trilha" (sem o botão) não pede para segurar o capacete', len(await calls('voiceKeep')) == n_keep)
        await heard('cancelar'); await pg.wait_for_timeout(300)

        # ---------- ajustes ----------
        await pg.evaluate("openPhone()"); await pg.wait_for_timeout(300)
        txt = await pg.evaluate("document.querySelector('#dlgPhone').textContent")
        check('Telefone explica o botão do capacete (escolher TrilhaNav e "Sempre"; Assistente digital → Nenhum se abrir o Google)', 'Botão do capacete' in txt and 'Sempre' in txt and 'Assistente digital' in txt and 'música sempre normal' in txt)
        ver = json.load(open('../android-app/package.json'))['version']
        check('rodapé com a versão do package.json (%s)' % ver, ('TrilhaNav v' + ver) in await pg.evaluate("document.body.textContent"))
        ext = [u for u in reqs if not u.startswith('http://localhost') and 'cdnjs' not in u and 'fonts.g' not in u and 'tile.openstreetmap' not in u]
        check('nada novo vai para a rede', not ext, str(ext[:3]))
        check('sem erros de página', not errs, str(errs[:3]))
        await b.close()
    print('\nRESULTADO:', 'tudo certo' if not FAILS else 'FALHOU ' + str(FAILS))
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
