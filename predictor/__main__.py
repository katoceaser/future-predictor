"""python -m predictor collect | backtest [--models a,b] | forecast"""
import argparse
import sys

from . import collect

sys.stdout.reconfigure(encoding='utf-8')

parser = argparse.ArgumentParser(prog='predictor')
parser.add_argument('command', choices=['collect', 'backtest', 'forecast'])
parser.add_argument('--models', default='', help='comma-separated model names to include as contestants (append +evidence for the peer-evidence variant)')
args = parser.parse_args()

if args.command == 'collect':
    collect.collect()
else:
    from . import score
    models = [name for name in args.models.split(',') if name]
    if args.command == 'backtest':
        score.backtest(models)
    else:
        score.forecast()
