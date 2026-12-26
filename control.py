# Compatible CLI for tools built against Video Gog 2.x and 3.0.
from pathlib import Path
import sys, runpy
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent/'app'/'VideoGog.pyz'))
if __name__ == '__main__':
    runpy.run_module('gog_control',run_name='__main__')
else:
    from gog_control import Workbench, main
