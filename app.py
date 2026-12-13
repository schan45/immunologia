import json, random, re, unicodedata, html
from pathlib import Path
import pandas as pd
import streamlit as st
from uuid import uuid4
import auth
from database import Database, DatabaseError

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
st.set_page_config(page_title='Immuno | Vizsgafelkészítő', page_icon='🧬', layout='wide')
st.markdown('''<style>
.block-container{max-width:1180px;padding-top:2rem;padding-bottom:4rem} [data-testid="stSidebar"]{border-right:1px solid rgba(128,128,128,.15)}
.hero{padding:1.55rem 1.8rem;border-radius:20px;background:linear-gradient(120deg,#102c45,#12606b);color:white;margin-bottom:1.2rem}.hero h1{font-size:2rem;margin:.1rem 0 .4rem;color:white}.hero p{margin:0;color:#d9ecee}.eyebrow{font-size:.75rem;letter-spacing:.14em;font-weight:700;color:#9be0d5}.flow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:.8rem 0 1.2rem}.step{border:1px solid #8eb3b7;border-radius:10px;padding:.7rem .9rem;background:rgba(30,140,130,.08);font-weight:600;flex:1;min-width:105px;text-align:center}.arrow{color:#479991;font-size:1.4rem}.small{font-size:.86rem;color:gray} div[data-testid="stMetric"]{border:1px solid rgba(120,150,160,.25);border-radius:14px;padding:12px 16px} h2{margin-top:1.3rem} .stButton button{min-height:42px}
</style>''',unsafe_allow_html=True)
client,user=auth.require_login()
db=Database(client,user.id)
def run_application():
    if 'nav' in st.session_state:
        # A navigáció mentési hiba esetén, a widget kihagyásakor is megmarad.
        st.session_state['nav']=st.session_state['nav']
    @st.cache_data
    def load(name):return json.loads((DATA/f'{name}.json').read_text(encoding='utf-8'))
    Q=load('questions'); E=load('essays'); C=load('chapters'); P=load('slides_text'); qmap={q['id']:q for q in Q}; cmap={c['id']:c for c in C}; db.init()
    if st.session_state.get('pending_mark'):
        change=st.session_state['pending_mark']
        db.mark(change['kind'],change['id'],change['value'])
        del st.session_state['pending_mark']

    def learned_checkbox(label,kind,id_,key):
        # A változásjelző callback csak szándékot rögzít. A mentés tokenfrissítés után fut.
        def changed():
            st.session_state['pending_mark']={'kind':kind,'id':id_,'value':st.session_state[key]}
        st.session_state[key]=id_ in db.learned(kind)
        st.checkbox(label,key=key,on_change=changed)
    STAT={'ok':'Diasor alátámasztja','ind':'Közvetett / pontosítandó','amb':'Bizonytalan / hibás','missing':'Hiányos opciók'}
    NAV=['🏠 Kezdőoldal','📖 Alapfogalmak, áttekintés','📚 12 diasor','🧩 Kulcsábrák','📝 Tesztkérdésbank','✍️ Esszék','🎮 Gyakorlójátékok','✅ Esszéhaladás','📈 Eredmények']
    def norm(s):return ''.join(ch for ch in unicodedata.normalize('NFD',str(s).lower()) if unicodedata.category(ch)!='Mn')
    def matches(query,obj):return all(word in norm(json.dumps(obj,ensure_ascii=False)) for word in norm(query).split())
    def hero(title,sub):st.markdown(f'<div class="hero"><div class="eyebrow">IMMUNO • 2026</div><h1>{html.escape(title)}</h1><p>{html.escape(sub)}</p></div>',unsafe_allow_html=True)
    def flow(items):
        if items:st.markdown('<div class="flow">'+'<span class="arrow">→</span>'.join(f'<div class="step">{html.escape(x)}</div>' for x in items)+'</div>',unsafe_allow_html=True)
    def table(headers,rows):
        if rows:st.table(pd.DataFrame(rows,columns=headers))
    def figure(cid,page,label=''):
        c=cmap[cid]; p=DATA/'figures'/f'{cid:02}_{page:03}.jpg'
        if p.exists():st.image(str(p),caption=f'{label} • {c["filename"]}, {page}. PDF-oldal',use_container_width=True)
    def source(q):
        st.caption(q['source']);st.caption(q['slides']);st.caption(q['review'])
    def solution(q):
        if q['status'] in ('amb','missing'):st.warning(q['answer'])
        else:st.success(q['answer'])
        st.write(q['explanation']);source(q)
    def question_text(q,options=True):
        st.markdown(f"**{q['id']}. {q['title']}**")
        if options:
            for i,o in enumerate(q['options']):st.markdown(f"{chr(65+i)}) {o}")
    def metrics():
        p=db.stats(); mastered=sum(v['mastered'] for v in p.values()); wrong=sum(not v['mastered'] for v in p.values()); a,b,c,d=st.columns(4);a.metric('Megtanult kérdés',f'{mastered}/{len(Q)}');b.metric('Ismétlendő',wrong);c.metric('Esszé',f'{len(db.learned("essays"))}/20');d.metric('Fejezet',f'{len(db.learned("chapters"))}/12');st.progress(mastered/len(Q),text=f'Kérdésbank haladás: {mastered}%')
    def kinetics():
        import math
        t=list(range(61));f=lambda x,k:0 if x<=0 else (x/k)**3*math.exp(3-3*x/k)
        st.line_chart(pd.DataFrame({'Primer (sematikus)':[f(x-4,9) for x in t],'Szekunder (sematikus)':[3.5*f(x-31,5) for x in t]},index=pd.Index(t,name='Idő (önkényes egység)')))
        st.caption('Saját szemléltető görbe, nem mérési adat. Első találkozás a 0. időpontban, második a 30. időpontban; a második válasz gyorsabb és erősebb. Forrás: 01/53, 07/17.')
    def essay_content(e,mode):
        if mode=='Vázlat / vizsgaválasz':
            for x in e['outline']:st.markdown('- '+x)
            if e['flow']:flow([x.strip() for x in e['flow'].split('→')] if '→' in e['flow'] else [e['flow']])
            if len(e['table'])>1 and len(set(map(len,e['table'])))==1:table(e['table'][0],e['table'][1:])
        else:st.write(e['simple'])
        with st.expander('Kapcsolódó eredeti dia és részletesebb válasz'):
            figure(*e['figure']);st.write(e['detail']);st.caption(e['source']);st.caption(e['slides'])
        st.caption(e['slides']);st.caption(e['source'])

    with st.sidebar:
        st.markdown('## 🧬 Immuno\n**Tanulóstúdió**')
        nav=st.radio('Navigáció',NAV,label_visibility='collapsed',key='nav')
        st.divider();p=db.stats();m=sum(v['mastered'] for v in p.values());st.progress(m/100,text=f'{m}/100 kérdés megtanulva');st.caption(f'{len(db.learned("essays"))}/20 esszé • {len(db.learned("chapters"))}/12 fejezet')
        st.caption('Felhőmentés • Supabase\nA haladás minden eszközödön ugyanahhoz a fiókhoz tartozik.')
        if st.button('Haladás frissítése',use_container_width=True):st.rerun()

    if nav==NAV[0]:
        hero('Immunológia, érthetően','12 fejezet • 100 kérdés • 20 esszé • 3 gyakorlómód')
        def open_foundations():st.session_state.nav=NAV[1]
        st.button('📖 Alapfogalmak, áttekintés – kezdd az alapokkal',on_click=open_foundations,use_container_width=True)
        metrics();st.subheader('Tanulási útvonal')
        flow(['Értsd meg','Nézd meg az ábrát','Teszteld magad','Ismételd a hibákat','Tanuld meg az esszéket'])
        st.markdown('**Ajánlott kezdés:** 1–3. fejezet, majd MHC → receptorok → T/B-sejtek. Ezután fertőzés, tumor, tolerancia, allergia és a teljes válasz.')
        st.info('A kérdésbank a korábbi 2026-ban ellenőrzött HTML pontos 100 tételét tartalmazza. A 8 vitatható és 6 hiányos opciójú kérdés nem kap automatikus pontot; kártyával gyakorolható. A 24 közvetett tétel válasza mellett látszik a pontosítás.')
        st.subheader('A 12 tananyag')
        for i in range(0,len(C),3):
            cols=st.columns(3)
            for col,c in zip(cols,C[i:i+3]):
                with col:
                    with st.container(border=True):
                        st.caption(f'{c["id"]:02} • {c["page_count"]} eredeti dia');st.markdown('**'+c['title']+'**');st.write(c['key']);st.caption('✓ Megtanulva' if c['id'] in db.learned('chapters') else 'Még nincs bejelölve')
        st.caption('A fejezetek rövidített, saját szavas összefoglalók, nem az előadások teljes szó szerinti átiratai. Az eredeti szöveg és kiválasztott ábrák külön megtekinthetők.')
    elif nav==NAV[1]:
        material=load('foundations')
        hero(material['title'],'Az immunológia alapjai, érthetően • eredeti ábrák • tanulási útvonal')
        st.caption(f'Forrás: {material["source"]} • {material["page_count"]} oldal. A teljes tananyag szövege és képei ezen az oldalon olvashatók.')
        st.download_button('Az eredeti PDF letöltése',(DATA/material['source_pdf']).read_bytes(),material['source'],'application/pdf')
        query=st.text_input('Keresés az alapfogalmak között (ékezet nélkül is)',key='foundations_query')
        section_map={s['id']:s for s in material['sections']}
        selected=st.selectbox('Témakör',[-1]+list(section_map),format_func=lambda x:'Teljes áttekintés' if x==-1 else section_map[x]['title'],key='foundations_topic')
        sections=[s for s in material['sections'] if (selected==-1 or s['id']==selected) and matches(query,s)]
        st.caption(f'{len(sections)} / {len(material["sections"])} rész látható. Alapértelmezésben minden témakör megjelenik, lapozás nélkül.')
        if not sections:st.info('Nincs találat. Próbálj más keresőszót vagy válaszd a Teljes áttekintést.')
        for section in sections:
            st.header(section['title'])
            st.caption('Forrás: '+material['source']+' • '+', '.join(map(str,section['source_pages']))+'. PDF-oldal')
            for i,block in enumerate(section['blocks']):
                if block['type']=='markdown':st.markdown(block['text'])
                elif block['type']=='image':st.image(str(DATA/block['path']),caption=block['caption'],use_container_width=True)
                elif block['type']=='illustrated':
                    with st.container(border=True):
                        image_col,text_col=st.columns([2,3])
                        image_col.image(str(DATA/block['path']),use_container_width=True)
                        text_col.markdown(block['text'])
                elif block['type']=='table':table(block['headers'],block['rows'])
                elif block['type']=='question':
                    with st.container(border=True):
                        st.markdown('**'+block['question']+'**')
                        for j,option in enumerate(block['options']):st.markdown(f'{chr(65+j)}) {option}')
                        if st.checkbox('Megoldás megjelenítése',key=f'foundations_solution_{section["id"]}_{i}'):
                            st.success('Helyes válasz: '+block['options'][block['correct']]);st.write(block['explanation'])
                    st.caption('A PDF egy 12 kérdéses önellenőrző tesztből csak ezt az első kérdést tartalmazza.')
    elif nav==NAV[2]:
        hero('A 12 diasor','Egyszerű magyarázat • kulcsfogalmak • eredeti ábrák')
        cid=st.selectbox('Fejezet',[c['id'] for c in C],format_func=lambda x:f'{x:02}. {cmap[x]["title"]}');c=cmap[cid];st.header(c['title']);st.caption(f'Forrás: {c["filename"]} • {c["page_count"]} oldal');st.write(c['intro']);flow(c['flow']);st.success('Jegyezd meg: '+c['key'])
        for title,body,pg in c['sections']:
            st.subheader(title)
            for sentence in re.split(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ])',body):st.markdown('- '+sentence)
            st.caption(f'Dia: {pg}. PDF-oldal')
        st.subheader('Összehasonlító táblázat');table(c['table']['headers'],c['table']['rows'])
        if cid in (1,7):kinetics()
        st.subheader('Eredeti, fontos ábrák')
        for pg,label in c['figures']:
            with st.expander(f'{pg}. dia – {label}'):figure(cid,pg,label)
        with st.expander('Az eredeti diasor kereshető szövege'):
            query=st.text_input('Keresés a diasor szövegében',key=f'slide_query_{cid}'); pages=P[str(cid)]; hits=[(i,t) for i,t in enumerate(pages,1) if matches(query,t)];st.caption(f'{len(hits)} oldal találat. A csak képként szereplő feliratokat a szövegkinyerés nem mindig tartalmazza.')
            if hits:
                pg=st.selectbox('Oldal',[i for i,t in hits],key=f'original_page_{cid}_{query}');st.text(pages[pg-1] or 'Ezen a dián nincs kinyerhető szöveg.');figure(cid,pg)
        learned_checkbox('Ezt a fejezetet megtanultam','chapters',cid,f'chapter_{cid}')
    elif nav==NAV[3]:
        hero('A legfontosabb ábrák','Mit kell felismerni, lerajzolni és elmagyarázni a vizsgán?')
        figs=[('Primer és szekunder válasz',1,53,'Első antigén: hosszú késés, alacsony csúcs, kezdetben IgM. Második: memória, rövidebb késés, magasabb csúcs. Rajzolj idő–antitest tengelyt és két csúcsot.', ['Első Ag','Primer','Memória','Második Ag','Szekunder']),('Komplement: 3 út',3,17,'A három út eltérő indítású, de mind C3-konvertázhoz vezet. Tanuld meg a C4bC2b és C3bBb különbségét, a C3b opszonint, anafilatoxinokat és MAC-ot.', ['Klasszikus / lektin / alternatív','C3','C5','MAC']),('MHC I és II',4,51,'A legfontosabb összehasonlítás: belső fehérje proteaszómával, TAP és MHC I → CD8; külső fehérje lizoszómával, MHC II → CD4.',[]),('V(D)J rekombináció',5,47,'A DNS szakaszaiból áll össze a receptor. H és TCR β/δ: VDJ; L és TCR α/γ: VJ. RAG1/2, illesztési változatosság, láncpárosítás.', ['V + D + J','RAG','VDJ','Receptor']),('T-sejtek szelekciója',6,23,'Kettős negatív → kettős pozitív → pozitív és negatív szelekció → egyszeresen pozitív. Pozitív = felismeri az MHC-t, negatív = túl erős sajátreakció kiesik.', ['DN','DP','Szelekció','CD4 / CD8']),('Naiv T-sejt aktivációja',6,31,'1. TCR–peptid/MHC + koreceptor, 2. B7–CD28, 3. citokinek. IL-2 → osztódás. Kostimuláció hiányában anergia.', ['Ag felismerés','Kostimuláció','IL-2','Expanzió']),('B-sejt érés',7,7,'Nehéz lánc után könnyű lánc; éretlen IgM, majd érett IgM + IgD. Perifériás aktiváció után plazmasejt/memória.', ['Pro-B','Pre-B','IgM','IgM + IgD','Plazma / memória']),('Izotípusváltás',7,25,'Az antigént kötő VDJ nem változik, a konstans régió cserélődik. Más effektor funkció, azonos specificitás.', ['VDJ–Cμ','CD40 + citokinek','VDJ–Cγ / Cα / Cε']),('Affinitásérés',7,32,'Mutáció a variábilis régióban, majd a jobb kötődésű klónok szelekciója. Ismétlődő folyamat a csíracentrumban.', ['Mutáció','Versengés','Szelekció','Ismétlés']),('Tumor és immunmenekülés',9,24,'Ag és MHC I csökkenése, PD-L1/PD-1, Treg, IDO. A checkpoint-terápia a gátló jelet próbálja feloldani.', []),('Idiotípus-hálózat',10,31,'Ab1 saját variábilis régiója ellen Ab2, az ellen Ab3 keletkezhet. A hálózati modell visszacsatolást szemléltet.', ['Ag','Ab1','Ab2','Ab3']),('Allergia',11,19,'Első találkozás: IgE felkerül a hízósejtre. Újabb találkozás: az allergén keresztköti az IgE-t, degranuláció, hisztamin.', ['Ag','Th2','IgE','Keresztkötés','Hisztamin']),('Egy teljes immunválasz',12,22,'A dendritikus sejt a híd a gyors veleszületett és a célzott adaptív védekezés között. A folyamat végén memóriasejt marad.', ['Barrier','Gyulladás','DC','T és B','Memória'])]
        chosen=st.selectbox('Ábra',[f[0] for f in figs]);title,cid,pg,desc,steps=next(f for f in figs if f[0]==chosen);st.subheader(title);st.write(desc);flow(steps);figure(cid,pg,title)
        if cid==1:kinetics()
        if cid in (3,4,7):table(cmap[cid]['table']['headers'],cmap[cid]['table']['rows'])
        with st.expander('Mit mondanál, ha ezt húzod a vizsgán?'):st.write(cmap[cid]['key']);st.caption('A teljes fejezetben további ábrák is elérhetők.')
    elif nav==NAV[4]:
        hero('Feleletválasztós kérdésbank','Eredeti opciók, megoldások, források és bizonytalansági jelzések')
        a,b,c=st.columns([2,1,1]);query=a.text_input('Keresés (ékezet nélkül is)');status=b.selectbox('Ellenőrzés',['Mind']+list(STAT.values()));scope=c.selectbox('Haladás',['Mind','Még nem megtanult','Korábban elrontott','Megtanult']);p=db.stats();show=st.checkbox('Megoldások megjelenítése minden találatnál');hits=[q for q in Q if matches(query,q) and (status=='Mind' or STAT[q['status']]==status) and (scope=='Mind' or (scope=='Még nem megtanult' and not p.get(q['id'],{}).get('mastered')) or (scope=='Korábban elrontott' and p.get(q['id'],{}).get('wrong_count',0)>0) or (scope=='Megtanult' and p.get(q['id'],{}).get('mastered')))]
        st.caption(f'{len(hits)} / {len(Q)} találat. A betűjelek mindig az itt látható sorrendre vonatkoznak.')
        for q in hits:
            mark='⚠️' if q['status'] in ('amb','missing') else '✓' if p.get(q['id'],{}).get('mastered') else '·'
            with st.container(border=True):
                st.caption(f'{mark} {STAT[q["status"]]}');question_text(q)
                if show:solution(q)
                else:
                    if st.checkbox('Megoldás',key=f'bank_show_{q["id"]}'):solution(q)
                if not show:st.caption(q['source'])
        if not hits:st.info('Nincs találat.')
    elif nav==NAV[5]:
        hero('Esszék','20 eredeti témacím • kétféle válasz • ábrák')
        query=st.text_input('Esszé keresése');mode=st.radio('Megjelenítés',['Vázlat / vizsgaválasz','Egyszerű magyarázat'],horizontal=True);learned=db.learned('essays');hits=[e for e in E if matches(query,e)];st.caption(f'{len(hits)} találat • a címek a Régi esszétémák_.pdf megfogalmazását követik, helyesírási/írásjel-normalizálással. Az eredeti vizsgalap pontos hosszabb szövege nem minden tételnél maradt fenn.')
        for e in hits:
            with st.expander(f'{"✓" if e["id"] in learned else "○"} {e["id"]}. {e["title"]}'):
                essay_content(e,mode)
                learned_checkbox('Megtanultam','essays',e['id'],f'essaybank_{e["id"]}')
    elif nav==NAV[6]:
        hero('Gyakorlójátékok','Azonnali visszajelzés, automatikus hibajegyzék és folytatható tanulás')
        pending=st.session_state.get('pending_answer')
        if pending:
            st.session_state['game_mode']=pending['cfg'][0]
            st.session_state['game_scope']=pending['cfg'][1]
        mode=st.radio('Játék',['Kvíz • feleletválasztós','Kártyák • tudtam / nem tudtam','Villámkvíz • igaz / hamis'],horizontal=True,key='game_mode',disabled=bool(pending))
        scope=st.selectbox('Kérdések köre',['Még nem megtanult (új + hibás)','Csak jelenleg elrontott','Minden elérhető kérdés','Minden korábban elrontott'],key='game_scope',disabled=bool(pending))
        p=db.stats();card=mode.startswith('Kártyák');pool=[q['id'] for q in Q if (card or q['correct'] is not None) and (scope.startswith('Még') and not p.get(q['id'],{}).get('mastered') or scope.startswith('Csak') and q['id'] in p and not p[q['id']]['mastered'] or scope.startswith('Minden elérhető') or scope.startswith('Minden korábban') and p.get(q['id'],{}).get('wrong_count',0)>0)]
        if card:st.caption('Önértékelés: a bizonytalan és hiányos tételeknél a magyarázatot tanuld, ne egy feltételezett betűt.')
        else:st.caption('Csak a 86 pontozható kérdés jelenhet meg; a bizonytalan és hiányos tételek a kártyák között is megtalálhatók.')
        cfg=(mode,scope); ss=st.session_state
        if ss.get('game_cfg')!=cfg:
            ss.game_cfg=cfg;ss.queue=[];ss.current=None;ss.feedback=None;ss.reveal=False;ss.round_total=0;ss.round_done=0;ss.round_correct=0
        def start():
            ss.queue=pool.copy();random.shuffle(ss.queue);ss.current=None;ss.feedback=None;ss.reveal=False;ss.round_total=len(ss.queue);ss.round_done=0;ss.round_correct=0
        def next_q():
            ss.current=None;ss.feedback=None;ss.reveal=False
        def grade(ok,answer):
            if ss.feedback is not None:return
            if not ss.get('pending_answer'):
                ss.pending_answer={'id':str(uuid4()),'qid':ss.current,'ok':bool(ok),'mode':mode,'answer':answer,'cfg':cfg}
            pending=ss.pending_answer
            db.record(pending['qid'],pending['ok'],pending['mode'],pending['answer'],attempt_id=pending['id'])
            ss.feedback=pending['ok'];ss.round_done+=1;ss.round_correct+=int(pending['ok']);ss.reveal=True
            del ss['pending_answer']
        if ss.get('pending_answer'):
            st.warning('Az előző válasz mentése még nincs visszaigazolva. Küldd újra a mentést a folytatáshoz.')
            if st.button('Válasz mentésének újrapróbálása',type='primary'):
                grade(ss.pending_answer['ok'],ss.pending_answer['answer']);st.rerun()
            st.stop()
        if st.button(f'Új kör indítása ({len(pool)} kérdés)',type='primary'):start();st.rerun()
        if ss.round_total:st.progress(ss.round_done/ss.round_total,text=f'Kör: {ss.round_done}/{ss.round_total} • helyes / tudtam: {ss.round_correct}')
        if ss.current is None and ss.queue:
            ss.current=ss.queue.pop(0);ss.feedback=None;ss.reveal=False
            q=qmap[ss.current]
            if mode.startswith('Villám'):
                ss.candidate=q['correct'] if random.random()<.5 else random.choice([i for i in range(len(q['options'])) if i!=q['correct']])
        if ss.current is None:
            if ss.round_total:st.success(f'Kör vége! {ss.round_correct}/{ss.round_done} jó. Új körrel a még nem megtanultakból folytathatod.')
            else:st.info('Indíts egy kört. Ha nincs elérhető kérdés, válassz másik kérdéskört vagy játékmódot.')
        else:
            q=qmap[ss.current]
            with st.container(border=True):
                st.caption(f'{STAT[q["status"]]} • #{q["id"]}');question_text(q,options=card)
                if card:
                    if not ss.reveal:
                        if st.button('Megfordítom a kártyát',type='primary'):ss.reveal=True;st.rerun()
                    else:
                        solution(q)
                        if ss.feedback is None:
                            a,b=st.columns(2)
                            if a.button('← Nem tudtam / rossz',use_container_width=True):grade(False,'önértékelés');st.rerun()
                            if b.button('Tudtam / jó →',type='primary',use_container_width=True):grade(True,'önértékelés');st.rerun()
                elif mode.startswith('Kvíz'):
                    for i,o in enumerate(q['options']):
                        if st.button(f'{chr(65+i)}) {o}',key=f'opt_{q["id"]}_{i}',disabled=ss.feedback is not None,use_container_width=True):grade(i==q['correct'],f'{chr(65+i)}) {o}');st.rerun()
                    if ss.feedback is not None:solution(q)
                else:
                    st.markdown('**Ez a kérdés helyes válasza?**');st.info(q['options'][ss.candidate]);a,b=st.columns(2)
                    if a.button('Hamis',disabled=ss.feedback is not None,use_container_width=True):grade(ss.candidate!=q['correct'],'Hamis');st.rerun()
                    if b.button('Igaz',disabled=ss.feedback is not None,type='primary',use_container_width=True):grade(ss.candidate==q['correct'],'Igaz');st.rerun()
                    if ss.feedback is not None:solution(q)
                if ss.feedback is not None:
                    if ss.feedback:st.success('Helyes / megtanultként mentve.')
                    else:st.error('Elmentve az ismétlendők közé. A következő hibás körben visszajön.')
                    if st.button('Következő kérdés →',type='primary'):next_q();st.rerun()
                else:
                    if st.button('Kihagyom (nem számít válasznak)'):ss.round_total-=1;next_q();st.rerun()
    elif nav==NAV[7]:
        hero('Esszéhaladás','Pipáld ki, amit önállóan, segítség nélkül el tudsz mondani.')
        learned=db.learned('essays');st.metric('Megtanult esszék',f'{len(learned)}/20');st.progress(len(learned)/20);only=st.checkbox('Csak a hátralévő esszék')
        for e in E:
            if only and e['id'] in learned:continue
            learned_checkbox(f'{e["id"]}. {e["title"]}','essays',e['id'],f'check_{e["id"]}')
            st.caption(' • '.join(e['outline'][:3]))
    else:
        hero('Eredmények és ismétlés','A hibákból tanulni: minden próbálkozás mentve.')
        metrics();p=db.stats();h=db.history();st.subheader('Ismétlendő kérdések')
        wrong=[q for q in Q if q['id'] in p and not p[q['id']]['mastered']]
        if not wrong:st.info('Nincs jelenleg elrontott kérdés.')
        for q in wrong:
            with st.expander(f'{q["id"]}. {q["title"]} • {p[q["id"]]["wrong_count"]} hiba'):question_text(q);solution(q)
        st.subheader('Próbálkozások')
        if h:
            st.metric('Összesített találati arány',f'{sum(x["success"] for x in h)/len(h):.0%}',help='Az automatikus és önértékelős próbálkozások együtt.');df=pd.DataFrame(h);df['nap']=pd.to_datetime(df['created_at']).dt.date;st.bar_chart(df.groupby('nap')['success'].agg(helyes='sum',összes='count').assign(hibás=lambda x:x['összes']-x['helyes'])[['helyes','hibás']]);st.dataframe(df.drop(columns='nap'),hide_index=True,use_container_width=True)
        st.download_button('Próbálkozások exportálása (CSV)',db.export_csv(),'immunologia_haladas.csv','text/csv')
        with st.expander('Mentés és visszaállítás'):
            st.write('A haladás a Supabase-fiókodhoz tartozik. Bejelentkezés után másik eszközön is elérhető. A CSV csak a próbálkozásokat exportálja, nem teljes visszaállítási fájl. A régi SQLite-mentés kézzel importálható a README útmutatója alapján.')
            confirm=st.checkbox('Biztosan törlöm az összes haladásomat')
            if st.button('Haladás törlése',disabled=not confirm):
                db.reset()
                for key in list(st.session_state):
                    if key not in ('auth_client','auth_session'):del st.session_state[key]
                st.rerun()
try:
    run_application()
except DatabaseError as exc:
    st.error(str(exc))
    st.warning('A művelet nem kapott sikeres visszaigazolást. A mentetlen módosítás megőrződik ebben a böngészőmenetben; újrapróbálható.')
    if st.button('Kapcsolat és mentés újrapróbálása'):
        st.rerun()
