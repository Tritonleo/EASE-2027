"""Single-reviewer coding of shortlisted upstream assertions. Never select by output."""
from assets import HERE,rows,write_csv

REASONS={
 'S1':['snake','camel','column_aliases','camel','default_dialect_and_policy','pascal']+['placeholder']*4,
 'I1':['wrap_internal','hanging_internal','other_grid_config','hanging_internal','wrap_internal','noqa_internal'],
 'I2':['config_search','config_search','invalid_option','config_search','invalid_python','toml_loader','bool_parser'],
 'I3':['reexport']*5+['stream_api','reexport','case_sensitive_fs','cli_skip','file_config',
        'noqa_config','python_target','cli_quiet','files_api','argument_parser',
        'sys_path','forced_separate','blank_lines_config','known_path','future_order'],
 'Y1':['cli_tty','cli_pipe','cli_tty','github_format','newline_config','list_files','global_config',
       'file_discovery','file_config','global_config','cli_stdin','file_config','cli_encoding',
       'cli_encoding','cli_stdin','cli_invalid_config'],
 'Y2':['merge_key_config','ordering_config'],
 'Y3':['require_end_marker_config'],
 'M1':['page_navigation','bom_meta','missing_link','title','image']+['uri_resolution','title','title','title','title'],
 'M3':['page_navigation','bom_meta','missing_link','title','image','file_constructor','uri_resolution',
       'title','file_type','title']}
REASONS['M2']=REASONS['M1']

def build():
    positions={k:0 for k in REASONS}
    out=[]
    for r in rows(HERE/'test-queue.csv'):
        if r['sampled']=='0': continue
        k=r['task']
        why=REASONS[k][positions[k]]
        positions[k]+=1
        out.append(dict(id=r['id'],name=r['name'],decision='exclude',reason=why))
    assert all(positions[k]==len(items) for k,items in REASONS.items())
    return out

if __name__=='__main__':
    write_csv(HERE/'test-decisions.csv',build())
