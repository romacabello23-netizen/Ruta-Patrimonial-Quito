from pathlib import Path
from functools import lru_cache
from datetime import date
import re, unicodedata, math, uuid
import networkx as nx
import folium
ROOT=Path(__file__).parent

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))

def load_places():
    result={}
    for block in next((ROOT/'datos_mapa').glob('fichas*')).read_text(encoding='utf8').split('---'):
        p=dict(line.split(': ',1) for line in block.splitlines() if ': ' in line)
        if 'LATITUD' in p:
            p['lat']=float(p.pop('LATITUD')); p['lon']=float(p.pop('LONGITUD')); result[p['ID']]=p
    return result
PLACES=load_places()
DAYS=['lunes','martes','miercoles','jueves','viernes','sabado','domingo']
def windows(s,day):
    s=norm(s).replace('sabados','sabado').replace('domingos','domingo')
    if '24 horas' in s: return [(0,1440)]
    if any(x in s for x in ['previa cita','eventos','reservaciones','eucarist','activaciones','funcion']): return []
    pattern=r'\b(?:'+ '|'.join(DAYS)+r')\b|todos los dias|fines de semana|fin de semana'
    times=r'(\d{1,2})[:h](\d{2})\s*(?:a|-)\s*(\d{1,2})[:h](\d{2})'
    out=[]; pos=0
    for m in re.finditer(times,s):
        prefix=s[pos:m.start()]; pos=m.end()
        if 'ultimo ingreso' in prefix and not re.search(pattern,prefix): continue
        ds=[x.group() for x in re.finditer(pattern,prefix)]
        if ds:
            active=set()
            if 'todos los dias' in ds: active=set(range(7))
            elif any('semana' in x for x in ds): active={5,6}
            else:
                nums=[DAYS.index(x) for x in ds]; active=set(nums)
                if len(nums)==2 and re.search(r'\ba\b',prefix): active=set(range(nums[0],nums[1]+1))
        elif 'active' not in locals(): return []
        a,b,c,d=map(int,m.groups()); start=a*60+b; end=c*60+d
        if day in active and start<end<=1440: out.append((start,end))
    return out

def policy(p):
    n=norm(p['Nombre'])
    if 'panecillo' in n: return 45,0,'taxi'
    if 'mercado' in n: return 45,0,'meal'
    if 'plaza' in n: return 15,0,'plaza'
    if 'basilica' in n: return 60,3,'other'
    if any(x in n for x in ['museo de la ciudad','metropolitano','alberto mena','alabado','yaku']): return 75,4,'large'
    if 'museo' in n: return 40,3,'small'
    if any(x in n for x in ['iglesia','convento','catedral']): return 30,5,'other'
    return None
@lru_cache(maxsize=1)
def graph():
    G=nx.read_graphml(next((ROOT/'datos_mapa').glob('*.graphml')), force_multigraph=True)
    for _, data in G.nodes(data=True):
        data['x'], data['y']=float(data['x']),float(data['y'])
    for _, _, data in G.edges(data=True):
        data['length']=float(data['length'])
    return G

def nearest_node(G, lon, lat):
    scale=math.cos(math.radians(lat))
    return min(G.nodes, key=lambda n: ((G.nodes[n]['x']-lon)*scale)**2+(G.nodes[n]['y']-lat)**2)

def plan(start_id,scores,hora,fecha,budget,required=(),accessible=False,excluded=''):
    if start_id not in PLACES or not scores or not 1<=budget<=720: raise ValueError('Falta inicio, gustos o tiempo válido')
    day=date.fromisoformat(fecha).weekday(); h,m=map(int,hora.split(':')); assert 0<=h<24 and 0<=m<60
    begin=h*60+m; end=begin+budget
    if end>1440: raise ValueError('Solo itinerarios del mismo día')
    lunch=begin<=825 and end>=825 and end-begin>=45
    G=graph(); ids=[]; rejected={}; required=set(required)
    for i,score in sorted(scores.items(),key=lambda x:-x[1]):
        p=PLACES[i]; n=norm(p['Nombre']); pol=policy(p)
        reason=None
        if p['Parroquia']!='Centro Histórico': reason='Fuera del área'
        elif not pol: reason='Duración no definida en guía'
        elif pol[2]=='taxi': reason='Taxi requerido; tramo no implementado'
        elif accessible and any(x in norm(n+' '+p['Dirección']) for x in ['la ronda','san juan']): reason='Accesibilidad'
        elif excluded and any(norm(x.strip()) in n for x in excluded.split(',') if x.strip()): reason='Preferencia excluida'
        elif score<.35 and i not in required and not (lunch and pol[2]=='meal'): reason='Interés inferior a 0,35'
        elif not windows(p['Horario'],day): reason='Cerrado u horario no verificable'
        elif i==start_id: reason='Punto de partida'
        if reason: rejected[i]=reason
        else: ids.append(i)
    ids=sorted(ids,key=lambda i:(i in required, lunch and policy(PLACES[i])[2]=='meal',scores[i]),reverse=True)[:8]
    nodes={i:nearest_node(G,PLACES[i]['lon'],PLACES[i]['lat']) for i in set(ids+[start_id])}
    dist={i:nx.single_source_dijkstra_path_length(G,n,weight='length') for i,n in nodes.items()}
    def leg(a,b): return dist[a].get(nodes[b],math.inf)
    def step(a,i,t,streak,meal):
        dur,price,kind=policy(PLACES[i]); d=leg(a,i)
        if not math.isfinite(d) or (kind=='large' and streak>=2): return None
        arrival=t+math.ceil(d/(2500/60 if any(x in norm(PLACES[i]['Nombre']+' '+PLACES[a]['Nombre']) for x in ['san juan','itchimb','loma grande']) else 3500/60))
        if kind=='meal' and lunch and not meal: arrival=max(arrival,780)
        if not any(lo<=arrival and arrival+dur<=hi for lo,hi in windows(PLACES[i]['Horario'],day)): return None
        finish=arrival+dur
        if finish>end: return None
        return (i,arrival,finish,d,price,streak+1 if kind=='large' else 0,meal or (kind=='meal' and 780<=arrival and finish<=870))
    best=None; count=0
    def rank(rows): return (sum(r[0] in required for r in rows),sum(scores[r[0]] for r in rows),-(rows[-1][2] if rows else begin))
    def visit(a,t,remaining,rows,streak,meal):
        nonlocal best,count
        count+=1
        if (meal or not lunch) and (best is None or rank(rows)>rank(best)): best=rows
        for i in remaining:
            r=step(a,i,t,streak,meal)
            if r: visit(i,r[2],[j for j in remaining if j!=i],rows+[r],r[5],r[6])
    visit(start_id,begin,ids,[],0,False)
    greedy=[]; a=start_id;t=begin;streak=0;meal=False; remaining=ids[:]
    while remaining:
        options=[r for i in remaining if (r:=step(a,i,t,streak,meal))]
        if not options: break
        r=max(options,key=lambda r:scores[r[0]]/max(1,r[2]-t)); greedy.append(r);a,t,streak,meal=r[0],r[2],r[5],r[6];remaining.remove(a)
    if not best or not required.issubset({row[0] for row in best}): return {'error':'No se encontró itinerario factible con las restricciones y candidatos disponibles'}
    fmt=lambda t:f'{t//60:02d}:{t%60:02d}'
    mp=folium.Map(location=[PLACES[start_id]['lat'],PLACES[start_id]['lon']],zoom_start=15); a=start_id; rows=[]
    folium.Marker([PLACES[a]['lat'],PLACES[a]['lon']],tooltip='Inicio').add_to(mp)
    for k,r in enumerate(best,1):
        i,arr,fin,d,price,*_=r;p=PLACES[i]; path=nx.shortest_path(G,nodes[a],nodes[i],weight='length'); folium.PolyLine([(G.nodes[n]['y'],G.nodes[n]['x']) for n in path]).add_to(mp); folium.Marker([p['lat'],p['lon']],tooltip=f'{k}. {p["Nombre"]} {fmt(arr)}',icon=folium.DivIcon(html=f'<b style="background:white">{k}</b>')).add_to(mp);a=i
        rows.append(dict(id=i,nombre=p['Nombre'],llegada=fmt(arr),salida=fmt(fin),km=round(d/1000,3),entrada=price,interes=round(scores[i],4)))
    folder=ROOT/'output';folder.mkdir(exist_ok=True); file=folder/f'{uuid.uuid4().hex}.html';mp.save(str(file))
    return dict(inicio=PLACES[start_id]['Nombre'],fecha=fecha,hora=hora,paradas=rows,minutos=best[-1][2]-begin,km=round(sum(r[3] for r in best)/1000,3),entradas=sum(r[4] for r in best),interes=rank(best)[1],mapa=str(file),comparacion={'exacta':rank(best)[1],'voraz':rank(greedy)[1],'voraz_factible':meal or not lunch,'estados':count},fuera={PLACES[i]['Nombre']:rejected.get(i,'No seleccionado por tiempo, horario o límite de candidatos') for i in scores if i not in [r[0] for r in best]})
