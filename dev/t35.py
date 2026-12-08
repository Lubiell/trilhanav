"""v2.7.14: Ajustes → Meus dados (spec docs/specs/2026-12-07-apagar-meus-dados.md, aprovada: "Pode sim").
1) "Apagar meus dados pessoais": uma confirmação com a contagem; apaga favoritos do Telefone, contatos do SOS, pessoas do
   WhatsApp, recentes/favoritos do Ir para, última posição, mensagens do WhatsApp e diagnóstico da voz; o resto fica.
2) "Apagar trilhas, notas e fotos": "Tem certeza?" com a contagem e depois digitar APAGAR; cancelar em qualquer passo não apaga.
Nenhum pedido de rede para apagar."""
import asyncio, json, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8765/index.html'
FAILS = []
def check(nome, ok, extra=''):
    print(('OK   ' if ok else 'FALHA'), nome, extra)
    if not ok: FAILS.append(nome)

PESSOAIS = {
    'tn_phFav': [{'name': 'Emiliane Souza', 'number': '31988887777'}],
    'tn_sosC': [{'name': 'Irmão', 'number': '31977776666'}, {'name': 'Mãe', 'number': '31966665555'}],
    'tn_waSel': ['Emiliane', 'Carlos'],
    'tn_navRecent': [{'name': 'Guidoval', 'lat': -21.15, 'lon': -42.79}, {'name': 'Ubá', 'lat': -21.12, 'lon': -42.94, 'fav': True}],
    'tn_lastPos': {'lat': -19.92, 'lon': -43.94},
}
FICAM = {'tn_updT': None, 'tn_dashSel': ['spd'], 'tn_odo': {'maxSpd': 80}, 'tn_mapMan': {'id': 'mg'}, 'tn_fuelKm': 12}
INIT = 'localStorage.setItem("tn_updT",String(Date.now()));if(!sessionStorage.getItem("seed")){sessionStorage.setItem("seed","1");' + ''.join(
    'localStorage.setItem(%s,%s);' % (json.dumps(k), json.dumps(json.dumps(v))) for k, v in {**PESSOAIS, **{k: v for k, v in FICAM.items() if v is not None}}.items()) + '}'

OPFS_SEED = """async()=>{const root=await navigator.storage.getDirectory();
  const put=async(parts,name,txt)=>{let d=root;for(const p of parts)d=await d.getDirectoryHandle(p,{create:true});const w=await (await d.getFileHandle(name,{create:true})).createWritable();await w.write(txt);await w.close()};
  await put(['gpx'],'serra.gpx','<gpx/>');await put(['gpx','Gravações'],'viagem.gpx','<gpx/>');
  await put(['notas','s1'],'n1.json','{"text":"posto"}');await put(['notas','s1'],'n1.jpg','JPG');
  await put(['mapa-dl'],'manifest.json','{"id":"mg"}');await put([],'radares.json','{"v":2,"pts":[]}');return 1}"""
OPFS_LS = """async()=>{const root=await navigator.storage.getDirectory(),out=[];
  const walk=async(d,pre)=>{for await(const [n,h] of d.entries()){if(h.kind==='directory')await walk(h,pre+n+'/');else out.push(pre+n)}};await walk(root,'');return out.sort()}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx = await b.new_context(viewport={'width': 412, 'height': 900})
        await ctx.add_init_script(INIT)
        ext = []
        async def route(r):
            u = r.request.url
            if u.startswith('http://localhost') or 'cdnjs.cloudflare.com' in u: await r.continue_(); return
            ext.append(u); await r.abort()
        await ctx.route('**/*', route)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(1800)
        await pg.evaluate(OPFS_SEED)
        await pg.evaluate("TN.waMsgs.push({title:'Emiliane',text:'chegando',t:Date.now()});TN.vLog.unshift({text:'trilha tocar',res:'comando: play'});TN.cfg.crashOn=true")
        ls = lambda: pg.evaluate("Object.fromEntries(Object.keys(localStorage).filter(k=>k.startsWith('tn_')).map(k=>[k,localStorage.getItem(k)]))")
        opfs = lambda: pg.evaluate(OPFS_LS)
        spoken = lambda: pg.evaluate("TN.spoken.slice()")
        ask_open = lambda: pg.evaluate("document.querySelector('#dlgAsk').open")
        ask_txt = lambda: pg.evaluate("[document.querySelector('#askT').textContent,document.querySelector('#askMsg').textContent]")
        toast = lambda: pg.evaluate("(document.querySelector('#toast')||{}).textContent||''")

        await pg.evaluate("document.querySelector('#bSet').click()"); await pg.wait_for_timeout(300)
        vis = await pg.evaluate("[...['#bWipeP','#bWipeT']].map(s=>{const e=document.querySelector(s);e.scrollIntoView();const r=e.getBoundingClientRect();return r.width>0&&r.height>=40})")
        check('Ajustes → Meus dados: os dois botões aparecem (altura de toque ≥ 40 px)', all(vis), str(vis))
        await pg.screenshot(path='t35-ajustes.png')
        ext0 = len(ext)

        # ---------- 1) dados pessoais ----------
        await pg.click('#bWipeP'); await pg.wait_for_timeout(200)
        t, m = await ask_txt()
        check('apagar dados pessoais pergunta antes, com a contagem', await ask_open() and t == 'Apagar meus dados pessoais?' and
              all(s in m for s in ('1 favorito do Telefone', '2 contatos do SOS', '2 pessoas do WhatsApp', '2 destinos recentes ou favoritos',
                                   '1 mensagem do WhatsApp', '1 frase do diagnóstico da voz', 'a última posição', 'Não dá para desfazer')), m)
        check('com o SOS ligado, avisa que o aviso de queda fica sem contato', 'fica sem contato' in m)
        await pg.click('#askNo'); await pg.wait_for_timeout(200)
        l = await ls()
        check('"Cancelar" não apaga nada', all(k in l for k in PESSOAIS) and await pg.evaluate("TN.waMsgs.length") == 1)

        await pg.click('#bWipeP'); await pg.wait_for_timeout(200); await pg.click('#askOk'); await pg.wait_for_timeout(300)
        l = await ls()
        check('apaga favoritos, SOS, WhatsApp, recentes e última posição', not any(k in l for k in PESSOAIS), str([k for k in PESSOAIS if k in l]))
        check('ficam os ajustes e o resto (cfg, painel, estatísticas, índice do mapa, autonomia)',
              all(k in l for k in ('tn_cfg', 'tn_dashSel', 'tn_odo', 'tn_mapMan', 'tn_fuelKm')), str(sorted(l)))
        check('apaga as mensagens do WhatsApp e o diagnóstico da voz da memória', await pg.evaluate("TN.waMsgs.length===0&&TN.vLog.length===0"))
        fs = await opfs()
        check('trilhas, notas, mapa e radares continuam no aparelho', fs == sorted(['gpx/serra.gpx', 'gpx/Gravações/viagem.gpx', 'notas/s1/n1.json', 'notas/s1/n1.jpg', 'mapa-dl/manifest.json', 'radares.json']), str(fs))
        check('fala "Dados apagados"', 'Dados apagados' in await spoken())
        check('as listas na tela ficam vazias (favoritos, SOS, recentes)', await pg.evaluate(
            "!document.querySelector('#phFavs').textContent.includes('Emiliane')&&!document.querySelector('#sosList').textContent.includes('Irmão')&&!document.querySelector('#navRecent').textContent.includes('Guidoval')"))
        await pg.screenshot(path='t35-pessoais-apagados.png')

        # ---------- 2) trilhas, notas e fotos ----------
        n0 = len(await spoken())
        await pg.click('#bWipeT'); await pg.wait_for_timeout(300)
        t, m = await ask_txt()
        check('apagar trilhas: 1ª confirmação "Tem certeza?" com a contagem', await ask_open() and t == 'Tem certeza?' and
              all(s in m for s in ('2 arquivos de trilha (GPX)', 'inclusive as gravações', '1 nota', '1 foto', 'Exporte antes')), m)
        await pg.click('#askNo'); await pg.wait_for_timeout(200)
        check('cancelar na 1ª confirmação não apaga', len(await opfs()) == 6)

        await pg.click('#bWipeT'); await pg.wait_for_timeout(300); await pg.click('#askOk'); await pg.wait_for_timeout(200)
        t, m = await ask_txt()
        inp = await pg.evaluate("getComputedStyle(document.querySelector('#askIn')).display!=='none'")
        check('2ª confirmação pede para digitar APAGAR', await ask_open() and 'digite APAGAR' in m and inp, t + ' | ' + m)
        await pg.click('#askNo'); await pg.wait_for_timeout(200)
        check('cancelar na 2ª confirmação não apaga', len(await opfs()) == 6)

        await pg.click('#bWipeT'); await pg.wait_for_timeout(300); await pg.click('#askOk'); await pg.wait_for_timeout(200)
        await pg.fill('#askIn', 'apaga'); await pg.click('#askOk'); await pg.wait_for_timeout(300)
        check('texto errado não apaga e avisa', len(await opfs()) == 6 and 'precisa digitar APAGAR' in await toast(), await toast())

        await pg.click('#bWipeT'); await pg.wait_for_timeout(300); await pg.click('#askOk'); await pg.wait_for_timeout(200)
        await pg.fill('#askIn', 'APAGAR'); await pg.screenshot(path='t35-digite-apagar.png'); await pg.click('#askOk'); await pg.wait_for_timeout(600)
        fs = await opfs()
        check('com APAGAR: some gpx/ e notas/, ficam o mapa e os radares', fs == ['mapa-dl/manifest.json', 'radares.json'], str(fs))
        check('fala "Dados apagados" de novo', 'Dados apagados' in (await spoken())[n0:])
        check('ajustes continuam (cfg)', 'tn_cfg' in await ls())

        # armazenamento que não lê (o Android do dono já deu NotReadableError): não pode virar "não há nada"
        await pg.evaluate(OPFS_SEED)
        await pg.evaluate("""()=>{const P=FileSystemDirectoryHandle.prototype;window.__ent=P.entries;
          P.entries=function(){if(this.name==='gpx')return {[Symbol.asyncIterator](){return this},next:async()=>{throw new DOMException('falhou a leitura','NotReadableError')}};return window.__ent.call(this)}}""")
        await pg.click('#bWipeT'); await pg.wait_for_timeout(300)
        t, m = await ask_txt()
        check('leitura falhando: pergunta mesmo assim, dizendo que não conseguiu contar', await ask_open() and t == 'Tem certeza?' and 'Não consegui contar' in m and 'todas as trilhas' in m, m)
        await pg.click('#askOk'); await pg.wait_for_timeout(200); await pg.fill('#askIn', 'APAGAR'); await pg.click('#askOk'); await pg.wait_for_timeout(600)
        await pg.evaluate("()=>{FileSystemDirectoryHandle.prototype.entries=window.__ent}")
        fs = await opfs()
        check('leitura falhando: com APAGAR apaga gpx/ e notas/ e mantém mapa e radares', fs == ['mapa-dl/manifest.json', 'radares.json'], str(fs))

        await pg.click('#bWipeT'); await pg.wait_for_timeout(300)
        check('sem nada guardado: avisa e não pergunta', not await ask_open() and 'Não há trilhas' in await toast(), await toast())

        check('nenhum pedido de rede para apagar', len(ext) == ext0, str(ext[ext0:][:3]))
        check('sem erro de JavaScript', not errs, str(errs[:2]))
        await b.close()
    print('\nRESULTADO:', 'tudo OK' if not FAILS else '%d falha(s): %s' % (len(FAILS), FAILS))
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
