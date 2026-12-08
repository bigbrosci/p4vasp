"""p4v relax: run bin/mlip_relax.py with the Python of the model's environment.

MACE and FAIR Chemistry pin different e3nn/torch versions, so each back end has its own
virtual environment (install/install-mlip.sh mace|fairchem). The test potential `emt`
only needs ASE and also runs with the science environment.
"""
import os
from pathlib import Path
import subprocess
import sys

DEFAULT_MODEL = 'mace-mp-medium'
FAIRCHEM_PREFIXES = ('uma-', 'esen-', 'eqv2-')
ENVIRONMENTS = {  # back end: (override variable, venv folder)
    'mace': ('P4VASP_MACE_PYTHON', '.venv-mace'),
    'fairchem': ('P4VASP_FAIRCHEM_PYTHON', '.venv-fairchem'),
}


def model_of(args):
    for i, arg in enumerate(args):
        if arg == '--model' and i+1 < len(args): return args[i+1]
        if arg.startswith('--model='): return arg.split('=', 1)[1]
    return DEFAULT_MODEL


def backend_of(model):
    if model == 'emt': return 'emt'
    if model.startswith('mace-'): return 'mace'
    if model.startswith(FAIRCHEM_PREFIXES): return 'fairchem'
    return None  # mlip_relax.py reports the unknown model


def venv_python(folder):
    import p4vasp
    root = Path(p4vasp.p4vasp_home)
    for executable in ('bin/python', 'Scripts/python.exe'):
        path = root/folder/executable
        if path.is_file(): return str(path)
    return None


def find_python(backend):
    """Python for a back end; None when its environment is not installed."""
    from p4vasp.model_worker import scientific_python
    if backend in ENVIRONMENTS:
        variable, folder = ENVIRONMENTS[backend]
        return os.environ.get(variable) or venv_python(folder)
    candidates = [os.environ.get(v) for v, _ in ENVIRONMENTS.values()]
    candidates += [venv_python(f) for _, f in ENVIRONMENTS.values()] + [scientific_python('ase')]
    return next((c for c in candidates if c), None)


def main(args):
    import p4vasp
    wants_help = any(a in ('-h', '--help') for a in args)
    backend = backend_of(model_of(args))
    python = find_python(None if wants_help or backend is None else backend)
    if python is None:
        name = backend or 'mace'
        message = f'p4v relax with this model needs the {name} environment. Run: bash install/install-mlip.sh {name}'
        if '--json' in args:
            from p4vasp.cli_json import emit
            emit('relax', error=message)
        else:
            print(message, file=sys.stderr)
        return 1
    script = Path(p4vasp.p4vasp_home)/'bin'/'mlip_relax.py'
    try:
        return subprocess.call([python, '-I', str(script), *args])
    except KeyboardInterrupt:
        return 130
