"""Capture a frozen agent view without asking the user's game to change state."""
import argparse
import sys
from publish_studio import ROOT
sys.path.insert(0,str(ROOT/'scripts'))
from studio_agent import run

def capture_view(name):
    result=run(argparse.Namespace(name=name,preset=32,frames=24,avatar=False,
                                  walk=False,working_shaders=False))
    return result/'frame.png',result/'game.log'
