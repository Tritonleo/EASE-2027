"""Validate stored V13 comparisons using only Python's standard library."""
import unittest
from paired13 import *
from score13 import summarize,tabulate
from locks13 import pnpm,sri
from controls13 import CASES
from case13 import variations
from counts13 import count_rule

def data(name,**filters):
    return [x for x in rows(V13/(name+'.csv')) if all(x[k]==str(v) for k,v in filters.items())]

def strings(items):
    return [{k:str(v) for k,v in x.items()} for x in items]

class Tests(unittest.TestCase):
    def test_anchors(self):
        a=frozen()
        self.assertEqual(data('anchors'),strings(a))
        self.assertEqual(Counter(x['binding'] for x in a),dict(any=29,bare=72))
        self.assertEqual({(x['id'],x['path'],x['line']) for x in a if x['recovered']},set(RECOVERED))
        for base in BATCHES:
            targets={key(x) for x in rows(base/'labels.csv') if x['day30']=='1'}
            self.assertEqual(targets,{key(x) for x in a if x['batch']==base.name})

    def test_durations(self):
        starts={x['site']:x for x in data('starts')}
        hist=histories(V13)
        self.assertEqual(len(starts),101)
        for x in data('anchors'):
            y=starts[x['site']]
            self.assertEqual(y['sha'],x['sha'])
            self.assertEqual(y['tip'],hist[x['id']]['tip'])
            self.assertEqual(int(y['full']),int(int(y['seconds'])>=YEAR))
            self.assertGreaterEqual(int(y['steps']),int(y['year_steps']))
        self.assertEqual(sum(int(x['commits']) for x in data('windows')),4311)

    def test_chronology(self):
        anchors={x['site']:x for x in data('anchors')}
        seen={}
        for x in data('visits'):
            a=anchors[x['site']]
            self.assertEqual(x['id'],a['id'])
            self.assertGreater(int(x['step']),seen.get(x['site'],int(a['step'])))
            seen[x['site']]=int(x['step'])
            self.assertEqual(int(x['year']),int(int(x['age'])<=YEAR))
            self.assertEqual(int(x['after30']),int(int(x['age'])+int(a['elapsed'])>30*DAY))
        self.assertEqual(len(data('visits')),462)

    def test_adjudication(self):
        items=reviews(V13)
        self.assertEqual(Counter(x['decision'] for x in items),dict(same=2,removed=2,unknown=1,edit=15))
        self.assertEqual([(x['site'],x['step']) for x in items],
                         [(x['site'],x['step']) for x in data('visits',review=1)])
        for x in data('recover'):
            e,=data('events',site=x['site'],step=x['step'])
            self.assertEqual((x['line'],x['oid']),(e['new_line'],e['new_oid']))
        self.assertEqual(data('events',site='L022')[0]['new_line'],'180')

    def test_single_change(self):
        self.assertEqual(alternate('😀catch(e){}',dict(kind='bare',end=9)),'😀catch(e: any){}')
        self.assertEqual(alternate('catch(e: any){}',dict(kind='any',typeStart=9,typeStop=12)),
                         'catch(e: unknown){}')
        with self.assertRaises(AssertionError):alternate('catch{}',dict(kind='none'))

    def test_multiset(self):
        self.assertEqual(difference('2345|2571|2571','2345|2571'),'2571')
        self.assertEqual(difference('2571','2571|2571'),'')
        self.assertEqual(difference('2339','2571'),'2339')
        self.assertEqual(classify(dict(status='syntax'),dict(status='ok'))['new'],'')
        self.assertEqual(classify(dict(status='outside'),dict(status='outside'))['comparable'],0)

    def test_boundaries(self):
        project=dict(status='ok',configErrors='',strict=True,local='unset',files={'x.ts':{}},programSyntax=0)
        self.assertEqual(eligible(project,'x.ts'),'ok')
        self.assertEqual(eligible(project,'y.ts'),'outside')
        self.assertEqual(eligible(dict(project,local='false'),'x.ts'),'not_strict')
        self.assertEqual(eligible(dict(project,programSyntax=1),'x.ts'),'syntax')

    def test_probes(self):
        self.assertEqual(len(data('controls')),4*len(CASES))
        for x in data('controls'):
            self.assertEqual(x['extra'],packed([2571]*CASES[x['example']][2]))
            self.assertEqual(x['relaxed'],'')
        for x in data('control-transitions'):
            self.assertEqual(x['new']=='1',x['after'] in ('one','twice','annotated') and x['before']!=x['after'])

    def test_comparisons(self):
        self.assertEqual(len(data('measurements')),60)
        self.assertEqual(len(data('pairs')),30)
        edits={(x['site'],x['step']) for x in reviews(V13) if x['decision']=='edit'}
        for table,sources,selector,values in [('pairs','measurements','env',('local','restored')),
                                            ('sensitivity','sensitivity-checks','method',('locked','transplant'))]:
            for v in values:
                subset=data(table,**{selector:v})
                self.assertEqual(Counter((x['site'],x['step']) for x in subset),Counter(edits))
                for x in subset:
                    a,b=data(sources,site=x['site'],step=x['step'],**{selector:v})
                    self.assertEqual((a['side'],b['side']),('old','new'))
                    for y in (a,b):
                        if y['status']=='ok':
                            self.assertEqual(y['extra'],difference(y['strict'],y['relaxed']))
                            self.assertEqual(y['actual_type'],'unknown' if y['binding']=='bare' else 'any')
                    for k,val in classify(a,b).items():self.assertEqual(str(val),x[k])

    def test_positive_and_unknown(self):
        for table,field,values in [('pairs','env',('local','restored')),('sensitivity','method',('locked','transplant'))]:
            for value in values:
                subset=data(table,new=1,**{field:value})
                self.assertEqual({(x['site'],x['new_codes']) for x in subset},{('L061','2339'),('L065','2571')})
        self.assertEqual(len(data('pairs',env='restored',comparable=0)),3)
        self.assertEqual(len(data('sensitivity',method='locked',comparable=1)),15)
        self.assertTrue(all(x['new']=='' for x in data('pairs',comparable=0)))

    def test_summary(self):
        fresh=summarize(V13)
        self.assertEqual(strings(fresh),data('sites'))
        a,b=tabulate(fresh)
        self.assertEqual(strings(a),data('results'))
        self.assertEqual(strings(b),data('projects'))
        for x in data('results'):
            self.assertEqual(sum(int(x[k]) for k in ['full','short','removed','unknown','changed_binding','to_tip']),
                             int(x['sites']))
            self.assertEqual(int(x['edits']),int(x['tested'])+int(x['failed']))
            if not int(x['tested']):self.assertFalse(x['rate'])

    def test_exposure(self):
        for kind,want in [('bare',(72,69,3,4,0)),('any',(29,24,2,2,2))]:
            row,=data('results',binding=kind,env='restored',batch='all',horizon='year')
            self.assertEqual(tuple(int(row[k]) for k in ('sites','full','edited_sites','tested','new')),want)
        v12,=data('results',binding='bare',env='restored',batch='v12',horizon='year')
        self.assertEqual((v12['tested'],v12['rate']),('0',''))
        late,=data('results',binding='any',env='restored',batch='all',horizon='year_after30')
        self.assertEqual(late['new'],'1')

    def test_pin_layout(self):
        old='lockfileVersion: 5.4\nspecifiers:\n  typescript: ^5.0.2\ndevDependencies:\n  typescript: 5.0.2\n'
        self.assertEqual(pnpm(old,'^5.0.2'),'5.0.2')
        self.assertEqual(pnpm(old,'^4.4.3'),'')
        new="lockfileVersion: '6.0'\ndevDependencies:\n  typescript:\n    specifier: ^5.1.6\n    version: 5.1.6\n"
        self.assertEqual(pnpm(new,'^5.1.6'),'5.1.6')
        self.assertEqual(pnpm(new+'importers:\n','^5.1.6'),'')
        self.assertEqual(pnpm(new.replace('devDependencies','other'),'^5.1.6'),'')
        self.assertFalse(sri('pnpm-lock.yaml',new,'5.1.6'))

    def test_integrity(self):
        info=json.loads((V13/'package-lock.json').read_text(encoding='utf8'))['packages']
        self.assertEqual(len(data('locks')),22)
        for x in data('locks')+data('case-lock'):
            self.assertEqual(x['status'],'ok')
            self.assertEqual([x['integrity']],[r['integrity'] for n,r in info.items() if n and r['version']==x['ts']])
            self.assertTrue(x['integrity'].startswith('sha512-'))
        self.assertEqual(data('packages'),strings(packages13(V13)))

    def test_narrow_scope(self):
        src="import Yup from 'yup';\ntry{}catch (e: any){if(!e.inner)throw e;parseErrorSchema(e, false)}"
        variants=variations('yup/src/yup.ts',src,'catch (e) { parseErrorSchema(e as ValidationError, false) }')
        self.assertIn('!e.inner',variants['narrow'])
        self.assertIn('e as ValidationError,',variants['narrow'])
        self.assertEqual(variants['observed'],src)

    def test_scope_case(self):
        self.assertEqual(len(data('case')),60)
        for site in ('L065','L066'):
            for point in {x['point'] for x in data('case',site=site)}:
                for env in ('restored','self_export'):
                    observed,strict,narrow=data('case',site=site,point=point,env=env)
                    self.assertEqual([x['arm'] for x in (observed,strict,narrow)],['observed','strict','narrow'])
                    self.assertEqual(observed['codes'],'')
                    for x in (observed,strict,narrow):
                        self.assertEqual((x['js'],x['other_hash']),(observed['js'],observed['other_hash']))
                        self.assertEqual(int(x['unresolved']),int(env=='restored'))
                    if site=='L066' or point in ('upgrade','before-28'):
                        self.assertEqual(narrow['at'],'')
                    elif point=='after-28':self.assertEqual(narrow['at'],'2571@66')
                    else:self.assertEqual(narrow['at'],'18046@83')

    def test_count_rule(self):
        for mode,n in [('restored',12),('local',12),('locked',15),('transplant',12)]:
            self.assertEqual(len(data('count-rule',mode=mode,agree=1)),n)
            self.assertEqual({x['site'] for x in data('count-rule',mode=mode,increased=1)},{'L061','L065'})
        # With a replacement diagnostic and unchanged totals, the rules can differ.
        before=dict(status='ok',extra='2345',strict='2345',relaxed='')
        after=dict(status='ok',extra='2571',strict='2571',relaxed='')
        self.assertEqual(count_rule(before,after)['agree'],0)

    def test_schema_and_keys(self):
        for path in V13.glob('*.csv'):
            with path.open(encoding='utf8',newline='') as handle:
                import csv
                recs=csv.reader(handle);header=next(recs)
                self.assertEqual(len(header),len(set(k.lower() for k in header)),path.name)
                self.assertTrue(all(len(x)==len(header) for x in recs),path.name)
        for name,keys in [('sites',['site','env','horizon']),('events',['site','step']),
                          ('case',['site','env','arm','point']),('count-rule',['site','step','mode'])]:
            items=data(name)
            self.assertEqual(len(items),len({tuple(x[k] for k in keys) for x in items}))

if __name__=='__main__':unittest.main()
