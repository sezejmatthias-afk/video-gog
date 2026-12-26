"""Video Gog packaged entry points."""
import sys, runpy, os

if __name__ == '__main__':
    route = sys.argv.pop(1) if len(sys.argv)>1 else 'launch'
    module = {'launch':'start_workbench','serve':'server','inspect':'inspection',
              'draft':'draft_bridge','control':'gog_control','media':'media_setup'}.get(route)
    if module is None: raise SystemExit('Unknown Video Gog command')
    try:
        runpy.run_module(module,run_name='__main__')
    except Exception:
        if route=='launch':
            import traceback
            from pathlib import Path
            base=Path(sys.argv[0]).resolve().parent.parent
            folder=Path(os.environ.get('DRAMA_WORKBENCH_DATA',Path(os.environ.get('LOCALAPPDATA', Path.home()))/'Video Gog'/'data'))
            folder.mkdir(exist_ok=True,parents=True)
            with (folder/'server.log').open('a',encoding='utf8') as f: traceback.print_exc(file=f)
        raise
