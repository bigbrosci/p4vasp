"""Run bin/vasp_tools.py with the science Python: p4v energy, p4v structure, ..."""
from pathlib import Path
import subprocess
import sys

COMMANDS = ('energy', 'structure', 'minforce', 'extract', 'supercell', 'unselect', 'sortz')


def is_tools_command(args):
    return bool(args) and (args[0] in COMMANDS or args[0] == 'tools')


def main(args):
    import p4vasp
    from p4vasp.model_worker import scientific_python
    if args[0] == 'tools':
        args = args[1:] or ['--help']
    python = scientific_python('ase')
    if python is None:
        message = 'p4v %s needs the science environment. Run: bash install/install-science.sh' % args[0]
        if '--json' in args:
            from p4vasp.cli_json import emit
            emit(args[0], error=message)
        else:
            print(message, file=sys.stderr)
        return 1
    script = Path(p4vasp.p4vasp_home)/'bin'/'vasp_tools.py'
    return subprocess.call([python, '-I', str(script), *args])
