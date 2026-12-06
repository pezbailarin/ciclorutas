"""Offline regression of the statistics UI with deterministic synthetic data."""
import os
import re
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
env = Environment(loader=FileSystemLoader(root/'templates'))
env.globals['url_for'] = lambda name, **kw: '/static/'+kw['filename']
html = env.get_template('index.html').render(version='test', demo_mode=False, csrf_token='test', carto_key='', immich_dark_style='', immich_light_style='')
html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', html, flags=re.S | re.I)
app = (root/'static/js/app.js').read_text()
summary = app[app.index('    const S=globalThis.Ciclorutas.Statistics;'):app.index("    $('statsHeat').onclick")]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM', '/usr/bin/chromium'), args=['--no-sandbox', '--disable-gpu'])
    page = browser.new_page(viewport={'width': 1280, 'height': 850})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content(html)
    page.add_style_tag(path=str(root/'static/css/app.css'))
    for module in ['ui','format','statistics']:
        page.add_script_tag(path=str(root/f'static/js/{module}.js'))
    page.evaluate('''() => {
      const C=window.Ciclorutas;
      window.calls=[]; window.pending=[]; window.hold=false;
      window.bikes=Array.from({length:5},(_,i)=>({id:'b'+i,name:'Bicicleta '+i+' '+('larga '.repeat(i)),color:['#32846b','#3985ce','#e49b32','#ffffff','#171b1d'][i]}));
      window.list=Array.from({length:5},(_,i)=>({id:'r'+i,bike_id:i===4?null:'b'+i,statistics_revision:'rev'+i,start_time:`2025-0${i+1}-01T12:00:00`,name:'Ruta '+i+' '+('larga '.repeat(i)),total_distance:20000*(i+1),total_timer_time:2400*(i+1),total_ascent:100*i,avg_speed:5,avg_cadence:32,avg_heart_rate:130}));
      window.result={observed:100,timer_verified:true,channels:Object.fromEntries(['heart_rate','speed','cadence','power','grade'].map(k=>[k,{bins:k==='cadence'?{0:[60,0],80:[40,100]}:k==='heart_rate'?{130:[100,100]}:k==='speed'?{20:[100,100]}:{},origins:['registrado']}]))};
      C.api=async url=>{calls.push(url);if(url==='/api/bikes')return bikes;if(url==='/api/settings')return {profile:{max_hr:180}};if(url==='/api/settings/goals')return {month:{distance:100}};if(url.startsWith('/api/records'))return {results:{},errors:[],processed:list.length,next_after:null};if(url.startsWith('/api/performance/'))return hold?new Promise(resolve=>pending.push(()=>resolve(result))):result;throw Error(url);};
      window.opened=[];
    }''')
    for module in ['bikes','statistics-views','performance','history','goals']:
        page.add_script_tag(path=str(root/f'static/js/{module}.js'))
    page.add_script_tag(content='const {$,el,formatDistanceKm,formatDuration,formatSimple,formatSpeed,formatDateES}=Ciclorutas;const History=Ciclorutas.History;'+summary+'''History.init({renderSummary:renderStats,badgesChanged:()=>{},open:(...args)=>opened.push(args),openGroup:ids=>opened.push(ids)});window.start=async()=>{await Ciclorutas.Bikes.refresh();await History.scan(list);$('historyPeriod').value='';$('statsDialog').showModal();History.open();};''')
    page.evaluate('start()')
    dialog = page.locator('#statsDialog')
    def tab(name):
        page.locator(f'[data-history-tab={name}]').click()
    expect(page.locator('.stats-total')).to_have_count(4)
    expect(page.locator('.stat-column')).to_have_count(5)
    page.locator('.stat-column').first.click()
    expect(page.locator('#statsChart .stat-chart-detail')).to_contain_text('1 actividad')
    page.locator('#statsCumulative').check()
    page.evaluate('renderStats()')
    expect(page.locator('.stat-cumulative-svg')).to_be_visible()
    page.locator('.stat-cumulative-svg circle').first.click()
    expect(page.locator('#statsChart .stat-chart-detail')).to_contain_text('acumulado')
    page.locator('#statsCumulative').uncheck()
    page.evaluate('renderStats()')
    tab('bikes')
    expect(page.locator('.stat-donut circle')).to_have_count(6)
    expect(page.locator('.stat-bike-table tbody tr')).to_have_count(6)
    page.locator('.stat-bike-table th button').first.click()
    expect(page.locator('.stat-bike-table th').first).to_have_attribute('aria-sort','ascending')
    page.locator('.stat-period-button').first.click()
    expect(page.locator('.stat-chart-detail:visible')).to_contain_text('Todas las actividades')
    tab('performance')
    expect(page.locator('.performance-panel h3').filter(has_text='Cadencia')).to_be_visible()
    expect(page.locator('.performance-panel h3').filter(has_text='Potencia')).to_have_count(0)
    assert page.evaluate("calls.filter(x=>x.startsWith('/api/performance/')).length")==5
    tab('records');tab('performance')
    expect(page.locator('.performance-panel h3').filter(has_text='Cadencia')).to_be_visible()
    assert page.evaluate("calls.filter(x=>x.startsWith('/api/performance/')).length")==5
    # Selective invalidation and no partially rendered bars, even with delayed responses.
    page.evaluate("hold=true; list[0].statistics_revision='changed'; list[1].statistics_revision='changed';History.updateRows(list)")
    expect(page.locator('.performance-panel progress')).to_be_visible()
    expect(page.locator('.performance-panel .stats-row')).to_have_count(0)
    page.wait_for_function('pending.length===1');page.evaluate('pending.shift()()')
    page.wait_for_function('pending.length===1');expect(page.locator('.performance-panel .stats-row')).to_have_count(0)
    page.evaluate('pending.shift()()');expect(page.locator('.performance-panel .stats-row').first).to_be_visible()
    assert page.evaluate("calls.filter(x=>x.startsWith('/api/performance/')).length")==7
    page.evaluate('hold=false')
    for width,height in [(1280,850),(844,390),(390,844),(360,780)]:
        page.set_viewport_size({'width':width,'height':height})
        for theme in ['light','dark']:
            page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
            for name in ['summary','calendar','bikes','performance','records','evolution','ranking']:
                tab(name)
                assert dialog.evaluate('n=>n.scrollWidth<=n.clientWidth+1'),(name,width,theme)
                assert page.locator('.stats-sticky').evaluate('n=>n.getBoundingClientRect().top>=-1')
                if name=='evolution':
                    expect(page.locator('.history-evolution-svg')).to_be_visible()
                    page.locator('.history-evolution-svg circle').first.click()
                    expect(page.locator('#evolutionSelection')).to_contain_text('Ver actividades')
            assert not errors,errors
        print(f'Estadísticas: siete pestañas, {width}×{height}, ambos temas: OK')
    page.evaluate("document.getElementById('historyGroup').selectedIndex=-1")
    tab('evolution')
    assert page.locator('#historyGroup').input_value()=='month'
    assert 'undefined' not in page.locator('#historyContent').inner_text()
    # Empty/single activity and more bicycles than the original user fixture.
    page.evaluate('window.originalList=list.slice()')
    for count in [0,1]:
        page.evaluate('(n)=>{list=originalList.slice(0,n);History.updateRows(list)}',count)
        for name in ['summary','calendar','bikes','performance','records','evolution','ranking']:
            tab(name)
        assert not errors,errors
    print('Estadísticas: historial vacío y una actividad, 5 bicicletas y sin asignar, ordenación, caché selectiva y carga atómica: OK')
    browser.close()
